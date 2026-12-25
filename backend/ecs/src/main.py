from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, Any, List, Optional
from datetime import datetime
import uuid
from src.services.gemini_service import parse_specs
from src.cors_config import parse_allowed_origins
from src.services.pc_service import (
    create_pc_transaction,
    find_pc_id_by_serial_number,
    normalize_serial_number,
    return_pc_transaction,
    update_pc_info_transaction,
    update_pc_status_transaction,
)
from src.models.user import UserRepository
from src.models.return_record import ReturnRecordRepository
from src.models.pc import PcRepository, Pc, PcCreateRequest, PcParseRequest, PcReturnRequest, PcUpdateRequest
from src.models.user import User
from src.db import dynamodb
from dotenv import load_dotenv
import os
from pydantic import BaseModel
from src.services.internal_request_verifier import InternalRequestVerifier
from src.services.idempotency_service import (
    IdempotencyDecision,
    IdempotencyService,
    request_fingerprint,
)

# .env.local を読み込む
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../../../.env.local"))

app = FastAPI()


class InternalProxyVerificationMiddleware:
    """
    純粋 ASGI ミドルウェアとして内部要求署名を検証する。
    BaseHTTPMiddleware (@app.middleware("http")) で await request.body() を呼ぶと
    後続の POST ハンドラで本文ストリームが再読込できずデッドロックするため、
    受信した本文を replay_receive で下流へ引き継ぐ。
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("path") == "/":
            await self.app(scope, receive, send)
            return

        verifier = InternalRequestVerifier()
        if not verifier.enabled:
            await self.app(scope, receive, send)
            return

        chunks = []
        more_body = True
        while more_body:
            message = await receive()
            if message["type"] == "http.request":
                chunks.append(message.get("body", b""))
                more_body = message.get("more_body", False)
            elif message["type"] == "http.disconnect":
                return
        body = b"".join(chunks)

        query_string = scope.get("query_string", b"").decode("latin-1")
        path_with_query = scope["path"] + (f"?{query_string}" if query_string else "")
        headers = {
            key.decode("latin-1"): value.decode("latin-1")
            for key, value in scope.get("headers", [])
        }

        result = verifier.verify(
            method=scope["method"],
            path_with_query=path_with_query,
            body=body,
            headers=headers,
        )
        if not result.valid:
            response = JSONResponse(
                status_code=403,
                content={"status": "forbidden", "reason": result.reason},
            )
            await response(scope, receive, send)
            return

        body_sent = False

        async def replay_receive():
            nonlocal body_sent
            if not body_sent:
                body_sent = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, replay_receive, send)


app.add_middleware(InternalProxyVerificationMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=parse_allowed_origins(os.getenv("ALLOWED_ORIGINS")),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ========== RBAC Helper Functions ==========
class RequestPrincipal(BaseModel):
    user_id: str
    role: str


def get_user_repository() -> UserRepository:
    return UserRepository()


def get_idempotency_service() -> IdempotencyService:
    return IdempotencyService()


async def claim_idempotent_request(
    request: Request,
    operation: str,
    service: IdempotencyService,
) -> IdempotencyDecision:
    key = request.headers.get("Idempotency-Key")
    if not key:
        raise HTTPException(status_code=400, detail="Idempotency-Key header is required")
    try:
        uuid.UUID(key)
    except ValueError as error:
        raise HTTPException(status_code=400, detail="Idempotency-Key must be a UUID") from error

    body = await request.body()
    path = request.url.path + (f"?{request.url.query}" if request.url.query else "")
    owner_request_id = request.headers.get("X-Internal-Request-Id") or str(uuid.uuid4())
    return service.claim(
        key=key,
        fingerprint=request_fingerprint(request.method, path, body),
        operation=operation,
        owner_request_id=owner_request_id,
    )


def idempotency_short_circuit(decision: IdempotencyDecision) -> Optional[JSONResponse]:
    if decision.action == "PROCESSING":
        return JSONResponse(
            status_code=409,
            headers={"Retry-After": "3", "Cache-Control": "no-store"},
            content={
                "status": "processing",
                "message": "同じ操作を処理中です。",
                "retryAfterSeconds": 3,
            },
        )
    if decision.action == "CONFLICT":
        return JSONResponse(
            status_code=409,
            headers={"Cache-Control": "no-store"},
            content={
                "status": "idempotency_conflict",
                "message": "同じIdempotency-Keyを異なる要求には使用できません。",
            },
        )
    if decision.action == "REPLAY":
        return JSONResponse(
            status_code=decision.response_status or 200,
            headers={"Idempotency-Replayed": "true", "Cache-Control": "no-store"},
            content=decision.response_body or {},
        )
    return None


def get_request_principal(
    request: Request,
    user_repository: UserRepository = Depends(get_user_repository),
) -> RequestPrincipal:
    authorization = request.headers.get("Authorization")
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header required")

    scheme, separator, user_id = authorization.partition(" ")
    if scheme.lower() != "bearer" or not separator or not user_id.strip() or " " in user_id.strip():
        raise HTTPException(status_code=401, detail="Invalid authorization header")

    try:
        user = user_repository.get_user_by_id(user_id.strip())
    except Exception as error:
        raise HTTPException(status_code=503, detail="Failed to resolve authenticated user") from error

    if user is None:
        raise HTTPException(status_code=401, detail="Authenticated user not found")

    return RequestPrincipal(user_id=user.user_id, role=user.role)


def get_admin_principal(
    principal: RequestPrincipal = Depends(get_request_principal),
) -> RequestPrincipal:
    if principal.role != "Admin":
        raise HTTPException(status_code=403, detail="Admin permission required")
    return principal


async def get_user_role(user_id: str) -> Optional[str]:
    """
    DynamoDB から user_id のロールを取得
    """
    try:
        table = dynamodb.Table('Users')
        response = table.get_item(Key={'userId': user_id})
        if 'Item' in response:
            return response['Item'].get('role')
        return None
    except Exception as e:
        print(f"Error fetching user role: {e}")
        return None


def require_admin(func):
    """
    Admin ロールをチェックするデコレーター
    リクエストから user_id を取得して、Admin ロール確認
    """
    async def wrapper(*args, **kwargs):
        # FastAPI の Request オブジェクトを取得
        request = kwargs.get('request')
        if not request:
            raise HTTPException(status_code=400, detail="Request object not found")
        
        # Bearer トークンから user_id を抽出
        auth_header = request.headers.get("Authorization")
        if not auth_header:
            raise HTTPException(status_code=401, detail="No authorization header")
        
        # 簡易的な実装：トークンから user_id を取得
        # 本来は JWT をデコードしてペイロードから取得
        try:
            token = auth_header.split(" ")[1]
            # ここでは簡易的に token を user_id として使用
            # 実装では JWT デコードが必要
            user_id = token  # TODO: JWT デコード実装
        except (IndexError, ValueError):
            raise HTTPException(status_code=401, detail="Invalid token format")
        
        # user_id のロールを確認
        role = await get_user_role(user_id)
        if role != "Admin":
            raise HTTPException(status_code=403, detail="Admin permission required")
        
        # 元の関数を実行
        return await func(*args, **kwargs)
    
    return wrapper

@app.get("/")
def read_root():
    return {"Hello": "World"}

@app.post("/api/pcs/parse-specs")
def parse_specs_endpoint(request: PcParseRequest) -> Dict[str, Any]:
    """
    PC のスペック情報を解析して JSON 形式で返す
    """
    try:
        result = parse_specs(request.specs_text)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to parse specs: {str(e)}")

@app.post("/api/pcs")
async def create_pc_endpoint(
    payload: PcCreateRequest,
    request: Request,
    principal: RequestPrincipal = Depends(get_request_principal),
    user_repository: UserRepository = Depends(get_user_repository),
    idempotency: IdempotencyService = Depends(get_idempotency_service),
) -> Any:
    """
    新しい PC を登録する（スペック項目はクライアントで確定済みの構造化フィールドとして受け取る）
    """
    try:
        if principal.role != "Admin" and payload.owner_id != principal.user_id:
            raise HTTPException(status_code=403, detail="Cannot register a PC for another user")

        try:
            owner = user_repository.get_user_by_id(payload.owner_id)
        except Exception as error:
            raise HTTPException(status_code=503, detail="Failed to verify owner") from error

        if owner is None:
            raise HTTPException(status_code=404, detail="Owner not found")

        decision = await claim_idempotent_request(request, "create_pc", idempotency)
        short_circuit = idempotency_short_circuit(decision)
        if short_circuit:
            return short_circuit
        if not decision.owner_request_id or not decision.started_at:
            raise HTTPException(status_code=500, detail="Idempotency ownership was not established")

        serial_number = normalize_serial_number(payload.serial_number)
        serial_number_spec = {"serial_number": serial_number} if serial_number else {}
        if serial_number:
            existing_pc_id = find_pc_id_by_serial_number(serial_number)
            if existing_pc_id:
                return JSONResponse(
                    status_code=409,
                    headers={"Cache-Control": "no-store"},
                    content={"detail": "duplicate_serial_number", "existingPcId": existing_pc_id},
                )

        structured_specs = {
            field: getattr(payload, field)
            for field in ("pc_name", "cpu", "memory", "storage", "os", "manufacturer", "model", "gpu")
            if getattr(payload, field) is not None
        }
        if structured_specs:
            return create_pc_transaction(
                payload.owner_id,
                payload.specs_text,
                payload.pc_type,
                request.headers["Idempotency-Key"],
                decision.owner_request_id,
                decision.started_at,
                **structured_specs,
                **serial_number_spec,
            )

        return create_pc_transaction(
            payload.owner_id,
            payload.specs_text,
            payload.pc_type,
            request.headers["Idempotency-Key"],
            decision.owner_request_id,
            decision.started_at,
            **serial_number_spec,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create PC: {str(e)}")

@app.get("/api/users", response_model=List[User])
def get_users(
    _principal: RequestPrincipal = Depends(get_admin_principal),
    user_repository: UserRepository = Depends(get_user_repository),
) -> List[User]:
    """
    全てのユーザーを取得する
    """
    try:
        return user_repository.get_all_users()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail="Failed to get users") from e

def _format_user_display_name(user: User) -> str:
    if user.name and user.name.strip():
        return user.name.strip()
    if user.email and user.email.strip():
        return user.email.strip()
    return "不明なユーザー"


def _resolve_owner_name(
    item: Dict[str, Any],
    *,
    user_map: Optional[Dict[str, str]] = None,
    user_repository: Optional[UserRepository] = None,
) -> Optional[str]:
    status = item.get("status")
    owner_id = item.get("ownerId") or item.get("owner_id")
    if status != "InUse" or not owner_id:
        return None
    if user_map is not None:
        return user_map.get(owner_id, "不明なユーザー")
    if user_repository is not None:
        user = user_repository.get_user_by_id(owner_id)
        return _format_user_display_name(user) if user else "不明なユーザー"
    return "不明なユーザー"


@app.get("/api/pcs", response_model=List[Pc])
def get_pcs(
    status: Optional[str] = None,
    user_repository: UserRepository = Depends(get_user_repository),
) -> List[Pc]:
    """
    PC 一覧を取得する

    Query Parameters:
    - status: PC のステータスでフィルタリング (InUse, Unused, PendingDisposal, Disposed)
    """
    try:
        table = dynamodb.Table(os.getenv("PCS_TABLE_NAME", "PCs"))
        scan_kwargs: Dict[str, Any] = {}
        if status:
            # status でフィルタリング (status は予約語のため ExpressionAttributeNames を使用)
            scan_kwargs["FilterExpression"] = "#st = :status"
            scan_kwargs["ExpressionAttributeNames"] = {"#st": "status"}
            scan_kwargs["ExpressionAttributeValues"] = {":status": status}

        pcs_data: List[Dict[str, Any]] = []
        while True:
            response = table.scan(**scan_kwargs)
            pcs_data.extend(response.get("Items", []))
            last_evaluated_key = response.get("LastEvaluatedKey")
            if not last_evaluated_key:
                break
            scan_kwargs["ExclusiveStartKey"] = last_evaluated_key

        has_in_use_with_owner = any(
            item.get("status") == "InUse" and (item.get("ownerId") or item.get("owner_id"))
            for item in pcs_data
        )
        user_map: Dict[str, str] = {}
        if has_in_use_with_owner:
            users = user_repository.get_all_users()
            user_map = {
                user.user_id: _format_user_display_name(user)
                for user in users
            }

        return [
            Pc(**{**item, "ownerName": _resolve_owner_name(item, user_map=user_map)})
            for item in pcs_data
        ]
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get PCs: {str(e)}")


@app.get("/api/pcs/{pc_id}", response_model=Pc)
def get_pc_by_id(
    pc_id: str,
    user_repository: UserRepository = Depends(get_user_repository),
) -> Pc:
    """
    指定された管理番号の PC 詳細情報を取得する
    """
    try:
        table = dynamodb.Table(os.getenv("PCS_TABLE_NAME", "PCs"))
        response = table.get_item(Key={"pcId": pc_id})
        item = response.get("Item")
        if not item:
            raise HTTPException(status_code=404, detail=f"PC not found: {pc_id}")

        owner_name = _resolve_owner_name(item, user_repository=user_repository)
        return Pc(**{**item, "ownerName": owner_name})
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get PC: {str(e)}")

@app.post("/api/pcs/{pc_id}/return")
async def return_pc_endpoint(
    pc_id: str,
    payload: PcReturnRequest,
    request: Request,
    principal: RequestPrincipal = Depends(get_request_principal),
    idempotency: IdempotencyService = Depends(get_idempotency_service),
) -> Any:
    """
    PC を返却処理し、ステータスを更新し、返却記録を作成する
    """
    try:
        if principal.role != "Admin" and payload.user_id != principal.user_id:
            raise HTTPException(status_code=403, detail="Cannot return a PC for another user")
        decision = await claim_idempotent_request(request, "return_pc", idempotency)
        short_circuit = idempotency_short_circuit(decision)
        if short_circuit:
            return short_circuit
        if not decision.owner_request_id or not decision.started_at:
            raise HTTPException(status_code=500, detail="Idempotency ownership was not established")
        return return_pc_transaction(
            pc_id=pc_id,
            user_id=payload.user_id,
            return_reason=payload.return_reason,
            condition=payload.pc_status_at_return,
            idempotency_key=request.headers["Idempotency-Key"],
            owner_request_id=decision.owner_request_id,
            started_at=decision.started_at,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PC 返却処理中に予期せぬエラーが発生しました：{str(e)}")


@app.patch("/api/pcs/{pc_id}/status")
async def update_pc_status(
    pc_id: str,
    request: Request,
    principal: RequestPrincipal = Depends(get_admin_principal),
    idempotency: IdempotencyService = Depends(get_idempotency_service),
) -> Any:
    """
    PC のステータスを更新する（Admin のみ）
    
    Request Body:
    {
        "newStatus": "InUse|Unused|PendingDisposal|Disposed",
        "reason": "optional reason for status change"
    }
    """
    try:
        # リクエストボディを取得
        body = await request.json()
        new_status = body.get('newStatus')
        reason = body.get('reason')
        
        # バリデーション
        valid_statuses = ["InUse", "Unused", "PendingDisposal", "Disposed"]
        if new_status not in valid_statuses:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid status. Must be one of {valid_statuses}"
            )
        
        decision = await claim_idempotent_request(request, "update_pc_status", idempotency)
        short_circuit = idempotency_short_circuit(decision)
        if short_circuit:
            return short_circuit
        if not decision.owner_request_id or not decision.started_at:
            raise HTTPException(status_code=500, detail="Idempotency ownership was not established")

        pc_response = dynamodb.Table(os.getenv("PCS_TABLE_NAME", "PCs")).get_item(
            Key={"pcId": pc_id}
        )
        pc_item = pc_response.get("Item")
        if not pc_item:
            raise HTTPException(status_code=404, detail=f"PC not found: {pc_id}")
        old_status = pc_item.get("status")

        return update_pc_status_transaction(
            pc_id=pc_id,
            user_id=principal.user_id,
            old_status=old_status,
            new_status=new_status,
            reason=reason,
            idempotency_key=request.headers["Idempotency-Key"],
            owner_request_id=decision.owner_request_id,
            started_at=decision.started_at,
        )
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to update PC status: {str(e)}"
        )


_REQUIRED_PC_UPDATE_FIELDS = (
    ("pc_name", "pcName", "PC名"),
    ("os", "os", "OS"),
    ("cpu", "cpu", "CPU"),
    ("memory", "memory", "メモリ"),
    ("storage", "storage", "ストレージ"),
    ("model", "model", "モデル"),
    ("serial_number", "serialNumber", "シリアル番号"),
)
_OPTIONAL_PC_UPDATE_FIELDS = (
    ("manufacturer", "manufacturer"),
    ("gpu", "gpu"),
)


@app.patch("/api/pcs/{pc_id}")
async def update_pc_info_endpoint(
    pc_id: str,
    payload: PcUpdateRequest,
    request: Request,
    principal: RequestPrincipal = Depends(get_request_principal),
    user_repository: UserRepository = Depends(get_user_repository),
    idempotency: IdempotencyService = Depends(get_idempotency_service),
) -> Any:
    """
    PC の基本情報・スペック情報を更新する（管理者、または自身がオーナーかつ利用中の一般ユーザー）
    """
    try:
        set_fields: dict[str, str] = {}
        remove_fields: list[str] = []
        missing_labels: list[str] = []

        for attr_name, dynamo_key, label in _REQUIRED_PC_UPDATE_FIELDS:
            raw_value = getattr(payload, attr_name)
            stripped = raw_value.strip() if raw_value is not None else ""
            if not stripped:
                missing_labels.append(label)
            else:
                set_fields[dynamo_key] = stripped

        if missing_labels:
            raise HTTPException(
                status_code=400,
                detail=f"必須項目が入力されていません: {', '.join(missing_labels)}",
            )

        for attr_name, dynamo_key in _OPTIONAL_PC_UPDATE_FIELDS:
            raw_value = getattr(payload, attr_name)
            stripped = raw_value.strip() if raw_value is not None else ""
            if stripped:
                set_fields[dynamo_key] = stripped
            else:
                remove_fields.append(dynamo_key)

        pc_response = dynamodb.Table(os.getenv("PCS_TABLE_NAME", "PCs")).get_item(
            Key={"pcId": pc_id}
        )
        pc_item = pc_response.get("Item")
        if not pc_item:
            raise HTTPException(status_code=404, detail=f"PC not found: {pc_id}")

        is_admin = principal.role == "Admin"
        owner_id = pc_item.get("ownerId") or pc_item.get("owner_id")
        if not is_admin and (owner_id != principal.user_id or pc_item.get("status") != "InUse"):
            raise HTTPException(status_code=403, detail="このPCを編集する権限がありません")

        decision = await claim_idempotent_request(request, "update_pc", idempotency)
        short_circuit = idempotency_short_circuit(decision)
        if short_circuit:
            return short_circuit
        if not decision.owner_request_id or not decision.started_at:
            raise HTTPException(status_code=500, detail="Idempotency ownership was not established")

        owner_name = _resolve_owner_name(pc_item, user_repository=user_repository)
        return update_pc_info_transaction(
            current_item=pc_item,
            actor_user_id=principal.user_id,
            is_admin=is_admin,
            set_fields=set_fields,
            remove_fields=remove_fields,
            owner_name=owner_name,
            idempotency_key=request.headers["Idempotency-Key"],
            owner_request_id=decision.owner_request_id,
            started_at=decision.started_at,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to update PC: {e!s}",
        ) from e

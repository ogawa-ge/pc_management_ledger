import json
import os
import uuid
import urllib3
from datetime import datetime, timezone
from urllib.parse import urlencode
from fastapi import FastAPI, Depends, Request, Response
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer
from jose import JWTError, jwt
from typing import Optional
from src.cors_config import parse_allowed_origins
from src.services.ecs_manager import get_ecs_manager
from src.services.internal_request_signer import InternalRequestSigner, strip_internal_headers

app = FastAPI()

# CORS設定
app.add_middleware(
    CORSMiddleware,
    allow_origins=parse_allowed_origins(os.getenv("ALLOWED_ORIGINS")),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 認証スキームの定義
security = HTTPBearer()

@app.get("/")
def read_root():
    return {"Hello": "World"}

@app.get("/api/auth/me")
def read_current_user(token: str = Depends(security)):
    # JWTトークンからユーザー情報を取得
    try:
        payload = jwt.decode(token.credentials, "your-secret-key", algorithms=["HS256"])
        return {"user": payload.get("sub")}
    except JWTError:
        return {"error": "Invalid token"}

@app.get("/api/auth/validate")
def validate_token(token: str = Depends(security)):
    # トークンの有効性を検証
    try:
        payload = jwt.decode(token.credentials, "your-secret-key", algorithms=["HS256"])
        return {"valid": True, "user": payload.get("sub")}
    except JWTError:
        return {"valid": False, "error": "Invalid token"}

from pydantic import BaseModel

class UserPermissionRequest(BaseModel):
    userId: str

@app.post("/api/auth/user-permissions")
def get_user_permissions(req: UserPermissionRequest):
    user_id = req.userId
    
    if not user_id:
        return {"error": "User ID not provided"}
    
    # ユーザー権限とロールを取得
    from src.services.auth_service import get_user_permissions as get_permissions, get_user_role
    permissions = get_permissions(user_id)
    role = get_user_role(user_id) or "User"
    
    return {"permissions": permissions, "role": role}

class SyncUserRequest(BaseModel):
    userId: str
    email: str
    name: Optional[str] = None

# ログイン時のユーザー登録（ECS を起動しないよう、proxy_to_ecs より前に定義する）
@app.post("/api/auth/sync-user")
def sync_user_endpoint(req: SyncUserRequest):
    from src.services.auth_service import is_allowed_email_domain, sync_user

    allowed_email_domain = os.environ.get("ALLOWED_EMAIL_DOMAIN", "").strip()
    if not allowed_email_domain:
        print("Error syncing user: ALLOWED_EMAIL_DOMAIN is not set")
        return JSONResponse(status_code=500, content={"detail": "Failed to sync user"})

    if not is_allowed_email_domain(req.email, allowed_email_domain):
        print(json.dumps({
            "event": "login_rejected",
            "reason": "domain_not_allowed",
            "email": req.email,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": "lambda",
        }, ensure_ascii=False))
        return JSONResponse(status_code=403, content={"detail": "Email domain is not allowed"})

    try:
        return sync_user(req.userId, req.email, req.name)
    except ValueError:
        return JSONResponse(status_code=400, content={"detail": "userId and email are required"})
    except Exception as e:
        print(f"Error syncing user: {e}")
        return JSONResponse(status_code=500, content={"detail": "Failed to sync user"})

# 資産管理 API (ECSへのリバースプロキシ: /api/* パスのみを許可し非業務パスは 404 遮断)
@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"])
async def proxy_to_ecs(path: str, request: Request):
    """
    資産管理 API (/api/pcs/* 等) へのリクエストを ECS (Fargate) にプロキシ転送します。
    非 /api/* パス (/robots.txt, /favicon.ico 等) は本ルートにマッチせず FastAPI により即座に 404 応答されます。
    ECS がスリープ中の場合は、自動起動をトリガーして 503 (Retry-After) を返します。
    """
    # 1. 受付を記録し、ECSManager で ECS の起動確認と IP 取得
    ecs_manager = get_ecs_manager()
    proxy_request_id = str(uuid.uuid4())
    ecs_manager.record_request_accepted(proxy_request_id)
    ecs_manager.ensure_ecs_running(request_id=proxy_request_id)
    public_ip = ecs_manager.get_ecs_public_ip()
    
    if not public_ip:
        # ECS が起動していない場合は起動プロセスをバックグラウンドで開始
        # HTTP 503 を返して、フロントエンドに再試行を促す
        return JSONResponse(
            status_code=503,
            content={
                "status": "starting",
                "message": "バックエンドを起動しています。操作は自動的に再試行されます。",
                "requestId": str(uuid.uuid4()),
                "retryAfterSeconds": 15,
                "maxWaitSeconds": 180,
            },
            headers={"Retry-After": "15", "Cache-Control": "no-store"}
        )
    
    # 2. リクエストの内容を ECS へフォワード
    method = request.method
    
    # クエリパラメータの再構築
    query_params = list(request.query_params.multi_items())
    query_string = f"?{urlencode(query_params)}" if query_params else ""
    
    # 転送先 URL (/api/{path} に正規化)
    clean_path = path.lstrip("/")
    api_path = f"/api/{clean_path}" if clean_path else "/api"
    target_url = f"http://{public_ip}:80{api_path}{query_string}"
    
    # ヘッダーの引き継ぎ (Hostヘッダーは上書き)
    headers = strip_internal_headers(
        {key: value for key, value in request.headers.items() if key.lower() != "host"}
    )
    
    # リクエストボディの取得
    body = await request.body()
    idempotency_key = headers.get("idempotency-key") or str(uuid.uuid4())
    headers["Idempotency-Key"] = idempotency_key
    internal_request_id = proxy_request_id
    signer = InternalRequestSigner()
    headers.update(
        signer.sign(
            method=method,
            path_with_query=f"{api_path}{query_string}",
            body=body,
            idempotency_key=idempotency_key,
            request_id=internal_request_id,
        )
    )
    
    # HTTP クライアント (urllib3) でリクエストを送信
    http = urllib3.PoolManager()
    in_flight_started = False
    try:
        ecs_manager.begin_in_flight()
        in_flight_started = True
        ecs_response = http.request(
            method=method,
            url=target_url,
            headers=headers,
            body=body if body else None,
            redirect=False,
            timeout=urllib3.Timeout(connect=3.0, read=25.0)
        )
        
        # レスポンスヘッダーからプロキシに不適切なものを除外
        excluded_headers = ["content-encoding", "content-length", "transfer-encoding", "connection"]
        resp_headers = {
            key: value for key, value in ecs_response.headers.items()
            # 公開側の CORS 許可は Lambda のミドルウェアだけで決定する。
            if key.lower() not in excluded_headers and not key.lower().startswith("access-control-")
        }
        
        return Response(
            content=ecs_response.data,
            status_code=ecs_response.status,
            headers=resp_headers
        )
    except Exception as e:
        return JSONResponse(
            status_code=502,
            content={
                "status": "error",
                "message": f"Failed to forward request to ECS: {str(e)}"
            }
        )
    finally:
        if in_flight_started:
            succeeded = "ecs_response" in locals() and 200 <= ecs_response.status < 300
            ecs_manager.finish_in_flight(succeeded=succeeded)

def lambda_handler(event, context):
    # FastAPIアプリケーションをLambda用にラップ
    from mangum import Mangum
    
    # FastAPIアプリケーションをMangumでラップ
    handler = Mangum(app)
    
    # Lambdaイベントを処理
    return handler(event, context)

from typing import Dict, Any, List, Optional
from src.models.pc import Pc, PcRepository
from src.models.return_record import ReturnRecord, ReturnRecordRepository
from src.models.usage_history import UsageHistory, UsageHistoryRepository
from datetime import datetime
import re
import uuid
from fastapi import HTTPException
import boto3
import os
from boto3.dynamodb.types import TypeSerializer
from botocore.exceptions import ClientError

from src.services.gemini_service import parse_specs
from src.services.idempotency_service import IdempotencyService


_serializer = TypeSerializer()


def _serialize_item(item: Dict[str, Any]) -> Dict[str, Any]:
    return {key: _serializer.serialize(value) for key, value in item.items() if value is not None}


def _dynamodb_client(client=None):
    return client or boto3.client("dynamodb")


def normalize_serial_number(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def serial_number_match_key(value: str) -> str:
    return value.strip().upper()


def find_pc_id_by_serial_number(serial_number: str, table=None) -> str | None:
    pcs_table = table or boto3.resource("dynamodb").Table(os.getenv("PCS_TABLE_NAME", "PCs"))
    scan_kwargs: dict[str, Any] = {"ProjectionExpression": "pcId, serialNumber"}
    target_key = serial_number_match_key(serial_number)
    matched_pc_ids: list[str] = []
    while True:
        response = pcs_table.scan(**scan_kwargs)
        for item in response.get("Items", []):
            registered_serial_number = item.get("serialNumber")
            if registered_serial_number and serial_number_match_key(registered_serial_number) == target_key:
                matched_pc_ids.append(item["pcId"])
        last_evaluated_key = response.get("LastEvaluatedKey")
        if not last_evaluated_key:
            break
        scan_kwargs["ExclusiveStartKey"] = last_evaluated_key
    return min(matched_pc_ids) if matched_pc_ids else None


def create_pc_transaction(
    owner_id: str,
    specs_text: Optional[str],
    pc_type: str,
    idempotency_key: str,
    owner_request_id: str,
    started_at: str,
    client=None,
    **structured_specs: Any,
) -> Dict[str, Any]:
    serial_number = normalize_serial_number(structured_specs.pop("serial_number", None))
    parsed_specs = structured_specs if structured_specs else (parse_specs(specs_text) if specs_text else {})
    pc_id = generate_pc_id(owner_id, pc_type)
    now = datetime.utcnow().isoformat()
    type_name = "Notebook" if pc_type == "N" else "Desktop" if pc_type == "D" else pc_type
    pc_item = {
        "pcId": pc_id,
        "ownerId": owner_id,
        "type": type_name,
        "status": "InUse",
        "pcName": parsed_specs.get("pc_name") or parsed_specs.get("pcName"),
        "cpu": parsed_specs.get("cpu"),
        "memory": parsed_specs.get("memory"),
        "storage": parsed_specs.get("storage"),
        "os": parsed_specs.get("os"),
        "manufacturer": parsed_specs.get("manufacturer"),
        "model": parsed_specs.get("model") or "Unknown",
        "gpu": parsed_specs.get("gpu"),
        "serialNumber": serial_number,
        "createdAt": now,
        "updatedAt": now,
    }
    history_item = {
        "historyId": str(uuid.uuid4()),
        "pcId": pc_id,
        "userId": owner_id,
        "status": "InUse",
        "reason": "registered",
        "date": now,
    }
    response = {"pcId": pc_id, "status": "success"}
    success_update = IdempotencyService().success_update(
        idempotency_key, owner_request_id, started_at, 200, response
    )
    _dynamodb_client(client).transact_write_items(
        TransactItems=[
            {
                "Put": {
                    "TableName": os.getenv("PCS_TABLE_NAME", "PCs"),
                    "Item": _serialize_item(pc_item),
                    "ConditionExpression": "attribute_not_exists(pcId)",
                }
            },
            {
                "Put": {
                    "TableName": os.getenv("USAGE_HISTORY_TABLE_NAME", "PCUsageHistories"),
                    "Item": _serialize_item(history_item),
                    "ConditionExpression": "attribute_not_exists(historyId)",
                }
            },
            success_update,
        ]
    )
    return response


def return_pc_transaction(
    pc_id: str,
    user_id: str,
    return_reason: str,
    condition: str,
    idempotency_key: str,
    owner_request_id: str,
    started_at: str,
    client=None,
) -> Dict[str, Any]:
    now = datetime.utcnow().isoformat()
    record_id = str(uuid.uuid4())
    return_item = {
        "recordId": record_id,
        "pcId": pc_id,
        "userId": user_id,
        "returnDate": now[:10],
        "reason": return_reason,
        "condition": condition,
        "createdAt": now,
    }
    history_item = {
        "historyId": str(uuid.uuid4()),
        "pcId": pc_id,
        "userId": user_id,
        "status": "Unused",
        "reason": return_reason,
        "date": now,
    }
    response = {"status": "success", "message": "返却処理が正常に完了しました。", "recordId": record_id}
    success_update = IdempotencyService().success_update(
        idempotency_key, owner_request_id, started_at, 200, response
    )
    _dynamodb_client(client).transact_write_items(
        TransactItems=[
            {
                "Put": {
                    "TableName": os.getenv("RETURN_RECORDS_TABLE_NAME", "ReturnRecords"),
                    "Item": _serialize_item(return_item),
                    "ConditionExpression": "attribute_not_exists(recordId)",
                }
            },
            {
                "Update": {
                    "TableName": os.getenv("PCS_TABLE_NAME", "PCs"),
                    "Key": {"pcId": {"S": pc_id}},
                    "UpdateExpression": "SET #status=:status, updatedAt=:updated",
                    "ConditionExpression": "attribute_exists(pcId)",
                    "ExpressionAttributeNames": {"#status": "status"},
                    "ExpressionAttributeValues": {
                        ":status": {"S": "Unused"},
                        ":updated": {"S": now},
                    },
                }
            },
            {
                "Put": {
                    "TableName": os.getenv("USAGE_HISTORY_TABLE_NAME", "PCUsageHistories"),
                    "Item": _serialize_item(history_item),
                    "ConditionExpression": "attribute_not_exists(historyId)",
                }
            },
            success_update,
        ]
    )
    return response


def update_pc_status_transaction(
    pc_id: str,
    user_id: str,
    old_status: str,
    new_status: str,
    reason: Optional[str],
    idempotency_key: str,
    owner_request_id: str,
    started_at: str,
    client=None,
) -> Dict[str, Any]:
    now = datetime.utcnow().isoformat()
    history_item = {
        "historyId": str(uuid.uuid4()),
        "pcId": pc_id,
        "userId": user_id,
        "status": new_status,
        "reason": reason or "status_updated",
        "date": now,
    }
    response = {
        "status": "success",
        "pcId": pc_id,
        "previousStatus": old_status,
        "newStatus": new_status,
        "updatedAt": now,
    }
    success_update = IdempotencyService().success_update(
        idempotency_key, owner_request_id, started_at, 200, response
    )
    _dynamodb_client(client).transact_write_items(
        TransactItems=[
            {
                "Update": {
                    "TableName": os.getenv("PCS_TABLE_NAME", "PCs"),
                    "Key": {"pcId": {"S": pc_id}},
                    "UpdateExpression": "SET #status=:newStatus, updatedAt=:updated",
                    "ConditionExpression": "#status=:oldStatus",
                    "ExpressionAttributeNames": {"#status": "status"},
                    "ExpressionAttributeValues": {
                        ":newStatus": {"S": new_status},
                        ":oldStatus": {"S": old_status},
                        ":updated": {"S": now},
                    },
                }
            },
            {
                "Put": {
                    "TableName": os.getenv("USAGE_HISTORY_TABLE_NAME", "PCUsageHistories"),
                    "Item": _serialize_item(history_item),
                    "ConditionExpression": "attribute_not_exists(historyId)",
                }
            },
            success_update,
        ]
    )
    return response


def update_pc_info_transaction(
    current_item: dict[str, Any],
    actor_user_id: str,
    is_admin: bool,
    set_fields: dict[str, str],
    remove_fields: list[str],
    owner_name: str | None,
    idempotency_key: str,
    owner_request_id: str,
    started_at: str,
    client=None,
) -> dict[str, Any]:
    """PC基本情報・スペック情報を操作ログ・冪等性更新と同一トランザクションで更新する。"""
    now = datetime.utcnow().isoformat()
    pc_id = current_item["pcId"]

    updated = {k: v for k, v in current_item.items() if k not in remove_fields}
    updated.update(set_fields)
    updated["updatedAt"] = now
    response = Pc(**{**updated, "ownerName": owner_name}).model_dump(by_alias=True)

    expression_names: dict[str, str] = {"#updatedAt": "updatedAt"}
    expression_values: dict[str, dict[str, str]] = {":updatedAt": {"S": now}}
    set_clauses = ["#updatedAt=:updatedAt"]
    for index, (field_name, field_value) in enumerate(set_fields.items()):
        name_alias = f"#s{index}"
        value_alias = f":s{index}"
        expression_names[name_alias] = field_name
        expression_values[value_alias] = {"S": field_value}
        set_clauses.append(f"{name_alias}={value_alias}")

    update_expression = "SET " + ", ".join(set_clauses)
    if remove_fields:
        remove_clauses = []
        for index, field_name in enumerate(remove_fields):
            name_alias = f"#r{index}"
            expression_names[name_alias] = field_name
            remove_clauses.append(name_alias)
        update_expression += " REMOVE " + ", ".join(remove_clauses)

    if is_admin:
        condition_expression = "attribute_exists(pcId)"
    else:
        expression_names["#status"] = "status"
        expression_values[":actor"] = {"S": actor_user_id}
        expression_values[":inUse"] = {"S": "InUse"}
        condition_expression = "attribute_exists(pcId) AND ownerId = :actor AND #status = :inUse"

    history_item = {
        "historyId": str(uuid.uuid4()),
        "pcId": pc_id,
        "userId": actor_user_id,
        "status": current_item.get("status"),
        "reason": "info_updated",
        "date": now,
    }
    success_update = IdempotencyService().success_update(
        idempotency_key, owner_request_id, started_at, 200, response
    )

    try:
        _dynamodb_client(client).transact_write_items(
            TransactItems=[
                {
                    "Update": {
                        "TableName": os.getenv("PCS_TABLE_NAME", "PCs"),
                        "Key": {"pcId": {"S": pc_id}},
                        "UpdateExpression": update_expression,
                        "ConditionExpression": condition_expression,
                        "ExpressionAttributeNames": expression_names,
                        "ExpressionAttributeValues": expression_values,
                    }
                },
                {
                    "Put": {
                        "TableName": os.getenv("USAGE_HISTORY_TABLE_NAME", "PCUsageHistories"),
                        "Item": _serialize_item(history_item),
                        "ConditionExpression": "attribute_not_exists(historyId)",
                    }
                },
                success_update,
            ]
        )
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") == "TransactionCanceledException":
            reasons = error.response.get("CancellationReasons", [])
            if reasons and reasons[0].get("Code") == "ConditionalCheckFailed":
                if not is_admin:
                    raise HTTPException(
                        status_code=403, detail="このPCを編集する権限がありません"
                    ) from error
                raise HTTPException(
                    status_code=404, detail=f"PC not found: {pc_id}"
                ) from error
        raise

    return response

def generate_pc_id(owner_id: str, pc_type: str) -> str:
    """
    PC IDを自動生成する
    パターン: N-XXX または D-XXX (N: ノートパソコン, D: デスクトップ)
    """
    table = boto3.resource("dynamodb").Table(os.getenv("PCS_TABLE_NAME", "PCs"))
    response = table.scan(ProjectionExpression="pcId")
    items = list(response.get("Items", []))
    while response.get("LastEvaluatedKey"):
        response = table.scan(
            ProjectionExpression="pcId",
            ExclusiveStartKey=response["LastEvaluatedKey"],
        )
        items.extend(response.get("Items", []))

    max_number = 0
    pattern = rf'^{re.escape(pc_type)}-(\d+)$'
    for item in items:
        match = re.match(pattern, item.get("pcId", ""))
        if match:
            number = int(match.group(1))
            max_number = max(max_number, number)
    return f"{pc_type}-{max_number + 1:03d}"

def create_pc(
    owner_id: str = None,
    pc_type: str = "N",
    pc_name: Optional[str] = None,
    cpu: Optional[str] = None,
    memory: Optional[str] = None,
    storage: Optional[str] = None,
    os: Optional[str] = None,
    manufacturer: Optional[str] = None,
    model: Optional[str] = None,
    gpu: Optional[str] = None,
) -> Dict[str, Any]:
    """
    PCを新規作成する。

    スペック項目（pc_name/cpu/memory/storage/os/manufacturer/model/gpu）は、
    クライアント側で既に確定済み（Gemini抽出結果、または手動編集後の値）の
    構造化フィールドとして受け取り、ここでは再度Gemini APIを呼び出さない。
    （research.md Decision 4: 手動編集がサーバー側の再抽出で上書きされるのを防ぐため）
    """
    # owner_idが指定されていない場合は、認証情報から取得するなどの処理が必要（仮実装）
    # ここでは、owner_idが指定されていない場合はエラーとする
    if owner_id is None:
        raise HTTPException(status_code=400, detail="owner_id is required")

    # PC IDを生成
    pc_id = generate_pc_id(owner_id, pc_type)

    # PCオブジェクトを作成
    pc = Pc(
        pc_id=pc_id,
        owner_id=owner_id,
        type=pc_type,
        pc_name=pc_name,
        cpu=cpu,
        memory=memory,
        storage=storage,
        os=os,
        manufacturer=manufacturer,
        model=model,
        gpu=gpu,
        created_at=datetime.now().isoformat(),
        updated_at=datetime.now().isoformat()
    )

    # リポジトリを使用してPCを保存
    repository = PcRepository()
    created_pc = repository.create_pc(pc)

    return created_pc.dict()

async def process_pc_return(pc_id: str, user_id: str, return_reason: str, pc_status_at_return: str) -> Dict[str, Any]:
    """
    PCの返却処理を実行し、返却記録を作成し、PCのステータスを更新する。
    """
    # 1. 返却記録の作成
    return_repo = ReturnRecordRepository()
    
    # UUIDを生成するロジックが必要だが、ここでは仮のIDを使用
    record_id = f"RET-{pc_id}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    
    return_record = ReturnRecord(
        record_id=record_id,
        pc_id=pc_id,
        user_id=user_id,
        return_date=datetime.now(),
        return_reason=return_reason,
        pc_status_at_return=pc_status_at_return,
        # created_atはデフォルトで設定される
    )
    
    # 記録を保存
    await return_repo.create_record(return_record)
    
    # 2. PCのステータス更新 (仮実装: PcRepositoryにupdate_pc_statusメソッドが必要)
    pc_repo = PcRepository()
    # 実際のDB操作をシミュレート
    # await pc_repo.update_pc_status(pc_id, "Returned")
    
    return {"message": f"PC ID {pc_id} の返却処理が正常に完了しました。記録ID: {record_id}"}


async def record_usage_history(
    pc_id: str,
    action: str,
    user_id: Optional[str] = None,
    old_status: Optional[str] = None,
    new_status: Optional[str] = None,
    reason: Optional[str] = None,
    condition: Optional[str] = None
) -> UsageHistory:
    """
    PC 利用履歴を記録する
    
    Args:
        pc_id: PC ID
        action: 'registered', 'returned', 'status_updated', 'disposed'
        user_id: ユーザー ID（オプション）
        old_status: 前のステータス（オプション）
        new_status: 新しいステータス（オプション）
        reason: 理由（オプション）
        condition: PC の状態（オプション）
    
    Returns:
        UsageHistory: 作成された利用履歴レコード
    """
    history_id = str(uuid.uuid4())
    
    history_record = UsageHistory(
        id=history_id,
        pc_id=pc_id,
        action=action,
        old_status=old_status,
        new_status=new_status,
        user_id=user_id,
        reason=reason,
        condition=condition,
        created_at=datetime.utcnow().isoformat()
    )
    
    try:
        repo = UsageHistoryRepository()
        return await repo.create_record(history_record)
    except Exception as e:
        print(f"Error recording usage history: {e}")
        raise
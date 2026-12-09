from typing import Optional, List
from datetime import datetime, timezone
from boto3.dynamodb.conditions import Key
from pydantic.alias_generators import to_camel
from src.db import get_db
from src.models.base import BaseApiModel


class Pc(BaseApiModel):
    pc_id: str
    owner_id: Optional[str] = None
    owner_name: Optional[str] = None
    type: str
    status: str = "Unused"  # InUse, Unused, PendingDisposal, Disposed
    pc_name: Optional[str] = None
    cpu: Optional[str] = None
    memory: Optional[str] = None
    storage: Optional[str] = None
    os: Optional[str] = None
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    gpu: Optional[str] = None
    serial_number: Optional[str] = None
    created_at: str
    updated_at: str


class PcCreateRequest(BaseApiModel):
    owner_id: str
    specs_text: Optional[str] = None
    pc_type: str = "N"
    pc_name: Optional[str] = None
    cpu: Optional[str] = None
    memory: Optional[str] = None
    storage: Optional[str] = None
    os: Optional[str] = None
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    gpu: Optional[str] = None
    serial_number: str | None = None


class PcParseRequest(BaseApiModel):
    specs_text: str


class PcUpdateRequest(BaseApiModel):
    pc_name: str | None = None
    os: str | None = None
    cpu: str | None = None
    memory: str | None = None
    storage: str | None = None
    model: str | None = None
    serial_number: str | None = None
    manufacturer: str | None = None
    gpu: str | None = None


class PcReturnRequest(BaseApiModel):
    user_id: str
    return_reason: str
    pc_status_at_return: str


class PcRepository:
    def __init__(self, table=None):
        self.table = table if table is not None else get_db()

    def create_pc(self, pc: Pc) -> Pc:
        """PCを新規作成"""
        item = pc.model_dump(by_alias=True, exclude_none=True, exclude={"owner_name"})
        self.table.put_item(Item=item)
        return pc

    def get_pc_by_id(self, pc_id: str) -> Optional[Pc]:
        """PC IDでPCを取得"""
        response = self.table.get_item(Key={"pcId": pc_id})
        if "Item" in response:
            return Pc(**response["Item"])
        return None

    def get_pcs_by_owner_id(self, owner_id: str) -> List[Pc]:
        """所有者IDでPCを取得"""
        response = self.table.query(
            IndexName="ownerId-index",
            KeyConditionExpression=Key("ownerId").eq(owner_id),
        )
        return [Pc(**item) for item in response.get("Items", [])]

    def update_pc(self, pc_id: str, update_data: dict) -> Optional[Pc]:
        """PCを更新"""
        normalized: dict[str, object] = {}
        for raw_key, value in update_data.items():
            if value is None:
                continue
            camel_key = to_camel(raw_key)
            if camel_key in {"pcId", "ownerName", "updatedAt"}:
                continue
            normalized[camel_key] = value
        normalized["updatedAt"] = datetime.now(timezone.utc).isoformat()

        expression_names = {f"#f{idx}": key for idx, key in enumerate(normalized.keys())}
        expression_values = {f":v{idx}": val for idx, val in enumerate(normalized.values())}
        set_clauses = [f"#f{idx} = :v{idx}" for idx in range(len(normalized))]

        response = self.table.update_item(
            Key={"pcId": pc_id},
            UpdateExpression="SET " + ", ".join(set_clauses),
            ExpressionAttributeNames=expression_names,
            ExpressionAttributeValues=expression_values,
            ReturnValues="ALL_NEW",
        )
        if "Attributes" in response:
            return Pc(**response["Attributes"])
        return None

    def delete_pc(self, pc_id: str) -> bool:
        """PCを削除"""
        self.table.delete_item(Key={"pcId": pc_id})
        return True

    def get_all_pcs(self) -> List[Pc]:
        """すべてのPCを取得"""
        response = self.table.scan()
        return [Pc(**item) for item in response.get("Items", [])]

    def get_pcs_by_status(self, status: str) -> List[Pc]:
        """ステータスでPCを取得"""
        response = self.table.query(
            IndexName="status-index",
            KeyConditionExpression=Key("status").eq(status),
        )
        return [Pc(**item) for item in response.get("Items", [])]
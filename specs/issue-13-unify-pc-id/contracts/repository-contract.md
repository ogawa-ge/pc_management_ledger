# Internal Repository Contract: PC / UsageHistory データアクセス層

**Feature**: `specs/issue-13-unify-pc-id` | **Date**: 2026-12-09

## 1. 外部インターフェース（HTTP API / UI）への影響

- **変更なし**: 既存の HTTP エンドポイント（`GET /api/pcs`, `GET /api/pcs/{pc_id}`, `POST /api/pcs`, `PATCH /api/pcs/{pc_id}`, `POST /api/pcs/{pc_id}/return`, `PATCH /api/pcs/{pc_id}/status` 等）およびフロントエンド画面の契約は一切変更しない。

## 2. 内部モジュール契約

### 2.1 `src.db.get_db()` (`backend/ecs/src/db.py`)

- 環境変数 `PCS_TABLE_NAME`（未設定時は `"PCs"`）の DynamoDB `Table` リソースを返す。

### 2.2 `PcRepository` (`backend/ecs/src/models/pc.py`)

- `__init__(self, table=None)`: `table` 未指定時は `get_db()` の `Table` を使用する。
- `create_pc(self, pc: Pc) -> Pc`: `pc.model_dump(by_alias=True, exclude_none=True, exclude={"owner_name"})` を `put_item(Item=...)` に渡す。
- `get_pc_by_id(self, pc_id: str) -> Optional[Pc]`: `get_item(Key={"pcId": pc_id})` を呼び出し、`Item` があれば `Pc(**response["Item"])`、なければ `None` を返す。
- `get_pcs_by_owner_id(self, owner_id: str) -> List[Pc]`: `query(IndexName="ownerId-index", KeyConditionExpression=Key("ownerId").eq(owner_id))` を呼び出し、`response.get("Items", [])` から `Pc` リストを返す。
- `update_pc(self, pc_id: str, update_data: dict) -> Optional[Pc]`:
  - 引数 `update_data` を破壊せず新しい辞書を作成し、各キーを `to_camel` で正規化したうえで `pcId`・`ownerName`・`updatedAt`・値 `None` を除外し、`updatedAt`（`datetime.now(timezone.utc).isoformat()`）を 1 回だけ設定する。
  - `update_item(Key={"pcId": pc_id}, UpdateExpression="SET ...", ExpressionAttributeNames=..., ExpressionAttributeValues=..., ReturnValues="ALL_NEW")` を呼び出し、`Attributes` があれば `Pc(**response["Attributes"])`、なければ `None` を返す。
- `delete_pc(self, pc_id: str) -> bool`: `delete_item(Key={"pcId": pc_id})` を呼び出し `True` を返す。
- `get_all_pcs(self) -> List[Pc]` / `get_pcs_by_status(self, status: str) -> List[Pc]`: 既存のメソッドシグネチャを維持し、`Key("status").eq(status)` および `response.get("Items", [])` を使用して安全に返す。

### 2.3 `UsageHistoryRepository` (`backend/ecs/src/models/usage_history.py`)

- `__init__(self, table=None)`: `table` 未指定時は `dynamodb.Table(os.getenv("USAGE_HISTORY_TABLE_NAME", "PCUsageHistories"))` を使用する。
- `create_record(self, record: UsageHistory) -> UsageHistory`: `record.model_dump(by_alias=True, exclude_none=True)` を `put_item(Item=...)` に渡す。
- `get_by_pc_id(self, pc_id: str) -> List[UsageHistory]`: `KeyConditionExpression="pcId = :pcId"`, `ExpressionAttributeValues={":pcId": pc_id}` で `query` を呼び出す。
- `get_by_user_id(self, user_id: str) -> List[UsageHistory]`: `FilterExpression="userId = :userId"`, `ExpressionAttributeValues={":userId": user_id}` で `scan` を呼び出す。

# Phase 1: Data Model — PCおよびPC利用履歴データアクセス層の識別子統一

**Feature**: `specs/issue-13-unify-pc-id` | **Date**: 2026-12-09

本機能では DynamoDB テーブル構造および Pydantic モデルのフィールド定義自体は変更せず、データアクセス層（Repository）が DynamoDB へ入出力する際のキー名・属性名マッピングを既存の正規キャメルケース定義へ統一する。

## 1. 境界変換ルール（共通原則）

- **Python 内部（Pydantic モデル属性・関数引数）**: `snake_case`（例: `pc_id`, `owner_id`, `user_id`, `created_at`, `updated_at`）
- **DynamoDB 永続化属性・キースキーマおよび API JSON**: `camelCase`（例: `pcId`, `ownerId`, `userId`, `createdAt`, `updatedAt`）
- `BaseApiModel`（`alias_generator=to_camel`, `populate_by_name=True`）により、DynamoDB から取得した `camelCase` 辞書は `Pc(**item)` / `UsageHistory(**item)` でそのまま読み込め、保存時は `model_dump(by_alias=True, exclude_none=True)` で `camelCase` へ出力する。

## 2. 対象エンティティとキー制約

### 2.1 PC（DynamoDB Table: `PCs` / `PcRepository`）

| Python モデル属性 (`Pc`) | DynamoDB 属性名 | キー種別・永続化ルール |
| :--- | :--- | :--- |
| `pc_id` | `pcId` | **Partition Key (必須・文字列)**。`get_item` / `update_item` / `delete_item` の `Key={"pcId": pc_id}` に使用。`update_pc` の `SET` 対象からは除外 |
| `owner_id` | `ownerId` | 所有者識別子（任意・文字列）。`get_pcs_by_owner_id` の `Key("ownerId").eq(owner_id)` に使用 |
| `owner_name` | *(保存しない)* | 表示解決用属性（ユビキタス言語規定により DB 非保存。`create_pc` / `update_pc` で除外） |
| `status` | `status` | ステータス文字列（`InUse` / `Unused` / `PendingDisposal` / `Disposed`）。`get_pcs_by_status` の `Key("status").eq(status)` に使用 |
| `type`, `pc_name`, `cpu`, `memory`, `storage`, `os`, `manufacturer`, `model`, `gpu`, `serial_number`, `created_at` | `type`, `pcName`, `cpu`, `memory`, `storage`, `os`, `manufacturer`, `model`, `gpu`, `serialNumber`, `createdAt` | トップレベル `camelCase` 属性として保存 |
| `updated_at` | `updatedAt` | 更新日時（タイムゾーン付き UTC ISO 8601 文字列 `datetime.now(timezone.utc).isoformat()`）。`update_pc` 実行時に一意に自動設定 |

### 2.2 UsageHistory（DynamoDB Table: `PCUsageHistories` / `UsageHistoryRepository`）

> **Note**: `UsageHistory` モデルのフィールド構成自体の見直しは Issue #43 のスコープであるため変更しない。本 Issue では Repository が使用する識別子のみを `camelCase` に統一する。

| Python モデル属性 (`UsageHistory`) | DynamoDB 参照・保存属性名 | 本 Issue での統一ルール |
| :--- | :--- | :--- |
| `pc_id` | `pcId` | `get_by_pc_id` の条件式で `pcId = :pcId` を使用、`create_record` で `pcId` として出力 |
| `user_id` | `userId` | `get_by_user_id` のフィルタ式で `userId = :userId` を使用、`create_record` で `userId` として出力 |
| その他属性（`id`, `action`, `old_status`, `new_status`, `reason`, `condition`, `created_at`） | `model_dump(by_alias=True, exclude_none=True)` による `camelCase` | `None` でない属性のみ `camelCase` で出力 |

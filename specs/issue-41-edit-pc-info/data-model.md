# Phase 1: Data Model — PC基本情報・スペック情報編集機能

**Feature**: `specs/issue-41-edit-pc-info` | **Date**: 2026-12-02

本機能では新規の DynamoDB テーブルや新規カラムの追加は行わず、既存の `PCs`・`Users`・`PCUsageHistories`・`SystemActivity` テーブルを利用する。

## 1. 対象エンティティ

### 1.1 PC（DynamoDB Table: `PCs`）

| DynamoDB 属性名 | Python モデル属性 (`Pc`) | 型 | 本機能での扱い | バリデーション・ルール |
| :--- | :--- | :--- | :--- | :--- |
| `pcId` (PK) | `pc_id` | String | **読み取り専用（変更不可）** | パスパラメータで指定。存在しない場合は `404` |
| `ownerId` | `owner_id` | String | **読み取り専用（変更不可）** | 一般ユーザー権限判定に使用（`ownerId == principal.user_id`） |
| `type` | `type` | String | **読み取り専用（変更不可）** | 管理番号プレフィックスと紐づくため変更不可 |
| `status` | `status` | String | **読み取り専用（変更不可）** | 一般ユーザー権限判定に使用（`status == "InUse"`） |
| `pcName` | `pc_name` | String | **編集可（必須）** | 前後空白トリム後に空文字不可 |
| `os` | `os` | String | **編集可（必須）** | 前後空白トリム後に空文字不可 |
| `cpu` | `cpu` | String | **編集可（必須）** | 前後空白トリム後に空文字不可 |
| `memory` | `memory` | String | **編集可（必須）** | 前後空白トリム後に空文字不可 |
| `storage` | `storage` | String | **編集可（必須）** | 前後空白トリム後に空文字不可 |
| `model` | `model` | String | **編集可（必須）** | 前後空白トリム後に空文字不可 |
| `serialNumber` | `serial_number` | String | **編集可（必須）** | 前後空白トリム後に空文字不可 |
| `manufacturer` | `manufacturer` | String / 未設定 | **編集可（任意）** | 前後空白トリム。空文字または `null` の場合は属性を `REMOVE` |
| `gpu` | `gpu` | String / 未設定 | **編集可（任意）** | 前後空白トリム。空文字または `null` の場合は属性を `REMOVE` |
| `createdAt` | `created_at` | String (ISO 8601) | **読み取り専用（変更不可）** | 既存値を維持 |
| `updatedAt` | `updated_at` | String (ISO 8601) | **自動更新** | 保存成功時にサーバー現在時刻（UTC ISO 8601）へ更新 |

> **Note**: `ownerName` は DynamoDB には保存せず、既存の `_resolve_owner_name` により `Users` テーブルから都度解決して API レスポンスへ付与する。

### 1.2 User（DynamoDB Table: `Users`）

- 参照のみ。`get_request_principal` による認証・ロール（`Admin` / `User`）判定、およびレスポンス時の `ownerName` 解決に使用する。

### 1.3 PCUsageHistories（DynamoDB Table: `PCUsageHistories`）

編集保存操作（値の変更がない保存を含む）の操作ログ（ユビキタス言語: PC情報更新ログ）として、以下のレコードを `PCs` 更新と同一の `transact_write_items` で `Put` する。

| DynamoDB 属性名 (`Entity.field`) | 型 | 設定値・ルール |
| :--- | :--- | :--- |
| `historyId` (`PCUsageHistories.historyId`, PK) | String | UUID v4（`attribute_not_exists(historyId)`） |
| `pcId` (`PCUsageHistories.pcId`) | String | 更新対象の `pcId` |
| `userId` (`PCUsageHistories.userId`) | String | 更新を実行した操作者の `principal.user_id` |
| `status` (`PCUsageHistories.status`) | String | 対象 PC の現在ステータス（変更なし） |
| `reason` (`PCUsageHistories.reason`) | String | 固定値 `"info_updated"` |
| `date` (`PCUsageHistories.date`) | String (ISO 8601) | 更新日時（`PC.updatedAt` と同一の UTC ISO 8601 時刻） |

### 1.4 SystemActivity（DynamoDB Table: `SystemActivity`）

- 既存の `IdempotencyService` により、キー `entityId = "request#{Idempotency-Key}"` で `operation = "update_pc"` の冪等レコードを管理する。
- `PCs` テーブルの `Update`（index 0）、`PCUsageHistories` テーブルへの `Put`（index 1）、および `SystemActivity` の `Update`（index 2）を同一の `transact_write_items` でアトミックに実行する。
- **トランザクション競合時のエラー変換ルール**: `TransactionCanceledException` 発生時は `CancellationReasons` を検査し、index 0（`PCs` `Update`）が `ConditionalCheckFailed` の場合のみ、一般ユーザーは `403 Forbidden`（オーナー／`InUse` 条件不一致）、管理者は `404 Not Found`（`attribute_exists(pcId)` 不一致）へ変換する。index 1 または index 2（冪等オーナーフェンス失敗等）のキャンセルは `403` へ変換せず `500` 系エラーとして伝播する。

## 2. リクエストモデル（新規追加）

### `PcUpdateRequest` (`backend/ecs/src/models/pc.py`)

`BaseApiModel` を継承し、camelCase（JSON）と snake_case（Python）の双方を受け付ける。

| JSON フィールド | Python 属性 | 型 | 必須 / 任意 | 正規化ルール |
| :--- | :--- | :--- | :--- | :--- |
| `pcName` | `pc_name` | `Optional[str]` | 必須（エンドポイント検証） | `strip()` 後、空なら `400` |
| `os` | `os` | `Optional[str]` | 必須（エンドポイント検証） | `strip()` 後、空なら `400` |
| `cpu` | `cpu` | `Optional[str]` | 必須（エンドポイント検証） | `strip()` 後、空なら `400` |
| `memory` | `memory` | `Optional[str]` | 必須（エンドポイント検証） | `strip()` 後、空なら `400` |
| `storage` | `storage` | `Optional[str]` | 必須（エンドポイント検証） | `strip()` 後、空なら `400` |
| `model` | `model` | `Optional[str]` | 必須（エンドポイント検証） | `strip()` 後、空なら `400` |
| `serialNumber` | `serial_number` | `Optional[str]` | 必須（エンドポイント検証） | `strip()` 後、空なら `400` |
| `manufacturer` | `manufacturer` | `Optional[str]` | 任意 | `strip()` 後、空なら `None`（属性削除） |
| `gpu` | `gpu` | `Optional[str]` | 任意 | `strip()` 後、空なら `None`（属性削除） |

> 変更不可フィールド（`pcId`, `ownerId`, `type`, `status`, `createdAt`, `updatedAt`）がリクエストに含まれてもモデル定義に含めないため無視され、DynamoDB の `UpdateExpression` 対象にならない。

## 3. 状態遷移・履歴への影響

- `status` および `ownerId` は変更されないため、状態遷移は発生しない。
- `ReturnRecords` への書き込みは行わない。
- `PCUsageHistories` へは、保存成功ごと（変更なしでの保存を含む）に `reason = "info_updated"` の操作ログレコードを 1 件追加する。

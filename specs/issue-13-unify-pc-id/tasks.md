---
description: "Task list for Issue #13: PCおよびPC利用履歴データアクセス層の識別子統一（pcId）"
---

# Tasks: PCおよびPC利用履歴データアクセス層の識別子統一（pcId）

**Input**: Design documents from `/specs/issue-13-unify-pc-id/`

**Prerequisites**: [plan.md](plan.md) (required), [spec.md](spec.md) (required for user stories), [research.md](research.md), [data-model.md](data-model.md), [contracts/repository-contract.md](contracts/repository-contract.md), [quickstart.md](quickstart.md)

**Tests**: Issue #13 の完了条件および `spec.md`（SC-001〜SC-002）に従い、単体テスト（pytest）タスクを含む。

**Organization**: タスクはユーザーストーリー単位（US1 [P1] → US2 [P1]）でグループ化し、最小スコープ（バックエンド既存3ファイル＋新規テスト1ファイル）に限定している。

## Format: `[ID] [P?] [Story] Description`

- **[P]**: 並列実行可能（異なるファイル・未完了タスクへの依存なし）
- **[Story]**: 対応するユーザーストーリー（`US1`, `US2`）
- 各タスクに具体的な対象ファイルパスを記載

## Path Conventions

- **Backend (ECS FastAPI)**: `backend/ecs/src/`, `backend/ecs/tests/`

---

## Phase 1: Setup (前提確認)

**Purpose**: 着手前の既存単体テストベースラインと対象3ファイルの現状を確認する

- [X] T001 `backend/ecs` で既存 pytest ベースラインを確認し、修正対象ファイル（`backend/ecs/src/db.py`, `backend/ecs/src/models/pc.py`, `backend/ecs/src/models/usage_history.py`）の現状を確認する

---

## Phase 2: Foundational (共通 DB テーブル参照の正規化)

**Purpose**: `PcRepository` が依存する共通テーブル取得関数のテーブル名を正規化する

**⚠️ CRITICAL**: User Story 1 の着手前に完了する

- [X] T002 `get_db()` が環境変数 `PCS_TABLE_NAME`（未設定時は `"PCs"`）の DynamoDB `Table` リソースを返すよう修正する（`backend/ecs/src/db.py`）。[contracts/repository-contract.md](contracts/repository-contract.md) §2.1 に準拠

**Checkpoint**: 正規の `"PCs"` テーブル参照が準備完了

---

## Phase 3: User Story 1 - PCデータ操作のキー識別子・属性名統一 (Priority: P1) 🎯 MVP

**Goal**: `PcRepository` のすべての操作が正規キー（`pcId` / `ownerId`）およびトップレベル `camelCase` 属性（`ownerName` 非保存）で動作し、キースキーマ不一致エラーが発生しないようにする

**Independent Test**: モックテーブルを用いた単体テストで `PcRepository` の全操作（登録・単一取得・所有者検索・ステータス検索・全件取得・更新・削除）を呼び出し、DynamoDB へ渡されるキー・属性名が 100% 正規定義と一致することを確認する

### Implementation for User Story 1

- [X] T003 [US1] `PcRepository` のキー識別子および永続化属性名を統一する（`backend/ecs/src/models/pc.py`）。`boto3.dynamodb.conditions.Key` の import 追加、`__init__(self, table=None)` の `table or get_db()` 対応（辞書添字アクセス廃止）、および [data-model.md](data-model.md) の `Pc.pc_id`, `Pc.owner_id`, `Pc.owner_name`, `Pc.status`, `Pc.type`, `Pc.pc_name`, `Pc.cpu`, `Pc.memory`, `Pc.storage`, `Pc.os`, `Pc.manufacturer`, `Pc.model`, `Pc.gpu`, `Pc.serial_number`, `Pc.created_at`, `Pc.updated_at` 定義に準拠した `create_pc`（`by_alias=True, exclude_none=True, exclude={"owner_name"}`）、`get_pc_by_id` / `delete_pc`（`Key={"pcId": pc_id}`）、`get_pcs_by_owner_id` / `get_all_pcs` / `get_pcs_by_status`（`Key("ownerId").eq(owner_id)`・`response.get("Items", [])`）、`update_pc`（`Key={"pcId": pc_id}`、引数非破壊で `to_camel` 正規化後に `pcId`・`ownerName`・`updatedAt` を除外のうえ `datetime.now(timezone.utc).isoformat()` の `updatedAt` を一意に設定するトップレベル `SET`、`Attributes` 不在時は `None` 返却）を実装
- [X] T004 [US1] `get_db` および `PcRepository` の全操作（テーブル名解決・`create_pc` の `camelCase` 出力と `ownerName` 除外・`get_pc_by_id`・`get_pcs_by_owner_id`・`get_pcs_by_status`・`get_all_pcs`・`update_pc` の引数非破壊／重複なし `updatedAt`（UTCタイムゾーン付き）／`Attributes` 不在時 `None`・`delete_pc`）を検証する単体テストを作成する（`backend/ecs/tests/test_repository_key_unification.py`）

**Checkpoint**: User Story 1（`PCs` テーブルのデータアクセス層統一）が単体で動作・検証完了

---

## Phase 4: User Story 2 - PC利用履歴データ操作のキー識別子・属性名統一 (Priority: P1)

**Goal**: `UsageHistoryRepository` の識別子および保存属性名を正規の `camelCase`（`pcId` / `userId`）に統一する（クラス削除やスキーマ再設計は行わず Issue #43 との境界を維持）

**Independent Test**: モックテーブルを用いた単体テストで `UsageHistoryRepository` の操作（登録・管理番号検索・ユーザー検索）を呼び出し、`pcId` / `userId` および `camelCase` 属性名が使用されることを確認する

### Implementation for User Story 2

- [X] T005 [P] [US2] `UsageHistoryRepository` のキー識別子および永続化属性名を統一する（`backend/ecs/src/models/usage_history.py`）。`__init__(self, table=None)` のモック注入対応、および [data-model.md](data-model.md) の `UsageHistory.pc_id`, `UsageHistory.user_id`, `UsageHistory.id`, `UsageHistory.action`, `UsageHistory.old_status`, `UsageHistory.new_status`, `UsageHistory.reason`, `UsageHistory.condition`, `UsageHistory.created_at` 定義に準拠した `create_record`（`by_alias=True, exclude_none=True`）、`get_by_pc_id`（`pcId = :pcId`）、`get_by_user_id`（`userId = :userId`）を実装
- [X] T006 [US2] `UsageHistoryRepository` の単体テスト（`create_record` の `camelCase` 出力・`get_by_pc_id` の `table.query` 引数 `pcId = :pcId` 明示検証・`get_by_user_id` の `table.scan` 引数 `userId = :userId` 明示検証・`get_all`）を追加する（`backend/ecs/tests/test_repository_key_unification.py`）

**Checkpoint**: User Story 1 および User Story 2 の両データアクセス層の統一・単体テストが完了

---

## Phase 5: Polish & Cross-Cutting Concerns

**Purpose**: 既存機能を含む全テスト回帰確認・旧キー残存ゼロ確認・スコープ逸脱ゼロ確認を行う

- [X] T007 `backend/ecs` で `pytest` 全テストスイート（新規テスト＋PC登録・取得・編集・返却・ステータス変更の既存テスト）を実行し、全件パスすることを確認する（`backend/ecs/tests/`）
- [X] T008 [quickstart.md](quickstart.md) に従い、`backend/ecs/src/` 配下に旧キー（`pc_id` / `owner_id` / `user_id` / `'pcs'`）による DynamoDB キー指定が残っていないこと、および `git status` / `git diff --stat` で `plan.md` 記載の 4 ファイル以外に変更がないことを確認する

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: 依存なし — 即時開始可能
- **Phase 2 (Foundational)**: Phase 1 完了後に実施 — US1 の前提
- **Phase 3 (US1 - P1)** & **Phase 4 (US2 - P1)**:
  - `T003`（`models/pc.py`）は `T002`（`db.py`）完了後に実施
  - `T005`（`models/usage_history.py`）は `T002`・`T003` と別ファイルのため並列実行可能
  - `T006` は同一テストファイル（`test_repository_key_unification.py`）を更新するため `T004` の後に実施
- **Phase 5 (Polish)**: 全ストーリー完了後に実施

### Parallel Opportunities

- `T003`（`backend/ecs/src/models/pc.py`）と `T005`（`backend/ecs/src/models/usage_history.py`）は異なるファイルのため並列実行可能

### Parallel Example

```text
# T002 完了後、2つのモデルファイルを並列で修正可能:
Task T003: PcRepository のキー・属性名統一 (backend/ecs/src/models/pc.py)
Task T005: UsageHistoryRepository のキー・属性名統一 (backend/ecs/src/models/usage_history.py)
```

---

## Implementation Strategy

### MVP First (Phase 1 → Phase 2 → Phase 3)

1. `T001`〜`T002` でベースライン確認と `db.py` の `"PCs"` テーブル参照を修正
2. `T003`〜`T004`（US1）で Issue #13 本丸の `PCs` テーブル操作を `pcId` に統一しテスト検証
3. `T005`〜`T006`（US2）で `UsageHistoryRepository` の `pcId` / `userId` を統一しテスト追加
4. `T007`〜`T008` で既存テスト全件パスとスコープ確認を実施

## Notes

- 未実装の後続機能（Issue #42 / #43 等）への影響を防ぐため、クラス・関数の削除は一切行わない（削除は機能実装完了後に別 Issue で実施）
- 稼働中 API（`main.py` / `pc_service.py`）、フロントエンド、および CDK インフラ定義は一切変更しない

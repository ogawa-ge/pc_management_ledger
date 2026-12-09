# Quickstart Validation Guide: PCおよびPC利用履歴データアクセス層の識別子統一

**Feature**: `specs/issue-13-unify-pc-id` | **Date**: 2026-12-09

本ガイドは、Issue #13 のピンポイント修正後にキー識別子の統一および既存機能の無影響を確認する手順を定義する。詳細は [data-model.md](data-model.md) および [repository-contract.md](contracts/repository-contract.md) を参照。

## 1. バックエンド単体テスト（pytest）

```powershell
$env:AWS_DEFAULT_REGION="ap-northeast-1"
$env:AWS_ACCESS_KEY_ID="dummy"
$env:AWS_SECRET_ACCESS_KEY="dummy"
$env:PYTHONPATH=(Resolve-Path .).Path
cd backend/ecs
pytest --ignore=tests/test_gemini_api_key.py --ignore=tests/test_gemini_direct.py -q
```

### 検証項目
1. **`PcRepository` 単体テスト** (`tests/test_repository_key_unification.py`):
   - `get_db()` が `"PCs"`（または `PCS_TABLE_NAME`）テーブルを参照し、`PcRepository()` がエラーなく初期化できること。
   - `create_pc` が `pcId` / `ownerId` 等の camelCase 属性で `put_item` を呼び出し、`pc_id` および `ownerName` を含まないこと。
   - `get_pc_by_id`（存在時・未存在時）、`update_pc`、`delete_pc` がすべて `Key={"pcId": ...}` で DynamoDB を呼び出すこと。
   - `get_pcs_by_owner_id` が `Key("ownerId").eq(...)`、`get_pcs_by_status` が `Key("status").eq(...)` を使用すること。
2. **`UsageHistoryRepository` 単体テスト** (`tests/test_repository_key_unification.py`):
   - `create_record` が `pcId` / `userId` 等の camelCase 属性で `put_item` を呼び出すこと。
   - `get_by_pc_id` が `pcId = :pcId`、`get_by_user_id` が `userId = :userId` を使用すること。
3. **既存機能テストの回帰確認**:
   - PCの登録・一覧・詳細・編集更新・返却・ステータス変更に関する既存単体テストが全件パスすること。

## 2. 旧キー残存ゼロとスコープ確認

```powershell
git status --short
git diff --stat
```

- `backend/ecs/src/` 配下に `Key={"pc_id"`、`Key("owner_id")`、`"pc_id = :pc_id"`、`"user_id = :user_id"`、`Table('pcs')` が残っていないこと。
- 変更対象ファイルが `db.py`、`models/pc.py`、`models/usage_history.py`、および新規テストファイルのみに限定されており、稼働中 API（`main.py` / `pc_service.py`）やフロントエンド・インフラ定義に変更がないこと。

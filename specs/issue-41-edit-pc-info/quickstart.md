# Quickstart Validation Guide: PC基本情報・スペック情報編集機能

**Feature**: `specs/issue-41-edit-pc-info` | **Date**: 2026-12-02

本ガイドは、Issue #41 の実装後にバックエンド単体テストおよびローカル画面動作確認を行うための検証手順を定義する。API 仕様とデータモデルの詳細は [pc-update-api.md](contracts/pc-update-api.md) および [data-model.md](data-model.md) を参照。

## 1. バックエンド単体テスト（pytest）

### 前提条件
- `backend/ecs` の仮想環境（または pytest / ruff が利用可能な Python 環境）がセットアップ済みであること。

### 実行コマンド

```powershell
cd backend/ecs
pytest
```

### 検証すべき主なテストケース
1. **ルートインベントリ検証** (`tests/test_state_changing_route_inventory.py`):
   - `("PATCH", "/api/pcs/{pc_id}")` が冪等状態変更ルートとして登録され、全テストがパスすること。
2. **認可制御** (`tests/test_pc_update_api.py`):
   - 管理者が全ステータス（`InUse`, `Unused`, `PendingDisposal`, `Disposed`）および他者オーナーの PC を更新でき、`200 OK` で最新 `updatedAt` と解決済み `ownerName` が返ること。
   - 一般ユーザーが自身がオーナーかつ `InUse` の PC を更新できること。
   - 一般ユーザーが他人オーナーの PC、または自身オーナーでも `Unused` / `PendingDisposal` / `Disposed` の PC を更新しようとした場合、`403 Forbidden` となり DynamoDB 更新が呼ばれないこと。
3. **バリデーションと任意項目クリア**:
   - 必須 7 項目（`pcName`, `os`, `cpu`, `memory`, `storage`, `model`, `serialNumber`）のいずれかが空または空白のみの場合、`400 Bad Request` が返ること。
   - 任意項目（`manufacturer`, `gpu`）を空文字または `null` で送信した場合、DynamoDB `UpdateExpression` で `REMOVE` されること。
   - リクエストに `ownerId` / `status` / `type` / `pcId` が含まれても更新対象にならないこと。
4. **存在しない PC と冪等性**:
   - 存在しない `pc_id` に対して `404 Not Found` が返ること。
   - 同一 `Idempotency-Key` かつ同一リクエストの再送時にキャッシュ済み応答がリプレイされ、異なる内容での再利用時は `409 Conflict` となること。

## 2. フロントエンドビルド・型チェック

```powershell
cd frontend
npm run build
```

- TypeScript 型エラーおよび Next.js ビルドエラーが発生しないこと。

## 3. ローカル実機（ブラウザ）動作確認シナリオ

### 起動手順
- バックエンド（ECS FastAPI）およびフロントエンド（Next.js `npm run dev`）を起動し、ログインする。

### 確認シナリオ
1. **編集ボタンの表示制御（US3）**:
   - 一般ユーザーで「自身がオーナーかつ利用中」の PC 詳細画面を開き、「編集」ボタンが表示されることを確認。
   - 一般ユーザーで「他人がオーナー」または「未使用」の PC 詳細画面を開き、「編集」ボタンが表示されないこと、および `/pcs/<pcId>/edit` へ直接アクセスしても編集フォームが開かず権限エラーが表示されることを確認。
   - 管理者で任意の PC 詳細画面を開き、「編集」ボタンが表示されることを確認。
2. **手動編集と必須バリデーション（US1）**:
   - 編集画面を開き、現在の 9 項目がプリセットされ、管理番号・PC種別・オーナー・ステータスが読み取り専用であることを確認。
   - 必須 7 項目のいずれかを空欄にして保存を押し、エラーメッセージが表示され保存されないことを確認。
   - 任意の項目を修正して保存し、完了メッセージ後に詳細画面へ戻って新しい値と更新された `updatedAt` が反映されていること（リロード後も維持されること）を確認。
   - 任意項目（メーカーまたは GPU）を空欄にして保存し、詳細画面で `-` 表示になることを確認。
3. **ターミナル出力からの再抽出上書き（US2）**:
   - 編集画面で PowerShell コマンドの実行結果（`BiosSerialNumber` を含む JSON）を貼り付けて「スペックを抽出」を実行。
   - 抽出された項目および `BiosSerialNumber`（画面側直接読み取り）がフォームへ反映され、未抽出項目の既存値が消えないことを確認。
   - 保存して詳細画面へ反映されることを確認。
   - 不正な JSON を貼り付けて抽出した場合、エラーが表示され既存フォーム値が壊れないことを確認。

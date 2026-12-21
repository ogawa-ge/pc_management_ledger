# Quickstart Validation Guide: 未使用PC一覧画面の認証ガード・再試行・表記統一

**Feature**: `issue-40-fix-unused-pcs` | **Date**: 2026-12-18

本ガイドは、実装完了後に [spec.md](spec.md) および [contracts/ui-unused-pcs.md](contracts/ui-unused-pcs.md) の要件が満たされていることを確認するための検証手順を示す。

## 前提条件

- ブランチ `issue-40-fix-unused-pcs` をチェックアウトしていること
- `frontend/` の依存パッケージがインストール済みであること

## 1. 静的検証（型チェック・プロダクションビルド）

```powershell
Set-Location frontend
npx tsc --noEmit
npm run build
```

- **期待結果**: 型エラー・ビルドエラーがともに 0 件で完了すること。

## 2. 画面動作検証シナリオ

フロントエンド開発サーバー（`npm run dev`）を起動し、ブラウザおよび開発者ツール（Network タブ）で以下を確認する。

### シナリオ A: 未ログイン時の認証ガード（FR-001, FR-002）
1. 未ログイン状態（ログアウト済み、またはシークレットウィンドウ）で `/pcs/unused` を直接開く。
2. **期待結果**:
   - `/login` へ自動的にリダイレクトされる。
   - Network タブに `/api/pcs?status=Unused` へのリクエストが発生していない。

### シナリオ B: ログイン済み表示と既存機能の維持（FR-003, FR-004）
1. ログインした状態で `/pcs/unused` を開く。
2. **期待結果**:
   - セッション確認中は見出し・「全PC一覧へ戻る」リンクを残したまま「ログイン状態を確認しています。」が表示される。
   - 認証完了後に一覧取得が開始され、ECS 起動待機中表示（コールドスタート時）・0件表示（「未使用のPCはありません。」）・一覧表示が正常に動作する。
   - 「全PC一覧へ戻る」リンクから `/pcs` へ遷移できる。

### シナリオ C: エラー時の再試行操作（FR-005, FR-006）
1. Network タブで `/api/pcs?status=Unused` をオフラインまたはブロックし、`/pcs/unused` を開く。
2. **期待結果**:
   - 「未使用PC一覧を取得できませんでした。時間をおいて再試行してください。」と「再試行」ボタンが表示される。
3. ブロックを解除して「再試行」ボタンを押下する。
4. **期待結果**:
   - ページリロードなしで再取得が実行され、未使用PC一覧が表示される。

### シナリオ D: PC種別・スペック項目・登録日の表記統一（FR-007, FR-008, FR-009）

実データに `Unknown` や不正な登録日を持つ未使用PCは通常存在しないため、Chrome DevTools の **Local Overrides（レスポンスの上書き）** でダミー応答に差し替えて確認する（DB・コードは変更しない）。

1. ログイン済みで `/pcs/unused` を開き、DevTools の Network タブで `/api/pcs?status=Unused` のリクエストを右クリック →「Override content（コンテンツをオーバーライド）」を選ぶ（初回は上書き保存用のローカルフォルダを指定して許可する）。
2. 上書きするレスポンス本文を以下のダミーデータに置き換えて保存する（実データ・実シリアル番号は含めない）。

   ```json
   [
     { "pcId": "N-901", "type": "Notebook", "status": "Unused", "manufacturer": "DummyMaker", "model": "Dummy Book 14", "cpu": "Dummy CPU", "memory": "16.0", "storage": "512.0", "os": "Windows 11 Pro", "createdAt": "2026-12-01T00:00:00", "updatedAt": "2026-12-01T00:00:00" },
     { "pcId": "D-901", "type": "Desktop", "status": "Unused", "manufacturer": "Unknown", "model": "", "cpu": null, "memory": "unknown", "storage": "  ", "os": "Unknown", "createdAt": "not-a-date", "updatedAt": "2026-12-01T00:00:00" },
     { "pcId": "N-902", "type": "N", "status": "Unused", "createdAt": "", "updatedAt": "2026-12-01T00:00:00" }
   ]
   ```

3. ページを再読み込みし、テーブルを確認する（確認後は Local Overrides を無効化する）。
2. **期待結果**:
   - [data-model.md](data-model.md) の変換ルール通り、タイプは「ノートパソコン」「デスクトップパソコン」、未設定/`Unknown` は `-`、有効な登録日は日本語日付形式、不正な登録日は `Invalid Date` にならず `-` で表示される。
   - 具体的には以下のとおり表示されること。

   | 管理番号 | タイプ | メーカー | モデル | CPU | メモリ | ストレージ | OS | 登録日 |
   | --- | --- | --- | --- | --- | --- | --- | --- | --- |
   | N-901 | ノートパソコン | DummyMaker | Dummy Book 14 | Dummy CPU | 16.0 | 512.0 | Windows 11 Pro | 2026/12/1 |
   | D-901 | デスクトップパソコン | - | - | - | - | - | - | - |
   | N-902 | ノートパソコン | - | - | - | - | - | - | - |

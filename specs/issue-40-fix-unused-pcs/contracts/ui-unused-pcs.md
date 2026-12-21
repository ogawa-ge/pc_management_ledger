# UI Contract: 未使用PC一覧画面（`/pcs/unused`）

**Feature**: `issue-40-fix-unused-pcs` | **Date**: 2026-12-18

本契約は、`frontend/src/app/pcs/unused/page.tsx` および関連する共通一覧状態表示コンポーネント `frontend/src/components/pc-list-state.tsx` の振る舞い契約を定義する。バックエンド API 契約（`GET /api/pcs?status=Unused`）に変更はない。

## 1. 認証・遷移契約（`/pcs/unused`）

| 条件 | API 呼び出し | 遷移 | 表示内容 |
| --- | --- | --- | --- |
| `status === 'unauthenticated'` | 発行しない | `/login` へ `router.push` | `null`（本文非表示） |
| `status === 'loading'` | 発行しない | なし | ヘッダー（`h1`「未使用PC一覧」、説明文、`<PcListBackLink />`）＋ `<p role="status" className="ledger-notice">ログイン状態を確認しています。</p>` のみ（`<PcListState />` は描画しない。「未使用PC一覧を読み込んでいます。」との二重表示を防ぐ） |
| `status === 'authenticated'` | `getPCs('Unused', { onRetryStateChange })` を 1 回発行 | なし | ヘッダー ＋ `<PcListState allowRetry ... />` |

## 2. エラー表示・再試行契約（`PcListState` / `usePcList`）

- `unused/page.tsx` は `<PcListState allowRetry ... />` を指定する。
- `usePcList` のエラーメッセージは以下の通り統一する（`filter` の有無で再試行案内に矛盾を出さない）：
  - 401 / 403: `アクセス権限がありません。ログイン状態を確認してください。`
  - `start_timeout`: `${label}の取得が時間内に完了しませんでした。時間をおいて再試行してください。`
  - その他エラー: `${label}を取得できませんでした。時間をおいて再試行してください。`
- エラー発生時は `role="alert"` のエラーメッセージと「再試行」ボタン（`type="button"`）を表示し、押下時に `fetchPcs()` を実行する。

## 3. テーブル表示契約（`/pcs/unused`）

- 10 列構成（`['管理番号', 'タイプ', 'メーカー', 'モデル', 'CPU', 'メモリ', 'ストレージ', 'OS', '登録日', '操作']`）および `PcListTable` の `wide`・`aria-label="未使用PC一覧の表"` を維持する。
- `<PcListBackLink />`（`/pcs` 固定、「全PC一覧へ戻る」）を維持する。
- 各セルの表示ルールは [data-model.md](../data-model.md) に従う。

# UI・ナビゲーション契約: PC返却画面（`/pcs/{pcId}/return`）

**Feature**: `issue-38-return-navigation`
**Base Contract**: `specs/issue-8-improve-app-ui/contracts/ui.md`
**Reference Screen**: `frontend/src/app/pcs/[pcId]/edit/page.tsx`, `frontend/src/app/pcs/register/page.tsx`

## 1. レイアウトと統一 UI クラス

`frontend/src/app/globals.css` の Issue #8 共通スタイルのみを使用する（新規 CSS 追加なし）。

- ルート要素: `<main className="ledger-page ledger-narrow">`
- ヘッダー: `<header className="ledger-header">`
  - 見出し: `<h1>PC返却</h1>`
  - 対象表示: `<p className="ledger-description">対象の管理番号: <strong>{pcId}</strong></p>`
  - ナビゲーション領域: `<div className="ledger-actions">` 内に以下の 2 リンクを並べる
    1. `<Link href={detailHref} prefetch={false} className="ledger-action">PC詳細に戻る</Link>`
    2. `<PcListBackLink />`（`全PC一覧へ戻る` → `/pcs`）
- メインパネル: `<section className="ledger-panel">`
  - 見出し: `<h2>返却情報</h2>`
  - 説明文: `<p className="ledger-description">返却理由と返却時の状態を入力してください。* は必須項目です。</p>`

## 2. 状態別表示契約

※ 現行の成功・エラー共用 `message` 表示は廃止し、`submitSuccess` の真偽で完了表示とフォーム（および `errorMessage`）を排他的に切り替える。

### 2.1 通常入力中（`submitSuccess === false`）

- フォームを表示する（`returnReason`, `pcStatusAtReturn` の入力欄は既存維持）。
- `errorMessage` が非 null の場合のみ、`<p role="alert" className="ledger-notice ledger-error">{errorMessage}</p>` を表示し、入力済みフォーム内容を保持する。
- ECS 起動待ち・処理中表示（`<ECSLoadingState variant="inline" ... />` および処理中ステータスメッセージ）は既存位置・動作を維持する。
- フォーム下部の操作領域: `<div className="ledger-actions">` 内に以下の 2 要素を並べる
  1. `<button type="submit" className="ledger-action ledger-primary" disabled={isLoading}>返却を確定する</button>`（または送信中表示を伴うボタン）
  2. `<Link href={detailHref} prefetch={false} className="ledger-action">キャンセル</Link>`

### 2.2 返却完了・自動遷移待機中（`submitSuccess === true`）

- 返却入力フォームおよび `errorMessage` を **非表示** にする（完了直後の誤った再送信およびメッセージ重複表示を防止）。
- パネル内に完了メッセージを 1 箇所のみ表示する：
  - `<p role="status" className="ledger-notice ledger-success">返却処理が正常に完了しました。全PC一覧へ移動します。</p>`
- 完了後 **2,000ms（2 秒）** で `router.push('/pcs')` により全 PC 一覧へ自動遷移する。
- 待機中もヘッダーの「PC詳細に戻る」「全PC一覧へ戻る」は操作可能とし、手動遷移などでコンポーネントがアンマウントされた場合は `clearTimeout` で自動遷移を取り消す。

## 3. ナビゲーション・アクセシビリティ契約

- 遷移先 `detailHref` は `pcId ? /pcs/${encodeURIComponent(pcId)} : '/pcs'` とし、ブラウザ履歴に依存しない明示的なリンク遷移（`next/link`）とする。
- 「PC詳細に戻る」「全PC一覧へ戻る」「キャンセル」はいずれもフォーム送信をトリガーせず、未送信の返却処理を開始しない。
- 360 CSS px / 1280 CSS px の双方で `.ledger-actions` の `flex-wrap: wrap` により操作ボタン・リンクがはみ出さず折り返せること。
- すべてのリンク・ボタンは Tab キーでフォーカス到達でき、`:focus-visible` アウトラインが表示され、Enter（ボタンは Space も）で実行できること。

# Phase 0: Research - PC返却手続き完了後の自動画面遷移および戻る導線の追加

**調査日**: 2026-12-16
**対象ファイル**: `frontend/src/app/pcs/[pcId]/return/page.tsx`

## 1. 全画面統一 UI（Issue #8 / Issue #41）の流用方針

### Decision

`frontend/src/app/globals.css` に定義済みの Issue #8 共通スタイル（`.ledger-page.ledger-narrow`, `.ledger-header`, `.ledger-actions`, `.ledger-action`, `.ledger-primary`, `.ledger-panel`, `.ledger-notice`, `.ledger-success`, `.ledger-error`）と、既存の共通コンポーネント（`PcListBackLink`, `ECSLoadingState`, `LedgerFieldError`）をそのまま流用する。新規 CSS や新規 UI ライブラリは追加しない。

### Rationale

- Issue #8 で全画面のレスポンシブ設計（360/1280 CSS px での折り返し、タッチ・クリック領域 `min-height: 2.75rem`、`:focus-visible` アウトライン、色だけに依存しない状態表示）が `.ledger-*` クラスに集約されている。
- 同じ `/pcs/[pcId]/...` 配下の PC 情報編集画面（`frontend/src/app/pcs/[pcId]/edit/page.tsx`）でも、ヘッダーに `.ledger-actions` で「PC詳細に戻る」＋ `<PcListBackLink />`、フォーム下部に `.ledger-actions` でプライマリ送信ボタン＋「キャンセル」リンクを並べる構成が採用されており、操作感・見た目を完全に統一できる。
- Issue #8 の UI 契約（`specs/issue-8-improve-app-ui/contracts/ui.md`）にある「操作はリンクかボタンのどちらか一つ」「履歴に関係なく 1 操作で遷移」「Tab・Enter とフォーカス表示を維持」を自動的に満たせる。

### Alternatives considered

1. **Tailwind ユーティリティで独自スタイルを組む**: 既存の `.ledger-*` 統一デザインと乖離し、レスポンシブ折り返しやフォーカス表示の揺れを招くため却下。
2. **`router.back()` による履歴ベースの戻るボタン**: URL 直接アクセス時に戻れず、`specs/issue-8-improve-app-ui/contracts/ui.md` の「履歴に関係なく1操作で遷移する」方針に反するため却下。

## 2. 返却完了後の画面表示と自動遷移タイマー制御

### Decision

返却成功状態を表す `submitSuccess` フラグを導入し、返却成功時はフォームを非表示にして完了メッセージ（`role="status"`, `className="ledger-notice ledger-success"`：「返却処理が正常に完了しました。全PC一覧へ移動します。」）のみを表示する。`useEffect` 内で `submitSuccess === true` を検知して 2,000ms 後に `router.push('/pcs')` を実行し、クリーンアップ関数で `clearTimeout` を呼ぶ。

### Rationale

- `frontend/src/app/pcs/register/page.tsx`（L99-L103, L235-L237）で採用されている「`submitSuccess` でフォームを非表示にし、`useEffect` + `setTimeout(() => router.push('/pcs'), 2000)` + クリーンアップ `clearTimeout`」と同一パターンであり、コードの保守性とユーザー体験（2秒待機後に全PC一覧へ遷移）が揃う。
- `useEffect` のクリーンアップで `clearTimeout` を行うため、2秒以内に利用者がヘッダーの「PC詳細に戻る」や「全PC一覧へ戻る」を手動クリックして別画面へ遷移した場合、アンマウント時にタイマーが破棄され、移動先から `/pcs` へ引き戻される事故を防げる。
- フォームを非表示にし、`handleSubmit` 冒頭でも `if (isLoading || submitSuccess) return;` とガードすることで、完了直後の重複送信を完全に防げる。
- 返却失敗時は `submitSuccess` を `true` にせず、`errorMessage` のみを表示するため、入力済みの `formData` とフォームが維持される。

### Alternatives considered

1. **成功時に即時 `router.push('/pcs')` する**: 返却が完了したフィードバックを読む間もなく画面が切り替わり、利用者が処理結果を確認しづらいため却下（登録・編集画面とも 1.5〜2 秒の完了表示を採用）。
2. **`setTimeout` を `handleSubmit` 内に直接書いてクリーンアップしない**: 待機中に手動で詳細画面へ移動した際、2秒後に強制的に `/pcs` へ引き戻される不具合が生じるため却下。

## 3. `pcId` パラメータの安全な正規化と詳細画面リンクのフォールバック

### Decision

`useParams<{ pcId: string | string[] }>()` の値を `Array.isArray(rawPcId) ? rawPcId[0] : rawPcId` で文字列へ正規化し、`detailHref = pcId ? `/pcs/${encodeURIComponent(pcId)}` : '/pcs'` と定義する。ヘッダーの「PC詳細に戻る」およびフォーム下部の「キャンセル」の双方でこの `detailHref` と `prefetch={false}` を使用する。

### Rationale

- `frontend/src/app/pcs/[pcId]/edit/page.tsx`（L107-L109, L362）と同一の安全なパターンであり、管理番号に URL エンコードが必要な文字が含まれても壊れず、`pcId` が取得できない異常系でも `/pcs/undefined` にならず `/pcs` へ安全に戻れる。
- `PcListBackLink`（`prefetch={false}`）と同様に `prefetch={false}` を付けることで、一覧や詳細への不要なバックグラウンドプリフェッチを抑えられる。

### Alternatives considered

1. **`href={`/pcs/${pcId}`}` をそのまま記述する**: `pcId` が空・未定義のケースで `/pcs/undefined` へ遷移するリスクがあるため却下。

## 4. 変更スコープと既存動作への影響

### Decision

変更対象ソースファイルは `frontend/src/app/pcs/[pcId]/return/page.tsx` の 1 ファイルのみに限定する。バックエンド API、型定義、`frontend/src/services/pc-api.ts`、共通 CSS（`globals.css`）、他画面は変更しない。

### Rationale

- Constitution Layer 4（Strict Scope Boundaries）および Issue #38 の並行開発メモに合致し、他ブランチ（特に Issue #45 等）とのマージコンフリクトを最小化できる。
- 既存の `returnPC()`（冪等キー付与・ECS 起動待ち自動再送）や `ECSLoadingState` 連携は一切変更しないため、`003-optimize-ecs-costs` のランタイム契約を維持できる。

すべての技術的事項が既存の実装・規約から確定しており、`NEEDS CLARIFICATION` は残っていない。

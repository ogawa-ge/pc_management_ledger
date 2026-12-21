# Research: 未使用PC一覧画面の認証ガード・再試行・表記統一

**Feature**: `issue-40-fix-unused-pcs` | **Date**: 2026-12-18

## 1. 現状コードと Issue #40 記載内容の差分確認

### Decision
既存の `usePcList('Unused')`・`PcListState`・`PcListBackLink` は維持し、未対応として残っている以下 4 点にスコープを限定して修正する。
1. 認証ガード（`useSession` / `useRouter` による未ログイン時 `/login` リダイレクト、`status === 'loading'` 表示、`enabled` 引数による未認証時 API 呼び出し抑止）
2. エラー時の「再試行」ボタン有効化（`<PcListState allowRetry ... />`）および `pc-list-state.tsx` のエラー案内文言統一
3. PC種別・スペック項目の表記統一（`getPcTypeDisplay` / `formatSpecValue` 適用）
4. 登録日（`createdAt`）の無効値フォールバック（`Invalid Date` 回避）

### Rationale
- Issue #8（UI 改善）のマージにより、`frontend/src/app/pcs/unused/page.tsx` にはすでに `usePcList('Unused')`（内部で `getPCs('Unused', { onRetryStateChange })` と `ECSLoadingState` を連携）と `<PcListBackLink />` が導入済みである。
- 憲法（`.specify/memory/constitution.md` Layer 4）の「厳格なスコープ制限と変更の最小化」に従い、既に動作している共通部品を再実装せず残差分のみを接続するのが最も安全でコンフリクトを回避できる。

### Alternatives considered
- **未使用PC一覧を独自 fetch + `useECSLoadingState` へ書き直す案**: 既存の `usePcList` / `PcListState` と重複コードになり、Issue #8 で統一した UI 契約を壊すリスクがあるため却下。

---

## 2. 認証ガードと未認証時 API 呼び出し抑止のパターン

### Decision
`frontend/src/app/pcs/page.tsx` と同一のパターンを `frontend/src/app/pcs/unused/page.tsx` に適用する。
- `const { status } = useSession();`
- `const router = useRouter();`
- `const list = usePcList('Unused', status === 'authenticated');`
- `useEffect(() => { if (status === 'unauthenticated') router.push('/login'); }, [status, router]);`
- `if (status === 'unauthenticated') return null;`
- `status === 'loading'` の間はヘッダー（見出し・説明・`<PcListBackLink />`）を維持しつつ `<p role="status" className="ledger-notice">ログイン状態を確認しています。</p>` を表示する。

### Rationale
- `usePcList` は第2引数 `enabled`（デフォルト `true`）を既に備えており、`status === 'authenticated'` を渡すだけで認証確定前の `/api/pcs?status=Unused` 発行を確実に防げる。
- 全PC一覧画面（`/pcs`）と完全に同じ体験・DOM 構造・アクセシビリティ属性（`role="status"`）を保てる。

### Alternatives considered
- **`/pcs/[pcId]` のようにローディング時にヘッダーごと全画面置換する案**: Issue #8 の UI 契約（「全状態で見出し・戻る導線を残す」）に反するため却下。

---

## 3. エラー時の再試行ボタンとエラーメッセージ文言の整合

### Decision
1. `frontend/src/app/pcs/unused/page.tsx` の `<PcListState ... />` に `allowRetry` を渡す。
2. `frontend/src/components/pc-list-state.tsx`（L22）の `retryHint` 分岐を廃止し、全PC一覧・未使用PC一覧の両方で `'時間をおいて再試行してください。'` に統一する。

### Rationale
- 現状の `pc-list-state.tsx` では `filter ? '時間をおいてページを再読み込みしてください。' : '時間をおいて再試行してください。'` となっており、`allowRetry` を有効化すると「再試行」ボタンがあるにもかかわらず「ページを再読み込みしてください」と矛盾した案内が出る。
- 1行の統一で文言の矛盾を解消でき、全PC一覧（`filter === undefined`）の挙動には一切影響しない。

### Alternatives considered
- **`pc-list-state.tsx` を変更せず `unused/page.tsx` のみ変更する案**: 他ファイル変更ゼロになるが、画面上のボタンとメッセージの矛盾が残るため不採用（ユーザー合意済み・案A）。

---

## 4. PC種別・スペック項目・登録日の表示変換

### Decision
- `frontend/src/lib/utils.ts` の既存ユーティリティを再利用する。
  - `タイプ`: `getPcTypeDisplay(pc.type)`
  - `メーカー` / `モデル` / `CPU` / `メモリ` / `ストレージ` / `OS`: `formatSpecValue(...)`
- `登録日`: `unused/page.tsx` 内に小さな日付整形ヘルパー（例: `formatDate(value?: string | null): string`）を定義し、`!value` または `Number.isNaN(parsed.getTime())` の場合は `'-'` を返し、有効な日付の場合は `parsed.toLocaleDateString('ja-JP')` を返す。

### Rationale
- `getPcTypeDisplay` と `formatSpecValue` は `/pcs` および `/pcs/[pcId]` で既に利用されており、表記ルール（`Notebook`/`N` → `ノートパソコン`、`Desktop`/`D` → `デスクトップパソコン`、未設定/空文字/`Unknown` → `-`）が完全に一致する。
- 日付フォールバックは `/pcs/[pcId]/page.tsx` の `formatDateTime` と同じ安全性方針（`Invalid Date` を出さない）に沿っている。

### Alternatives considered
- **`utils.ts` に共通の日付整形関数を追加する案**: `/pcs/[pcId]` は日時（`toLocaleString`）、`/pcs/unused` は日付（`toLocaleDateString`）と粒度が異なり、他画面への波及を避けるため `unused/page.tsx` 内で完結させる方が変更範囲を最小化できる。

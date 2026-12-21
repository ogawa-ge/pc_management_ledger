---
description: "Task list for Issue #40: 未使用PC一覧画面の認証ガード・再試行・表記統一"
---

# Tasks: 未使用PC一覧画面の認証ガード・再試行・表記統一

**Input**: Design documents from `/specs/issue-40-fix-unused-pcs/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/ui-unused-pcs.md`, `quickstart.md`

**Tests**: 本機能はフロントエンド単体テスト基盤が未導入のため、自動テスト追加タスクは設けず、型チェック（`npx tsc --noEmit`）・プロダクションビルド（`npm run build`）および `quickstart.md` のブラウザ手動検証で品質を担保する。

**Organization**: ユーザーストーリー（P1 → P2 → P3）単位でフェーズを分割し、各ストーリーを独立して検証できる構成とする。

## Format: `[ID] [P?] [Story] Description`

- **[P]**: 異なるファイル対象かつ未完了タスクへの依存がなく並列実行可能
- **[Story]**: 対応するユーザーストーリー（`[US1]`, `[US2]`, `[US3]`）
- 各タスクに正確なファイルパスを明記する

## Path Conventions

- Web app フロントエンド: `frontend/src/`
- 仕様・設計ドキュメント: `specs/issue-40-fix-unused-pcs/`

---

## Phase 1: Setup（事前確認）

**Purpose**: 変更対象ファイルと再利用ユーティリティの前提を確認し、スコープ逸脱を防ぐ

- [X] T001 変更対象 `frontend/src/app/pcs/unused/page.tsx`、`frontend/src/components/pc-list-state.tsx`、および再利用先 `frontend/src/lib/utils.ts` の現状実装を確認し、`contracts/ui-unused-pcs.md` との差分を把握する

---

## Phase 2: Foundational（共通基盤）

**Purpose**: 全ユーザーストーリーの前提となる基盤整備

本機能では既存の `usePcList`・`PcListState`・`PcListBackLink`・`ECSLoadingState`・`next-auth/react` をそのまま再利用するため、新規のブロッキング基盤構築タスクは不要。Phase 1 完了後、直ちに Phase 3 以降へ着手可能。

**Checkpoint**: 基盤準備完了 — 各ユーザーストーリーの実装を開始可能

---

## Phase 3: User Story 1 - 未ログインユーザーのアクセス制御と認証確認 (Priority: P1) 🎯 MVP

**Goal**: 未ログインアクセス時に API を呼ばず `/login` へリダイレクトし、セッション確認中は見出し・戻る導線を維持したまま確認中メッセージを表示する。

**Independent Test**: 未ログイン状態およびログイン確認中の状態で `/pcs/unused` へ直接アクセスし、`/api/pcs?status=Unused` が発行されないこと、`/login` へ遷移すること、および確認中表示と戻る導線維持を単独で確認できる（`quickstart.md` シナリオ A・B）。

### Implementation for User Story 1

- [X] T002 [US1] `frontend/src/app/pcs/unused/page.tsx` に `useSession`（`next-auth/react`）と `useRouter`（`next/navigation`）を導入し、`data-model.md` §2 の状態遷移および `contracts/ui-unused-pcs.md` §1 に従い、`status === 'unauthenticated'` 時の `/login` リダイレクト・`return null`、`usePcList('Unused', status === 'authenticated')` による認証前 API 抑止、`status === 'loading'` 時の確認中メッセージ表示（ヘッダー・`<PcListBackLink />` 維持）を実装する。なお `status === 'loading'` の間は `<PcListState />` を描画せず確認中メッセージのみを表示し（`frontend/src/app/pcs/page.tsx` と同じ三項演算パターン）、「未使用PC一覧を読み込んでいます。」との二重表示を防ぐ

**Checkpoint**: User Story 1 単独で認証ガードと既存一覧表示が動作する MVP 状態

---

## Phase 4: User Story 2 - 一覧取得失敗時の再試行操作 (Priority: P2)

**Goal**: 取得エラー・ECS 起動タイムアウト時に「再試行」ボタンと矛盾のない案内文言を表示し、ページリロードなしで再取得できるようにする。

**Independent Test**: `/api/pcs?status=Unused` の通信を遮断した状態で `/pcs/unused` を開き、「時間をおいて再試行してください。」および「再試行」ボタンが表示され、遮断解除後のボタン押下で一覧が再取得されることを単独で確認できる（`quickstart.md` シナリオ C）。

### Implementation for User Story 2

- [X] T003 [P] [US2] `frontend/src/components/pc-list-state.tsx` の `usePcList` 内 `retryHint` を `contracts/ui-unused-pcs.md` §2 に従い「時間をおいて再試行してください。」へ統一する
- [X] T004 [US2] `frontend/src/app/pcs/unused/page.tsx` の `<PcListState ... />` に `allowRetry` を付与し、`contracts/ui-unused-pcs.md` §2 のエラー時再試行操作を有効化する

**Checkpoint**: User Story 1・2 ともに独立して動作・検証可能

---

## Phase 5: User Story 3 - PC種別・スペック項目・登録日の表記統一 (Priority: P3)

**Goal**: PC種別の日本語表記、スペック項目の `-` 正規化、および登録日の不正日付フォールバックを適用し、`/pcs`・`/pcs/[pcId]` と表記を統一する。

**Independent Test**: `Notebook`/`Desktop` や未設定・空文字・`Unknown`、および有効・無効な登録日を含む未使用PCデータを表示し、各列の表記が他画面と統一され `Unknown` や `Invalid Date` が出ないことを単独で確認できる（`quickstart.md` シナリオ D）。

### Implementation for User Story 3

- [X] T005 [US3] `frontend/src/app/pcs/unused/page.tsx` に `getPcTypeDisplay`・`formatSpecValue`（`frontend/src/lib/utils.ts`）および登録日フォールバック関数を適用し、`data-model.md` §1 の表示変換ルールに従って `PC.pcId`、`PC.type`、`PC.manufacturer`、`PC.model`、`PC.cpu`、`PC.memory`、`PC.storage`、`PC.os`、`PC.createdAt` の各列を整形する（`contracts/ui-unused-pcs.md` §3 の 10 列構成・詳細リンクを維持）

**Checkpoint**: 全ユーザーストーリー（US1〜US3）の実装完了

---

## Phase 6: Polish & Cross-Cutting Concerns（検証・仕上げ）

**Purpose**: 型安全性・ビルド正常性・スコープ厳守・画面動作の最終検証

- [X] T006 `frontend/` ディレクトリで `npx tsc --noEmit` および `npm run build` を実行し、型エラー・ビルドエラーが 0 件であることを確認する（`quickstart.md` §1）
- [X] T007 変更ファイルが `frontend/src/app/pcs/unused/page.tsx` と `frontend/src/components/pc-list-state.tsx` に限定されていることを `git diff --stat` で確認し、`quickstart.md` §2 のシナリオ A〜D の検証手順を照合する

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: 依存なし — 即時開始可能
- **Phase 2 (Foundational)**: タスクなし（既存基盤を再利用）
- **Phase 3 (US1)** → **Phase 4 (US2)** → **Phase 5 (US3)**: `T002`・`T004`・`T005` はいずれも `frontend/src/app/pcs/unused/page.tsx` を編集するため順次実行が安全。ただし `T003`（`frontend/src/components/pc-list-state.tsx`）は別ファイルのため `T002` と並列実行可能
- **Phase 6 (Polish)**: `T002`〜`T005` の完了後に実行

### Parallel Opportunities

- `T002`（`frontend/src/app/pcs/unused/page.tsx`）と `T003`（`frontend/src/components/pc-list-state.tsx`）は異なるファイルのため並列実行可能。

```text
# 並列実行例（US1 と US2 の別ファイル変更を同時実施）
Task: "T002 [US1] frontend/src/app/pcs/unused/page.tsx に認証ガードを実装"
Task: "T003 [P] [US2] frontend/src/components/pc-list-state.tsx の retryHint 文言を統一"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1 (`T001`) で現状を確認
2. Phase 3 (`T002`) で認証ガードを実装し、`npx tsc --noEmit` とシナリオ A・B で検証（MVP）

### Incremental Delivery

1. US1 (`T002`) 完了 → 未ログイン制御の不具合解消
2. US2 (`T003`, `T004`) 完了 → エラー時再試行の復旧性向上
3. US3 (`T005`) 完了 → 他画面との表記統一・`Invalid Date` 回避
4. Phase 6 (`T006`, `T007`) 完了 → ビルド・差分・動作検証完了

---

## Notes

- 変更対象は `frontend/src/app/pcs/unused/page.tsx` と `frontend/src/components/pc-list-state.tsx` の 2 ファイルのみとし、他画面やバックエンドには一切触れない。
- 各チェックポイントまたはストーリー完了単位で進捗を確認し、完了したタスクは `- [x]` に更新する。

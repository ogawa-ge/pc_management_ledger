---

description: "Issue #38（PC返却手続き完了後の自動画面遷移および戻る導線の追加）の実装タスクリスト"
---

# Tasks: PC返却手続き完了後の自動画面遷移および戻る導線の追加

**Input**: Design documents from `/specs/issue-38-return-navigation/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/ui-navigation.md`, `quickstart.md`

**Tests**: フロントエンドにテストランナーは未導入のため、新規テストライブラリは追加せず、`npx tsc --noEmit`、`npm run build`、および `quickstart.md` に基づく手動検証で品質を確認する。

**Organization**: ユーザーストーリー単位（US1 → US2 → US3）に構成し、変更対象ソースファイルは `frontend/src/app/pcs/[pcId]/return/page.tsx` の 1 ファイルに限定する。

## Format: `[ID] [P?] [Story] Description`

- **[P]**: 異なるファイル対象かつ未完了タスクへの依存がなく並列実行可能（本機能は単一ファイル改修のため順次実行）
- **[Story]**: 対応するユーザーストーリー（`[US1]`, `[US2]`, `[US3]`）
- すべてのタスクに具体的なファイルパスを含める

---

## Phase 1: Setup（事前確認）

**Purpose**: 既存実装と Issue #8 統一 UI の参照実装を確認し、変更境界を固定する。

- [X] T001 変更対象の現行実装と参考画面・共通スタイルを確認し、変更範囲を 1 ファイルに固定する（`frontend/src/app/pcs/[pcId]/return/page.tsx`, `frontend/src/app/pcs/[pcId]/edit/page.tsx`, `frontend/src/app/pcs/register/page.tsx`, `frontend/src/app/globals.css`）

---

## Phase 2: Foundational（ルートパラメータ正規化・遷移先基盤）

**Purpose**: 全ユーザーストーリーで共有する `router`・`Link`・`pcId` 正規化および詳細画面フォールバック URL を整備する。

**⚠️ CRITICAL**: Phase 3 以降のユーザーストーリー実装は本フェーズの完了後に着手する。

- [X] T002 `useEffect`・`Link`・`useRouter` をインポートし、`specs/issue-38-return-navigation/data-model.md` の `ReturnPage.pcId` および `ReturnPage.detailHref` の定義に従って `pcId` 正規化と詳細画面フォールバック URL（`pcId` 欠落時は `/pcs`）を定義する（`frontend/src/app/pcs/[pcId]/return/page.tsx`）

**Checkpoint**: 遷移基盤（`router`, `detailHref`）が整い、US1〜US3 の実装に進める状態となる。

---

## Phase 3: User Story 1 - 返却完了後に自動で全PC一覧画面へ戻る（Priority: P1）🎯 MVP

**Goal**: 返却成功時にフォームを非表示にして完了メッセージを表示し、約 2 秒後に全 PC 一覧画面（`/pcs`）へ自動遷移する。

**Independent Test**: 利用中の PC の返却画面で返却を確定し、フォーム非表示・完了メッセージ表示の約 2 秒後に `/pcs` へ自動遷移すること、および待機中に再送信できないことを確認する。

### Implementation for User Story 1

- [X] T003 [US1] `specs/issue-38-return-navigation/data-model.md`（§2 `ReturnPage.submitSuccess`・`ReturnPage.isLoading`・`ReturnPage.errorMessage`）および `specs/issue-38-return-navigation/contracts/ui-navigation.md` に従い、既存の `message` state を廃止して `submitSuccess` と `errorMessage` に置き換え、返却成功時は既存の `setMessage(success)` と `setFormData` リセットを削除して `fields.resetErrors()` のうえ `try` ブロック内（`finally` の `setIsLoading(false)` より前）で `setSubmitSuccess(true)` を設定し、フォームを非表示にして完了メッセージ（`role="status"`, `ledger-notice ledger-success`：「返却処理が正常に完了しました。全PC一覧へ移動します。」）のみを表示、かつ `handleSubmit` 冒頭で `isLoading || submitSuccess` ガードを行うよう実装する（`frontend/src/app/pcs/[pcId]/return/page.tsx`）
- [X] T004 [US1] `submitSuccess` が `true` になった際に 2,000ms 後に `router.push('/pcs')` を実行する `useEffect` タイマーと、アンマウント時に `clearTimeout` を呼ぶクリーンアップ処理を実装する（`frontend/src/app/pcs/[pcId]/return/page.tsx`）

**Checkpoint**: User Story 1（MVP）が単独で動作し、返却完了から `/pcs` への自動遷移が完結する。

---

## Phase 4: User Story 2 - 返却画面からいつでもPC詳細画面または全PC一覧画面へ戻れる（Priority: P1）

**Goal**: ブラウザ履歴に依存せず 1 操作で PC 詳細画面または全 PC 一覧画面へ戻れる導線を、Issue #8 / Issue #41 の統一 UI に揃えて配置する。

**Independent Test**: 返却画面を直接 URL で開いた状態から、ヘッダーの「PC詳細に戻る」「全PC一覧へ戻る」およびフォーム下部の「キャンセル」をクリック・キーボード操作し、返却 API を呼ばずに正しい画面へ遷移することを確認する。

### Implementation for User Story 2

- [X] T005 [US2] `specs/issue-38-return-navigation/contracts/ui-navigation.md` に従い、ヘッダー内に `<div className="ledger-actions">` を配置し、「PC詳細に戻る」（`<Link href={detailHref} prefetch={false} className="ledger-action">`）と既存の `<PcListBackLink />` を並列配置する（`frontend/src/app/pcs/[pcId]/return/page.tsx`）
- [X] T006 [US2] `specs/issue-38-return-navigation/contracts/ui-navigation.md` に従い、フォーム下部に `<div className="ledger-actions">` を配置し、「返却を確定する」ボタン（`className="ledger-action ledger-primary"`）と「キャンセル」リンク（`<Link href={detailHref} prefetch={false} className="ledger-action">`）を並列配置する（`frontend/src/app/pcs/[pcId]/return/page.tsx`）

**Checkpoint**: User Story 1・2 が揃い、返却画面のすべてのナビゲーション導線が他画面と統一される。

---

## Phase 5: User Story 3 - 返却失敗や自動遷移前の手動移動でも安全に操作できる（Priority: P2）

**Goal**: 返却エラー時の入力保持・非遷移および自動遷移待機中の手動移動キャンセルを確実に保証する。

**Independent Test**: 返却エラー時に自動遷移せず入力値が残ること、また返却成功後 2 秒以内に「PC詳細に戻る」を押した際に 2 秒経過後も `/pcs` へ引き戻されないことを確認する。

### Implementation for User Story 3

- [X] T007 [US3] `specs/issue-38-return-navigation/data-model.md`（§2 `ReturnPage.errorMessage`・`ReturnPage.formData`）に従い、送信開始時に `setErrorMessage(null)` でクリアし、返却失敗時（`401`/`403`、`start_timeout`、通信エラー、`pcId` 欠落）は `submitSuccess` を `false` のまま維持し、`formData` をリセットせず `setErrorMessage` によるエラーメッセージ（`role="alert"`, `ledger-notice ledger-error`）のみ表示するよう整理する（`frontend/src/app/pcs/[pcId]/return/page.tsx`）
- [X] T008 [US3] 既存の `ECSLoadingState` 連携（サーバー起動待ち中のインライン表示・自動再送）と送信中・完了後の重複送信防止・タイマークリーンアップが競合しないことをコードレビューで確認する（`frontend/src/app/pcs/[pcId]/return/page.tsx`）

**Checkpoint**: すべてのユーザーストーリー（US1〜US3）とエッジケースが実装完了する。

---

## Phase 6: Polish & Cross-Cutting Concerns（検証・最終確認）

**Purpose**: 型検査・ビルド・手動確認シナリオおよび変更スコープの厳格な検証を行う。

- [X] T009 `frontend/` で `npx tsc --noEmit` および `npm run build` を実行し、型エラー・ビルドエラーが 0 件であることを確認する（`frontend/src/app/pcs/[pcId]/return/page.tsx`）
- [X] T010 `specs/issue-38-return-navigation/quickstart.md` の検証シナリオ A〜D（戻る導線・自動遷移・手動移動キャンセル・失敗時保持・360px/1280px レスポンシブ・キーボード操作）を確認し、`git diff --stat` で変更対象が `frontend/src/app/pcs/[pcId]/return/page.tsx` および `specs/issue-38-return-navigation/` のみに限定されていることを確認する（`specs/issue-38-return-navigation/quickstart.md`）

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: 依存なし
- **Phase 2 (Foundational)**: Phase 1 完了後 — US1〜US3 の前提
- **Phase 3 (US1)** → **Phase 4 (US2)** → **Phase 5 (US3)**: 単一ファイル（`frontend/src/app/pcs/[pcId]/return/page.tsx`）の改修のため、競合を避けて優先度順に順次実装する
- **Phase 6 (Polish)**: 全ユーザーストーリー完了後に実施

### User Story Dependencies

- **US1 (P1)**: Phase 2 完了後に単独で実装・検証可能（MVP）
- **US2 (P1)**: Phase 2 の `detailHref` に依存。US1 とは独立して検証可能
- **US3 (P2)**: US1 の自動遷移タイマーと US2 の手動リンクの組み合わせを含むため、US1・US2 完了後に最終確認する

### Parallel Opportunities

- 本機能のソース変更は `frontend/src/app/pcs/[pcId]/return/page.tsx` の 1 ファイルのみであるため、コード編集タスクは順次実行が最適。
- Phase 6 の `T009`（型検査・ビルド）確認後、`T010` の手動シナリオ確認をまとめて実施できる。

---

## Implementation Strategy

### MVP First（User Story 1 のみ）

1. Phase 1（T001）→ Phase 2（T002）→ Phase 3（T003〜T004）を完了
2. 返却完了後にフォームが非表示になり、2 秒後に `/pcs` へ自動遷移することを単独検証

### Incremental Delivery

1. Phase 4（T005〜T006）でヘッダー 2 リンクとフォーム下部「キャンセル」を追加し、Issue #8 / Issue #41 と UI を統一
2. Phase 5（T007〜T008）で失敗時保持と手動遷移時のタイマーキャンセルを確認
3. Phase 6（T009〜T010）で `npx tsc --noEmit`・`npm run build`・`quickstart.md` シナリオ検証を完了

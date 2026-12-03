---
description: "Task list for Issue #41: PC詳細画面からのPC基本情報・スペック情報編集機能の実装"
---

# Tasks: PC詳細画面からのPC基本情報・スペック情報編集機能

**Input**: Design documents from `/specs/issue-41-edit-pc-info/`

**Prerequisites**: [plan.md](plan.md) (required), [spec.md](spec.md) (required for user stories), [research.md](research.md), [data-model.md](data-model.md), [contracts/pc-update-api.md](contracts/pc-update-api.md), [quickstart.md](quickstart.md)

**Tests**: Issue #41 の対応方針および `test_state_changing_route_inventory.py` の制約に従い、バックエンド単体テスト（pytest）タスクを含む。

**Organization**: タスクはユーザーストーリー単位（優先度順: US1 [P1] → US3 [P1] → US2 [P2]）でグループ化し、独立した実装・検証が可能な構成としている。

## Format: `[ID] [P?] [Story] Description`

- **[P]**: 並列実行可能（異なるファイル・未完了タスクへの依存なし）
- **[Story]**: 対応するユーザーストーリー（`US1`, `US2`, `US3`）
- 各タスクに具体的な対象ファイルパスを記載

## Path Conventions

- **Backend (ECS FastAPI)**: `backend/ecs/src/`, `backend/ecs/tests/`
- **Frontend (Next.js App Router)**: `frontend/src/`

---

## Phase 1: Setup (前提確認)

**Purpose**: 既存テストおよびフロントエンドビルドのベースラインを確認し、着手前の健全性を担保する

- [X] T001 `docs/ubiquitous-language.md` に「PC情報更新ログ（`PC Info Update Log` / `reason = "info_updated"`）」が定義されていることを確認し、`backend/ecs` の既存 pytest および `frontend` のビルド前提・作業対象ファイル（`backend/ecs/src/main.py`, `frontend/src/app/pcs/[pcId]/page.tsx`）の現状を把握する

---

## Phase 2: Foundational (全ストーリー共通の基盤)

**Purpose**: すべてのユーザーストーリーが依存するリクエストモデル、DynamoDB トランザクション、およびフロントエンド API クライアントを整備する

**⚠️ CRITICAL**: このフェーズが完了するまでユーザーストーリーの実装へ進めない

- [X] T002 [P] `PcUpdateRequest` モデルを追加する（`backend/ecs/src/models/pc.py`）。[data-model.md](data-model.md) の `PcUpdateRequest.pc_name`, `PcUpdateRequest.os`, `PcUpdateRequest.cpu`, `PcUpdateRequest.memory`, `PcUpdateRequest.storage`, `PcUpdateRequest.model`, `PcUpdateRequest.serial_number`, `PcUpdateRequest.manufacturer`, `PcUpdateRequest.gpu` 定義に準拠し、変更不可フィールドを含めない
- [X] T003 [P] `PcUpdatePayload` 型および `updatePC` 関数（`requestWithRetry<PC>` 経由の `PATCH /api/pcs/{pc_id}`、`Idempotency-Key` 付与・コールドスタート待機対応）を追加する（`frontend/src/services/pc-api.ts`）。[contracts/pc-update-api.md](contracts/pc-update-api.md) に準拠
- [X] T004 `update_pc_info_transaction` 関数を実装する（`backend/ecs/src/services/pc_service.py`、T002 依存）。[data-model.md](data-model.md) の `PC.pcId`, `PC.pcName`, `PC.os`, `PC.cpu`, `PC.memory`, `PC.storage`, `PC.model`, `PC.serialNumber`, `PC.manufacturer`, `PC.gpu`, `PC.updatedAt`（任意項目空欄時の `REMOVE` 句、一般ユーザー更新時の `PC.ownerId`・`PC.status` 条件付き `ConditionExpression`）、および `PCUsageHistories.historyId`, `PCUsageHistories.pcId`, `PCUsageHistories.userId`, `PCUsageHistories.status`, `PCUsageHistories.reason`（固定値 `"info_updated"`）, `PCUsageHistories.date` の操作ログ `Put`、ならびに `IdempotencyService.success_update` との `transact_write_items` アトミック更新に準拠する。`TransactionCanceledException` 発生時は `CancellationReasons` を検査し、`TransactItems[0]`（`PCs` 更新）が `ConditionalCheckFailed` の場合のみ非管理者は `403`・管理者は `404` へ変換し、他インデックス（冪等オーナーフェンス失敗等）は `500` 系として伝播する

**Checkpoint**: 基盤（モデル・トランザクション・フロントエンド API クライアント）が準備完了し、各ユーザーストーリーの実装を開始可能

---

## Phase 3: User Story 1 - 権限に応じたPC基本情報・スペック情報の手動編集 (Priority: P1) 🎯 MVP

**Goal**: 編集権限を持つユーザーが PC 詳細画面から編集画面へ遷移し、9項目（必須7項目＋任意2項目）を手動で修正・保存でき、最新値と更新日時が即座に反映される状態を実現する

**Independent Test**: 編集権限を持つユーザーで `/pcs/[pcId]` から編集画面を開き、必須7項目バリデーション・任意項目クリア・保存・キャンセルおよびリロード後の永続化が正しく動作することを確認する

### Implementation for User Story 1

- [X] T005 [US1] `PATCH /api/pcs/{pc_id}` エンドポイントを実装する（`backend/ecs/src/main.py`）。[contracts/pc-update-api.md](contracts/pc-update-api.md) および [data-model.md](data-model.md) に準拠し、`PcUpdateRequest.pc_name`, `PcUpdateRequest.os`, `PcUpdateRequest.cpu`, `PcUpdateRequest.memory`, `PcUpdateRequest.storage`, `PcUpdateRequest.model`, `PcUpdateRequest.serial_number` の必須・空白トリム検証（不備時 `400`）、`PcUpdateRequest.manufacturer`, `PcUpdateRequest.gpu` の任意トリム処理、存在確認（`404`）、`claim_idempotent_request`、`update_pc_info_transaction` 呼び出し、および `_resolve_owner_name` 解決済み `Pc` レスポンス返却を実装
- [X] T006 [P] [US1] 状態変更ルートインベントリに `("PATCH", "/api/pcs/{pc_id}")` を追加する（`backend/ecs/tests/test_state_changing_route_inventory.py`）
- [X] T007 [P] [US1] PC基本情報・スペック情報編集ページを新規作成する（`frontend/src/app/pcs/[pcId]/edit/page.tsx`）。初期取得・9項目プリセット・必須7項目（[data-model.md](data-model.md) の `PC.pcName`, `PC.os`, `PC.cpu`, `PC.memory`, `PC.storage`, `PC.model`, `PC.serialNumber`）および任意2項目（`PC.manufacturer`, `PC.gpu`）のフォーム・送信前バリデーション・保存成功時の完了メッセージと詳細画面遷移・キャンセル導線・`ECSLoadingState` 起動待機表示・`404` エラー表示を実装
- [X] T008 [US1] PC詳細画面のヘッダー操作エリアに `/pcs/[pcId]/edit` への「編集」ボタン導線を追加する（`frontend/src/app/pcs/[pcId]/page.tsx`）
- [X] T009 [US1] US1 向けの単体テスト（正常更新・変更なし保存時の正常終了・[data-model.md](data-model.md) の `PC.updatedAt` 更新および `PCUsageHistories.historyId`, `PCUsageHistories.pcId`, `PCUsageHistories.userId`, `PCUsageHistories.status`, `PCUsageHistories.reason`（`"info_updated"`）, `PCUsageHistories.date` 操作ログ記録・必須7項目未入力/空白のみ `400`・任意2項目クリア `REMOVE`・存在しない `pcId` で `404`・同一 `Idempotency-Key` リプレイおよび競合 `409`）を作成する（`backend/ecs/tests/test_pc_update_api.py`）

**Checkpoint**: User Story 1（MVP）が単体で完全に動作・テスト可能な状態

---

## Phase 4: User Story 3 - 編集権限の厳格な制御と変更不可項目の保護 (Priority: P1)

**Goal**: 編集権限のないユーザーによる編集導線表示・画面アクセス・API 更新を完全に拒否し、管理番号・PC種別・オーナー・ステータス・登録日時が一切変更されないことを保証する

**Independent Test**: 一般ユーザーで他者PC・`InUse` 以外のPCを開いた際に編集ボタンが表示されず、直接アクセスおよび直接 API 呼び出しが `403` で拒否されデータが変更されないことを確認する

### Implementation for User Story 3

- [X] T010 [US3] `PATCH /api/pcs/{pc_id}` および `update_pc_info_transaction` の認可ロジック（Admin は全ステータス・全オーナー許可、一般ユーザーは [data-model.md](data-model.md) の `PC.ownerId` 一致かつ `PC.status` が `"InUse"` のみ許可、事前検証不一致および `TransactItems[0]` の非管理者 `ConditionalCheckFailed` のみ `403 Forbidden`、管理者の `TransactItems[0]` `ConditionalCheckFailed` は `404 Not Found`、それ以外のトランザクションキャンセルは `500` 系）と変更不可項目（`PC.pcId`, `PC.ownerId`, `PC.type`, `PC.status`, `PC.createdAt`）が `UpdateExpression` に含まれないことを検証・確実化する（`backend/ecs/src/main.py`, `backend/ecs/src/services/pc_service.py`）
- [X] T011 [P] [US3] PC詳細画面の `canEdit` 判定による「編集」ボタン表示制御と、編集ページの権限ガード（未認証時 `/login` リダイレクト、権限なし時のエラー表示＋詳細画面への戻り導線、および `PC.pcId`, `PC.type`, `PC.ownerId`/`ownerName`, `PC.status`, `PC.createdAt` の読み取り専用表示）を検証・実装する（`frontend/src/app/pcs/[pcId]/page.tsx`, `frontend/src/app/pcs/[pcId]/edit/page.tsx`）
- [X] T012 [US3] 認可・保護項目の単体テスト（Admin による `InUse`/`Unused`/`PendingDisposal`/`Disposed` および他者PCの更新成功、一般ユーザーによる他者PC・`Unused`・`PendingDisposal`・`Disposed` の更新拒否 `403`、`TransactItems[0]` 条件失敗時の非管理者 `403`／管理者 `404` と `SystemActivity` 冪等フェンス失敗時の `500` 区別、リクエストに `ownerId`/`status`/`type`/`pcId`/`createdAt` を混入しても変更されないことの検証）を追加する（`backend/ecs/tests/test_pc_update_api.py`）

**Checkpoint**: User Story 1 + User Story 3（P1 必須セキュリティ・権限制御含む）がすべて完了・検証済み

---

## Phase 5: User Story 2 - ターミナル出力の貼り付けによるAIスペック再抽出・上書き (Priority: P2)

**Goal**: 編集画面上で PowerShell コマンド出力を貼り付けてスペックを再抽出し、シリアル番号は外部 AI を経由せず画面側で直接反映したうえで、確認・微調整後に保存できるようにする

**Independent Test**: 編集画面で `BiosSerialNumber` を含むターミナル出力 JSON を貼り付けて抽出し、取得できた項目のみがフォームへ反映され未抽出項目の既存値が維持されること、および不正 JSON・抽出エラー時に既存フォーム値が壊れないことを確認する

### Implementation for User Story 2

- [X] T013 [US2] 編集ページに PowerShell スペック取得コマンド表示（既存 `TerminalCommand` コンポーネント利用）、貼り付け入力欄、`JSON.parse` 事前検証、および「スペックを抽出」ボタン UI を追加する（`frontend/src/app/pcs/[pcId]/edit/page.tsx`）
- [X] T014 [US2] 編集ページにスペック抽出反映ロジックを実装する（`frontend/src/app/pcs/[pcId]/edit/page.tsx`）。パース済み JSON から `BiosSerialNumber` を外部 AI へ送信せず画面側で直接読み取って [data-model.md](data-model.md) の `PC.serialNumber` 欄へ反映し、`parseSpecs` の返却値のうち非空項目のみ既存フォームへ上書き（未抽出項目は既存値を保持、メモリ・ストレージは小数点第1位へ整形）、抽出失敗・3回リトライ上限時は既存フォーム値を保持したまま手動入力を促すエラーを表示する

**Checkpoint**: 全ユーザーストーリー（US1, US3, US2）が独立して動作・検証可能な状態

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: 全体テスト・ビルド確認・スコープ逸脱チェックを実施し、マージ準備を完了する

- [X] T015 `backend/ecs` で `pytest` 全テストスイートを実行し、新規テストおよび既存テストが全件パスすることを確認する（`backend/ecs/tests/`）
- [X] T016 `frontend` で `npm run build` を実行し、TypeScript 型エラーおよび Next.js ビルドエラーがないことを確認する（`frontend/`）
- [ ] T017 [quickstart.md](quickstart.md) の検証手順に沿って動作確認を行い、`git status` / `git diff --stat` で `plan.md` 記載のスコープ外ファイル（`frontend/src/app/pcs/register/page.tsx` 等）に変更がないことを確認する（スコープ確認済み・ブラウザ実機確認はユーザー実施待ち）

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: 依存なし — 即時開始可能
- **Phase 2 (Foundational)**: Phase 1 完了後に開始 — すべてのユーザーストーリーをブロック
- **Phase 3 (US1 - P1 MVP)** & **Phase 4 (US3 - P1)**: Phase 2 完了後に開始。US3 は US1 で構築するエンドポイント・画面に対する認可・保護の検証およびテスト拡張のため、US1 の直後に実施するのが最も効率的
- **Phase 5 (US2 - P2)**: Phase 3（T007 の編集ページ作成）完了後に開始可能
- **Phase 6 (Polish)**: 全ユーザーストーリー完了後に実施

### Parallel Opportunities

- **Phase 2**: `T002`（バックエンドモデル）と `T003`（フロントエンド API クライアント）は異なるファイルのため並列実行可能
- **Phase 3 (US1)**: `T005`（バックエンド API）、`T006`（ルートインベントリテスト）、`T007`（フロントエンド編集ページ）は別ファイルのため並列実行可能
- **Phase 4 (US3)**: `T010`（バックエンド認可検証）と `T011`（フロントエンド権限ガード）は異なるファイルのため並列実行可能

### Parallel Example: User Story 1

```text
# Phase 2 完了後、バックエンド・テスト・フロントエンドを並列着手可能:
Task T005: PATCH /api/pcs/{pc_id} 実装 (backend/ecs/src/main.py)
Task T006: ルートインベントリ更新 (backend/ecs/tests/test_state_changing_route_inventory.py)
Task T007: 編集ページ新規作成 (frontend/src/app/pcs/[pcId]/edit/page.tsx)
```

---

## Implementation Strategy

### MVP First (Phase 1 → Phase 2 → Phase 3 + Phase 4)

1. Phase 1〜2 でモデル・DynamoDB トランザクション・API クライアントを整備
2. Phase 3（US1）＋ Phase 4（US3）で「権限チェック付きの安全な手動編集」を完成させ、`pytest` で検証（セキュリティ要件上、US1 と US3 をセットで P1 MVP とする）
3. Phase 5（US2）で「ターミナル出力からの AI スペック再抽出・シリアル番号直接反映」をインクリメンタルに追加
4. Phase 6 で全体テスト・ビルド・スコープ確認を実施

## Notes

- `[P]` マークのタスクは異なるファイルに対する独立作業のため並列実行可能
- Constitution Layer 4（Strict Scope Boundaries）に従い、`frontend/src/app/pcs/register/page.tsx` や他画面への変更・リファクタリングは行わない
- コミットは論理的な単位（バックエンド実装＋テスト、フロントエンド実装など）で行う

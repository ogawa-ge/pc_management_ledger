---

description: "Issue #36 シリアル番号によるPC個体識別と返却・保管PCの突合 — タスク一覧"
---

# Tasks: シリアル番号によるPC個体識別と返却・保管PCの突合

**Input**: Design documents from `specs/issue-36-serial-number-identification/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md)

**Tests**: バックエンドは plan.md / quickstart.md で定義した pytest（`backend/ecs/tests/test_pc_serial_number_api.py`）を作成する。フロントエンドはテストランナー未導入のため `npm run build` と quickstart.md の手動 E2E で検証する。

**Organization**: ユーザーストーリー単位にフェーズを分け、各ストーリーを独立して実装・検証できるようにする。

## Format: `[ID] [P?] [Story] Description`

- **[P]**: 並行実行可能（別ファイル、未完了タスクへの依存なし）
- **[Story]**: 対応するユーザーストーリー（US1 / US2 / US3）

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: 実装前に必須の用語定義（憲章: Ubiquitous Language / FR-013）

- [X] T001 `docs/ubiquitous-language.md` の「2. PC・デバイス関連」表に **Serial Number（シリアル番号）** を追加する（定義: メーカーが付与する製造番号／Service Tag、PC 個体識別キー。備考: `serialNumber` カラム、比較時は前後空白除去 + 大文字化、登録時に重複不可。根拠は [research.md R-003/R-004/R-007](./research.md)）

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: US1〜US3 が共通で使う正規化ロジック

**⚠️ CRITICAL**: このフェーズ完了までユーザーストーリーの実装に着手しない

- [X] T002 [P] `backend/ecs/src/services/pc_service.py` に `normalize_serial_number(value: Optional[str]) -> Optional[str]`（前後空白除去、空なら `None`）と `serial_number_match_key(value: str) -> str`（前後空白除去 + 大文字化）を追加する（data-model.md の `PC.serialNumber` V-002 / V-003）
- [X] T003 [P] 新規ファイル `frontend/src/lib/bios-serial-number.ts` を作成し、`toSerialNumberMatchKey(value: string | null | undefined): string`（比較用キー: 前後空白除去 + 大文字化、未設定は空文字。バックエンドの `serial_number_match_key` と同じ規則）を実装・export する（data-model.md の `PC.serialNumber` V-003）

**Checkpoint**: 正規化ヘルパーがフロント・バックエンドで利用可能

---

## Phase 3: User Story 1 - PC登録時にシリアル番号を自動取得して保存する (Priority: P1) 🎯 MVP

**Goal**: 登録画面で貼り付け JSON の `BiosSerialNumber` を画面側で読み取り「シリアル番号」欄（任意）へ自動入力し、`POST /api/pcs` で `PCs.serialNumber` に保存する

**Independent Test**: quickstart.md 3-1 — ダミー JSON を貼り付けて抽出 → シリアル番号欄に自動入力 → 登録 → PC 詳細画面にシリアル番号が表示される。空欄でも登録できる

### Tests for User Story 1

- [X] T004 [US1] 新規ファイル `backend/ecs/tests/test_pc_serial_number_api.py` を作成し、`test_owner_registration_api.py` と同じ fixture（`api_client` / `user_repository_mock` / `pc_create_mock`）で次を検証する: (a) `serialNumber: " PF4ABCD1 "` を含む構造化登録で `create_pc_transaction` に `serial_number="PF4ABCD1"` が渡る、(b) `serialNumber` 省略・`null`・空白のみでは `serial_number` が渡らない（data-model.md の `PC.serialNumber` V-001 / V-002、contracts/pc-create-api.md）
- [X] T005 [P] [US1] `backend/ecs/tests/` 内の既存 Gemini 送信テストに `BiosSerialNumber` が Gemini 送信前に除外されることの検証があるか確認し、無ければ `backend/ecs/tests/test_pc_serial_number_api.py` に `gemini_service` の送信前除外（`_SENSITIVE_KEY_PATTERNS`）を検証するテストを追加する（FR-003）

### Implementation for User Story 1

- [X] T006 [P] [US1] `backend/ecs/src/models/pc.py` の `PcCreateRequest` に `serial_number: Optional[str] = None` を追加する（data-model.md の `PC.serialNumber` V-001）
- [X] T007 [US1] `backend/ecs/src/main.py` の `create_pc_endpoint` で、`structured_specs` の抽出タプルに `"serial_number"` を追加し、値は T002 の `normalize_serial_number` を通して `None` なら含めないようにする。`serialNumber` を送らない既存リクエストの呼び出し引数が変わらないことを `backend/ecs/tests/test_owner_registration_api.py` で確認する（data-model.md の `PC.serialNumber` V-001 / V-002）
- [X] T008 [US1] `backend/ecs/src/services/pc_service.py` の `create_pc_transaction` で `serialNumber` に `normalize_serial_number(parsed_specs.get("serial_number"))` を設定する（`_serialize_item` により `None` は保存されない）（data-model.md の `PC.serialNumber` V-002）
- [X] T009 [P] [US1] `frontend/src/lib/bios-serial-number.ts` に `extractBiosSerialNumber(parsedJson: unknown): string | null` を追加する。オブジェクトの `BiosSerialNumber` が文字列なら前後空白を除去して返し、空・文字列以外・[research.md R-002](./research.md) の無効値（大文字小文字無視の固定リストおよび `0` のみの値）は `null` を返す（表記は大文字化しない）
- [X] T010 [P] [US1] `frontend/src/services/pc-api.ts` の `PcSpecs` に `serialNumber?: string | null` を追加する（contracts/pc-create-api.md「Frontend Client 契約」）
- [X] T011 [US1] `frontend/src/app/pcs/register/page.tsx` に任意項目の「シリアル番号」入力欄（`id="serialNumber"`、`*` なし、contracts/pc-create-api.md の補足文）を追加する。`initialSpecs` に `serialNumber: ''` を追加するが、`specFields` の必須チェック対象には含めない。登録時は前後空白を除去し、空なら `serialNumber` を送らない（data-model.md の `PC.serialNumber` V-001）
- [X] T012 [US1] `frontend/src/app/pcs/register/page.tsx` の `handleExtract` で `JSON.parse` の結果を保持し、`extractBiosSerialNumber` が値を返した場合は Gemini 抽出（`parseSpecs`）の成否に関わらず `serialNumber` を更新する。`parseSpecs` 成功時の `setSpecs` で `serialNumber` を上書き・消去しないようにする。無効値・未取得時は欄を変更せず、contracts/pc-create-api.md「登録画面の表示契約」の案内文を表示する（有効値の自動入力時・欄の編集時は案内を消す）（FR-002 / FR-007）

**Checkpoint**: 登録時にシリアル番号が保存され、PC 詳細画面に表示される（US1 単独で価値提供可能）

---

## Phase 4: User Story 2 - シリアル番号から管理番号を特定する (Priority: P2)

**Goal**: PC 一覧画面にシリアル番号列と検索欄を追加し、大文字小文字・前後空白を無視した部分一致で絞り込む

**Independent Test**: quickstart.md 3-3 — シリアル番号が登録済みの PC がある状態で、検索欄に一部・小文字・前後空白付きの値を入力して該当 PC のみ表示される。0 件表示・クリアで全件に戻る

### Implementation for User Story 2

- [X] T013 [P] [US2] `frontend/src/lib/bios-serial-number.ts` に `matchesSerialNumber(serialNumber: string | null | undefined, query: string): boolean` を追加する（`toSerialNumberMatchKey` 後の部分一致。正規化後のクエリが空なら `true`、シリアル番号未設定は空クエリ以外で `false`）（data-model.md「一覧画面の検索条件」、contracts/pc-list-serial-search-ui.md「絞り込み規則」）
- [X] T014 [US2] `frontend/src/app/pcs/page.tsx` の `columns` に「シリアル番号」をモデル名の後へ追加し、各行に `formatSpecValue(pc.serialNumber)` のセルを追加する（contracts/pc-list-serial-search-ui.md「UI 要素」）
- [X] T015 [US2] `frontend/src/app/pcs/page.tsx` に `serialNumberQuery` state と「シリアル番号で検索」ラベル付きの `type="search"` 入力欄を追加し、`renderTable` に渡る `pcs` を `matchesSerialNumber` で絞り込む。絞り込み中は `role="status"` で「{n}件が一致しました。」、0 件時は表の代わりに「該当するPCがありません。」を表示する。検索欄は一覧取得成功時のみ表示する（`frontend/src/components/pc-list-state.tsx` は変更しない）（contracts/pc-list-serial-search-ui.md）

**Checkpoint**: 一覧画面でシリアル番号から管理番号・ステータス・オーナーを特定できる

---

## Phase 5: User Story 3 - 同一シリアル番号の重複登録を防ぐ (Priority: P3)

**Goal**: `POST /api/pcs` で既存 PC（全ステータス）と正規化値が一致する場合 409 で登録を拒否し、登録画面に既存の管理番号を表示する

**Independent Test**: quickstart.md 3-2 — 登録済みと同じシリアル番号（大文字小文字違い）で登録 → 拒否され既存管理番号が表示、PC 数は増えず、入力内容は保持される

### Tests for User Story 3

- [X] T016 [US3] `backend/ecs/tests/test_pc_serial_number_api.py` に次を追加する: (a) 既存 PC（`Disposed` 含む）と大文字小文字・前後空白のみ異なるシリアル番号で 409 `{"detail": "duplicate_serial_number", "existingPcId": ...}` が返り `create_pc_transaction` が呼ばれない、(b) 一致する既存 PC が複数ある場合は管理番号昇順の先頭を返す、(c) シリアル番号未設定の登録では重複検索が呼ばれない、(d) 冪等性 `REPLAY` の場合は重複検索より前に保存済み応答が返る（data-model.md の `PC.serialNumber` V-004 / V-005、`PC.status`、`PC.pcId`、contracts/pc-create-api.md「409 Conflict」）

### Implementation for User Story 3

- [X] T017 [US3] `backend/ecs/src/services/pc_service.py` に `find_pc_id_by_serial_number(serial_number: str, table=None) -> Optional[str]` を追加する。`PCs` テーブル（`PCS_TABLE_NAME`）を `ProjectionExpression` で `pcId` と `serialNumber` のみに絞ってページング scan し、T002 の `serial_number_match_key` が一致する `pcId` を昇順で最初の 1 件返す（全ステータス対象）（data-model.md の `PC.serialNumber` V-004、`PC.status`、`PC.pcId`、research.md R-004）
- [X] T018 [US3] `backend/ecs/src/main.py` の `create_pc_endpoint` で、`idempotency_short_circuit` 判定と `owner_request_id` 確認の**後**、`create_pc_transaction` 呼び出しの**前**に、正規化後のシリアル番号がある場合のみ `find_pc_id_by_serial_number` を呼び、一致すれば `JSONResponse(status_code=409, content={"detail": "duplicate_serial_number", "existingPcId": <pcId>})` を返す。`find_pc_id_by_serial_number` は `create_pc_transaction` と同様に `src.main` へ import し、テストでは既存の `pc_create_mock` fixture（`backend/ecs/tests/conftest.py`）と同じく `monkeypatch.setattr("src.main.find_pc_id_by_serial_number", ...)` で差し替える（data-model.md の `PC.serialNumber` V-004 / V-005、contracts/pc-create-api.md「処理順序」）
- [X] T019 [P] [US3] `frontend/src/services/pc-api.ts` の `ApiError` に任意プロパティ `existingPcId?: string` を追加し、`throwApiError` で応答本文の `existingPcId` が文字列の場合に設定する。既存の `ApiError` 生成箇所の引数互換を保つ（contracts/pc-create-api.md「Frontend Client 契約」、research.md R-005）
- [X] T020 [US3] `frontend/src/app/pcs/register/page.tsx` の `handleSubmit` の catch で `error.status === 409 && error.detail === 'duplicate_serial_number'` を判定し、「このシリアル番号は既に管理番号 {existingPcId} のPCとして登録されています。シリアル番号を確認してください。」を登録エラーとして表示、`serialNumber` 欄にフィールドエラーを付与する。入力内容はリセットしない（contracts/pc-create-api.md「登録画面の表示契約」）

**Checkpoint**: 重複したシリアル番号での新規登録が拒否され、既存の管理番号が案内される

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: 全ストーリー横断の検証

- [X] T021 `backend/ecs` で `pytest` と `ruff check .` を実行し、既存テストを含め全件成功することを確認する
- [X] T022 `frontend` で `npm run build` を実行し、型エラー・ビルドエラーがないことを確認する
- [ ] T023 [quickstart.md](./quickstart.md) の「3-A. ローカル検証」（書き込みなし）をマージ前に実施し、結果（管理番号と OK / NG のみ。実シリアル番号は記載しない）を `specs/issue-36-serial-number-identification/quickstart.md` の末尾に検証記録として追記する
- [ ] T025 マージ・デプロイ後に [quickstart.md](./quickstart.md) の「3-B. 本番検証」を実施し、結果を同ファイル末尾の検証記録に追記する
- [X] T024 変更ファイルが plan.md「Project Structure」の範囲（`backend/ecs/src/main.py`、`backend/ecs/src/models/pc.py`、`backend/ecs/src/services/pc_service.py`、`backend/ecs/tests/test_pc_serial_number_api.py`、`frontend/src/lib/bios-serial-number.ts`、`frontend/src/services/pc-api.ts`、`frontend/src/app/pcs/register/page.tsx`、`frontend/src/app/pcs/page.tsx`、`docs/ubiquitous-language.md`）に限られていることを `git diff --stat main` で確認する（厳格なスコープ制限）

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: 依存なし。最初に実施（用語定義は実装前必須）
- **Foundational (Phase 2)**: Setup 完了後。全ユーザーストーリーをブロック
- **US1 (Phase 3)**: Foundational 完了後
- **US2 (Phase 4)**: Foundational 完了後。US1 とは独立（ただし実データでの検証には US1 で保存されたシリアル番号、または Issue #41 の編集機能で設定したシリアル番号が必要）
- **US3 (Phase 5)**: Foundational 完了後。バックエンドは US1 の T006〜T008、フロントエンドは T011（シリアル番号欄）に依存
- **Polish (Phase 6)**: 対象ストーリー完了後

### User Story Dependencies

- **US1 (P1)**: 他ストーリーへの依存なし
- **US2 (P2)**: 他ストーリーへの依存なし（フロントエンドのみ）
- **US3 (P3)**: US1（登録 API へのシリアル番号受け渡し、登録画面の入力欄）に依存

### Within Each User Story

- テスト（T004 / T016）を先に書き、失敗することを確認してから実装する
- モデル（T006）→ エンドポイント（T007）→ サービス（T008）
- `frontend/src/app/pcs/register/page.tsx` を変更する T011 → T012 → T020 は同一ファイルのため順次実施

### Parallel Opportunities

- T002 と T003（バックエンド／フロントエンドの正規化ヘルパー）
- US1: T005、T006、T009、T010 は別ファイルのため並行可能
- US2 全体（フロントエンドのみ）は US1 のバックエンド作業と並行可能
- US3: T019（`pc-api.ts`）はバックエンドの T017 / T018 と並行可能

---

## Parallel Example: User Story 1

```text
Task: "T006 PcCreateRequest に serial_number を追加（backend/ecs/src/models/pc.py）"
Task: "T009 extractBiosSerialNumber を追加（frontend/src/lib/bios-serial-number.ts）"
Task: "T010 PcSpecs に serialNumber を追加（frontend/src/services/pc-api.ts）"
```

## Parallel Example: User Story 3

```text
Task: "T017 find_pc_id_by_serial_number を追加（backend/ecs/src/services/pc_service.py）"
Task: "T019 ApiError に existingPcId を追加（frontend/src/services/pc-api.ts）"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1（用語定義）→ Phase 2（正規化ヘルパー）
2. Phase 3（US1）でシリアル番号の自動入力・保存を実現
3. **STOP and VALIDATE**: quickstart.md 3-1 で検証

### Incremental Delivery

1. Setup + Foundational → 基盤完成
2. US1 → 登録時にシリアル番号が蓄積され始める（MVP）
3. US2 → 返却・保管 PC の突合が可能になる
4. US3 → 二重採番を防止
5. Polish → 全体検証・スコープ確認

---

## Notes

- [P] = 別ファイル・依存なし
- 検証には実機の実シリアル番号を使わず、ダミー値のみを使用する（Security First）
- `frontend/src/app/pcs/register/page.tsx` は Issue #39 でも変更されるため、変更範囲をシリアル番号関連に限定する
- PC 情報編集画面（`frontend/src/app/pcs/[pcId]/edit/page.tsx`）・未使用 PC 一覧画面は変更しない
- タスクまたは論理的なまとまりごとにコミットする

## 実装メモ（2026-12-04）

- T007: `structured_specs` の抽出タプルには入れず、`serial_number` を別の引数で渡す形にした。シリアル番号だけが送られたときに、貼り付け全文の Gemini 抽出が飛ばされるのを防ぐため。`create_pc_transaction` 側でも `serial_number` を取り出してから抽出の要否を判定している。
- T011: `initialSpecs` には入れず、`serialNumber` を専用の state にした。抽出成功時の `setSpecs` で上書きされず、必須項目の一覧（`specFields`）にも影響しないため。
- T021: pytest は全件成功した（125件）。ただし `tests/test_naming_convention.py` は元から、リポジトリのルートから実行する必要がある。ruff は venv に導入して実行した。今回の変更による新規指摘は 0 件（変更した3ファイルの指摘数は main と同じ 114 件、新規テストファイルは指摘なし）。全体の 218 件は既存コードの指摘で、スコープ外のため未対応。
- T023 / T025: 手動 E2E は 2 段階に分けた。マージ前にローカルで書き込みなしの確認（T023）を行い、マージ・デプロイ後に本番で最終確認（T025）を行う。登録成功時の保存はバックエンド単体テストで確認済み。

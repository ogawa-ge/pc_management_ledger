# タスク：Issue #15 CORS 許可オリジンの環境別管理

**対象**：`issue-15-configure-cors-origins`。パスの基点は `D:/workspace/pc_management_ledger/`。設計資料のリンクは本書基準。

**入力**：[仕様](spec.md)・[計画](plan.md)・[調査](research.md)・[設定モデル](data-model.md)・[通信契約](contracts/cors.md)・[検証手順](quickstart.md)。`[P]` は前提完了後に並行できるタスク。テストは実装より先に追加し、新規要件での失敗と既存動作の維持を区別する。

## Phase 1：準備

- [ ] T001 `docs/ubiquitous-language.md` にオリジン、環境別許可一覧、`allowedOrigins` と `ALLOWED_ORIGINS` の役割を定義し、実装前に `.specify/memory/constitution.md` と照合する。
- [ ] T002 `backend/lambda/tests/test_cors.py` と `backend/ecs/tests/test_cors.py` を別プロセスで実行し、現行の期待値と失敗の有無を控える。既存の固定 URL は移行先の既定値にしない。

## Phase 2：共通の検証基盤（両ストーリーの前提）

- [ ] T003 `backend/tests/cors-cases.json` に [data-model.md](data-model.md) の全変換規則・状態変化に対応するダミー入力、期待一覧、許可・拒否の要求元を定義する。未設定と空、混在、既定ポート、IPv4・IPv6、類似ドメイン、旧→新の切替を区別する。
- [ ] T004 [P] `backend/lambda/tests/test_cors.py` に共通ケースを読み、環境設定後の子プロセスで `src.main` を初回ロードする検証用処理を追加する。AWS 呼び出しはモックにする。
- [ ] T005 [P] `backend/ecs/tests/test_cors.py` に共通ケースを読み、環境設定後の子プロセスで `src.main` を初回ロードする検証用処理を追加する。未設定ケースは dotenv の補完を抑止する。

**通過条件**：同じ入力を両アプリで独立に再生でき、ケースの順序や開発者のローカル設定で結果が変わらない。

## Phase 3：US1 環境ごとに利用可能な画面を切り替える（P1・MVP）

**目的**：運用担当者がコード変更なしで環境ごとに新旧画面を追加・削除できるようにする。

### 先行テスト

- [ ] T006 [P] [US1] `infrastructure/tests/unit/test_cors.py` に配布契約の合成テストを追加する。指定・省略・非文字列の入力、API 関数とコンテナの値の一致、監視関数への非注入、配布先ごとの合成結果の独立性を検証する。
- [ ] T007 [P] [US1] `backend/lambda/tests/test_cors.py` の固定 URL 前提を共通ケースに置換し、解析結果と再起動後の追加・削除を通常応答で検証する。
- [ ] T008 [P] [US1] `backend/ecs/tests/test_cors.py` の固定 URL 前提を共通ケースに置換し、解析結果と再起動後の追加・削除を通常応答で検証する。

### 実装・検証

- [ ] T009 [P] [US1] `backend/lambda/src/cors_config.py` に [data-model.md](data-model.md) の `環境別設定.入力文字列`、`オリジン.スキーム`、`オリジン.ホスト`、`オリジン.実効ポート`、`許可一覧.正規化したオリジン` に従う純粋な解析処理を実装する。
- [ ] T010 [P] [US1] `backend/ecs/src/cors_config.py` に [data-model.md](data-model.md) の `環境別設定.入力文字列`、`オリジン.スキーム`、`オリジン.ホスト`、`オリジン.実効ポート`、`許可一覧.正規化したオリジン` に従う純粋な解析処理を実装する。
- [ ] T011 [P] [US1] `infrastructure/stacks/lambda_stack.py` に [data-model.md](data-model.md) の `環境別設定.入力文字列` を受け取る引数を設け、配布契約に従って API 関数にだけ渡す。
- [ ] T012 [P] [US1] `infrastructure/stacks/ecs_stack.py` に [data-model.md](data-model.md) の `環境別設定.入力文字列` を受け取る引数を設け、配布契約に従って対象コンテナに渡す。
- [ ] T013 [P] [US1] `infrastructure/app.py` で [data-model.md](data-model.md) の `環境別設定.配布先` と `環境別設定.入力文字列` に対応する既存配布先の CDK 入力を一度取得し、型を検証して両スタックに渡す。
- [ ] T014 [P] [US1] `backend/lambda/src/main.py` の固定リストを起動時の解析結果（[data-model.md](data-model.md) の `許可一覧.正規化したオリジン`）に置換し、既存の資格情報・メソッド・ヘッダー設定を維持する。
- [ ] T015 [P] [US1] `backend/ecs/src/main.py` の固定リストを起動時の解析結果（[data-model.md](data-model.md) の `許可一覧.正規化したオリジン`）に置換し、dotenv 読込順と内部署名検証の順序を維持する。
- [ ] T016 [US1] `docs/deployment_checklist.md` から `specs/issue-15-configure-cors-origins/quickstart.md` を案内し、3環境の単一・複数指定、配布ごとの入力、追加・削除、未設定・無効値、差分確認、復旧手順を実装に合わせる。
- [ ] T017 [US1] `specs/issue-15-configure-cors-origins/quickstart.md` のローカル検証と T006〜T008 を実行し、3環境相当の独立した設定で追加・削除を再現する。両サービスの固定 URL が消えたことも検索で確認する。

**独立合格条件**：旧のみ→新旧併用→新のみの各段階で両サービスの判定が一致し、対象外の環境は不変。未設定・無効値・混在の結果が共通ケースと一致する。

## Phase 4：US2 許可された画面でログイン後の操作を続ける（P1）

**目的**：事前確認と通常要求の両方で、正規画面の読み取りを維持し、未登録画面への許可を防ぐ。

### 先行テスト

- [ ] T018 [P] [US2] `backend/lambda/tests/test_cors.py` に [通信契約](contracts/cors.md) の通常要求・OPTIONS の許可／拒否、Origin なし、認証を維持した応答、事前確認時の ECS 起動・稼働記録・転送が各0回であることの検証を追加する。
- [ ] T019 [P] [US2] `backend/ecs/tests/test_cors.py` に [通信契約](contracts/cors.md) の通常要求・OPTIONS の許可／拒否、Origin なし、内部署名検証の維持を確認するテストを追加する。
- [ ] T020 [US2] `backend/lambda/tests/test_cors.py` で旧許可先を含む ECS 応答を模擬し、Lambda 拒否時の許可漏れを修正前に再現する。両側許可時の単一の許可先、大小文字混在、他の Vary 値と業務応答の保持も検証する。

### 実装・検証

- [ ] T021 [US2] `backend/lambda/src/main.py` の `proxy_to_ecs` で下流の `Access-Control-*` 応答ヘッダーを大文字小文字を問わず除外し、公開判定を既存の Lambda ミドルウェアに委ねる。既存の応答除外規則と署名処理は維持する。
- [ ] T022 [US2] `backend/lambda/tests/test_cors.py` と `backend/ecs/tests/test_cors.py` を別々に実行し、[通信契約](contracts/cors.md) のステータス、許可先、資格情報、Vary、要求メソッド・ヘッダーとプロキシ境界の結果を照合する。

**独立合格条件**：固定のダミー設定で許可・拒否 × 通常・事前確認 × 2サービスの8件が一致し、ECS だけが許可した場合にも公開応答に許可先が出ない。通常要求の HTTP 状態だけでは拒否を判定しない。

## Phase 5：横断検証とリリース確認

- [ ] T023 [P] `specs/issue-15-configure-cors-origins/quickstart.md` の検証に加え、`backend/lambda/tests/` と `backend/ecs/tests/` の回帰テストを別プロセスで実行し、認証・署名・起動制御に退行がないことを確認する。
- [ ] T024 [P] `infrastructure/tests/unit/test_cors.py` を再実行し、`infrastructure/app.py` を使った CDK 合成結果と承認対象環境の差分を確認する。想定外の資源変更や意図しない空一覧があれば配布を止める。
- [ ] T025 `docs/deployment_checklist.md` に従い、運用担当者が現行の利用先・配布先・復旧値を照合する。各環境の承認後に限り、検証→本番の順で `specs/issue-15-configure-cors-origins/quickstart.md` の反映・公開経路確認を行う。認証済み一覧表示、未登録画面の本要求抑止、旧画面削除、他環境の不変を確認し、差異があれば展開を止めて復旧する。

**完了条件**：自動検証と環境別の確認結果を区別する。配布承認や環境がない場合は T025 を未完了のまま残す。

## 依存関係・並行実行例

- T001 → T002 → T003 →（T004・T005）→ US1 → US2 →（T023・T024）→ T025。両ストーリーは同じテストファイルを編集するため、ストーリー間は直列にする。
- **US1**：T006・T007・T008 を並行して失敗を確認後、T009〜T012 を並行実施。T011・T012 → T013、T009 → T014、T010 → T015。T013〜T015 は並行可能。合流後 T016 → T017。
- **US2**：T018 と T019 を並行実施後、T020 → T021 → T022。US1 の配布作業や実 AWS への接続なしで検証可能。

## 実装戦略・要件対応

1. **MVP**：Phase 1〜3 で設定切替をローカルと合成結果で実証する。ここでは公開しない。
2. **公開前**：Phase 4 で下流との不一致を再現・解消し、Phase 5 の横断検証を経て承認済み環境のみ反映する。

| 要件 | 成功基準 | 主な検証タスク |
|---|---|---|
| FR-001、FR-006 | SC-001 | T006、T016、T017、T024、T025 |
| FR-002、FR-003、FR-004 | SC-002 | T006、T018〜T022、T025 |
| FR-005 | SC-003、SC-004 | T003、T007、T008、T017 |
# タスク：Issue #15 CORS 許可オリジンの環境別管理

**対象**：`issue-15-configure-cors-origins`。作業パスはリポジトリルート基準、設計資料のリンクは本書基準。

**入力**：[仕様](spec.md)・[計画](plan.md)・[調査](research.md)・[設定モデル](data-model.md)・[通信契約](contracts/cors.md)・[検証手順](quickstart.md)。`[P]` は前提完了後に並行できるタスク。テストは実装より先に追加し、新規要件での失敗と既存動作の維持を区別する。

## Phase 1：準備

- [X] T001 `docs/ubiquitous-language.md` にオリジン、環境別許可一覧、`allowedOrigins` と `ALLOWED_ORIGINS` の役割を定義し、実装前に `.specify/memory/constitution.md` と照合する。
- [X] T002 [検証手順 §1.1](quickstart.md) に従いバックエンド用と CDK 用の仮想環境を分離する。`backend/lambda/tests/test_cors.py` と `backend/ecs/tests/test_cors.py` をバックエンド環境の別プロセスで実行し、現行の期待値と失敗の有無を控える。既存の固定 URL は移行先の既定値にしない。

## Phase 2：共通の検証基盤（両ストーリーの前提）

- [X] T003 `backend/tests/cors-cases.json` に [data-model.md](data-model.md) の全変換規則・状態変化に対応するダミー入力、期待一覧、許可・拒否の要求元を定義する。未設定と空、混在、既定ポート、IPv4・IPv6、類似ドメイン、旧→新の切替を区別する。
- [X] T004 [P] `backend/lambda/tests/test_cors.py` に共通ケースを読み、環境設定後の子プロセスで `src.main` を初回ロードする検証用処理を追加する。AWS 呼び出しはモックにする。
- [X] T005 [P] `backend/ecs/tests/test_cors.py` に共通ケースを読み、環境設定後の子プロセスで `src.main` を初回ロードする検証用処理を追加する。未設定ケースは dotenv の補完を抑止する。

**通過条件**：同じ入力を両アプリで独立に再生でき、ケースの順序や開発者のローカル設定で結果が変わらない。

## Phase 3：US1 環境ごとに利用可能な画面を切り替える（P1・MVP）

**目的**：運用担当者がコード変更なしで環境ごとに新旧画面を追加・削除できるようにする。

### 先行テスト

- [X] T006 [P] [US1] `infrastructure/tests/unit/test_cors.py` に配布契約の合成テストを追加する。指定・省略・非文字列の入力、API 関数とコンテナの値の一致、監視関数への非注入、配布先ごとの合成結果の独立性を検証する。
- [X] T007 [P] [US1] `backend/lambda/tests/test_cors.py` の固定 URL 前提を共通ケースに置換し、解析結果と再起動後の追加・削除を通常応答で検証する。
- [X] T008 [P] [US1] `backend/ecs/tests/test_cors.py` の固定 URL 前提を共通ケースに置換し、解析結果と再起動後の追加・削除を通常応答で検証する。

### 実装・検証

- [X] T009 [P] [US1] `backend/lambda/src/cors_config.py` に [data-model.md](data-model.md) の `環境別設定.入力文字列`、`オリジン.スキーム`、`オリジン.ホスト`、`オリジン.実効ポート`、`許可一覧.正規化したオリジン` に従う純粋な解析処理を実装する。
- [X] T010 [P] [US1] `backend/ecs/src/cors_config.py` に [data-model.md](data-model.md) の `環境別設定.入力文字列`、`オリジン.スキーム`、`オリジン.ホスト`、`オリジン.実効ポート`、`許可一覧.正規化したオリジン` に従う純粋な解析処理を実装する。
- [X] T011 [P] [US1] `infrastructure/stacks/lambda_stack.py` に [data-model.md](data-model.md) の `環境別設定.入力文字列` を受け取る引数を設け、配布契約に従って API 関数にだけ渡す。
- [X] T012 [P] [US1] `infrastructure/stacks/ecs_stack.py` に [data-model.md](data-model.md) の `環境別設定.入力文字列` を受け取る引数を設け、配布契約に従って対象コンテナに渡す。
- [X] T013 [P] [US1] `infrastructure/app.py` で [data-model.md](data-model.md) の `環境別設定.配布先` と `環境別設定.入力文字列` に対応する既存配布先の CDK 入力を一度取得し、型を検証して両スタックに渡す。
- [X] T014 [P] [US1] `backend/lambda/src/main.py` の固定リストを起動時の解析結果（[data-model.md](data-model.md) の `許可一覧.正規化したオリジン`）に置換し、既存の資格情報・メソッド・ヘッダー設定を維持する。
- [X] T015 [P] [US1] `backend/ecs/src/main.py` の固定リストを起動時の解析結果（[data-model.md](data-model.md) の `許可一覧.正規化したオリジン`）に置換し、dotenv 読込順と内部署名検証の順序を維持する。
- [X] T016 [US1] `docs/deployment_checklist.md` から `specs/issue-15-configure-cors-origins/quickstart.md` を案内する。3環境の単一・複数指定、正本と管理責任、再配布時の照合、追加・削除、未設定・無効値、全件削除の承認、差分確認と復旧手順を実装に合わせる。
- [X] T017 [US1] `specs/issue-15-configure-cors-origins/quickstart.md` §1.2 のみで T006〜T008 を検証し、3環境相当の独立した設定で追加・削除・0件への切替を再現する。両サービスの固定 URL が消えたことも検索で確認する。通信契約の検証は T022 で行う。

**独立合格条件**：旧のみ→新旧併用→新のみの各段階で両サービスの判定が一致し、対象外の環境は不変。未設定・無効値・混在の結果が共通ケースと一致する。

## Phase 4：US2 許可された画面でログイン後の操作を続ける（P1）

**目的**：事前確認と通常要求の両方で、正規画面の読み取りを維持し、未登録画面への許可を防ぐ。

### 先行テスト

- [X] T018 [P] [US2] `backend/lambda/tests/test_cors.py` に [通信契約](contracts/cors.md) の通常要求・OPTIONS の許可／拒否、Origin なし、認証を維持した応答、事前確認時の ECS 起動・稼働記録・転送が各0回であることの検証を追加する。
- [X] T019 [P] [US2] `backend/ecs/tests/test_cors.py` に [通信契約](contracts/cors.md) の通常要求・OPTIONS の許可／拒否、Origin なし、内部署名検証の維持を確認するテストを追加する。
- [X] T020 [US2] `backend/lambda/tests/test_cors.py` で旧許可先を含む ECS 応答を模擬し、Lambda 拒否時の許可漏れを修正前に再現する。両側許可時の単一の許可先、大小文字混在、他の Vary 値と業務応答の保持も検証する。

### 実装・検証

- [X] T021 [US2] `backend/lambda/src/main.py` の `proxy_to_ecs` で下流の `Access-Control-*` 応答ヘッダーを大文字小文字を問わず除外し、公開判定を既存の Lambda ミドルウェアに委ねる。既存の応答除外規則と署名処理は維持する。
- [X] T022 [US2] T021 完了後に [検証手順 §1.3](quickstart.md) に従い `backend/lambda/tests/test_cors.py` と `backend/ecs/tests/test_cors.py` を別々に実行し、[通信契約](contracts/cors.md) のステータス、許可先、資格情報、Vary、要求メソッド・ヘッダーとプロキシ境界の結果を照合する。

**独立合格条件**：固定のダミー設定で許可・拒否 × 通常・事前確認 × 2サービスの8件が一致し、ECS だけが許可した場合にも公開応答に許可先が出ない。通常要求の HTTP 状態だけでは拒否を判定しない。

## Phase 5：横断検証とリリース確認

- [X] T023 [P] バックエンド用仮想環境で `backend/lambda/tests/` と `backend/ecs/tests/` の回帰テストを別プロセスで実行し、認証・署名・起動制御に退行がないことを確認する。配布は行わない。
- [X] T024 [P] CDK 用仮想環境で `infrastructure/tests/unit/test_cors.py` を再実行し、[検証手順 §2.1](quickstart.md) で `infrastructure/app.py` の合成結果・差分を環境別の正本と照合する。入力漏れ・無効値・未承認の全件削除・想定外の変更は中止し、承認済みの全件削除では両対象が空文字列になることを確認する。ここでは配布しない。
- [X] T025 `docs/deployment_checklist.md` で利用先・配布先・復旧値を照合し、検証→本番の順で各環境の T024 と配布承認を経て [検証手順 §2.2・§3](quickstart.md) を実施する。通常時は認証済み一覧表示と旧画面削除、全件削除時は全旧許可先の拒否を確認する。未登録画面で通常 GET の読み取り不可と OPTIONS 失敗による本要求抑止を別々に記録し、他環境の不変を確認する。差異があれば展開を止めて復旧する。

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
## 実施記録（2026-12-18）

- T022・T023：Lambda 59件（CORS 31件を含む）、ECS 156件（CORS 29件を含む）と別プロセスでのダミーキー存在確認1件が成功。Gemini 実接続は対象外。
- T024：CDK 単体テスト6件、配布前入力のモック検証8件が成功。再認証後、検証用の指定オリジン1件を Amplify の main ブランチと照合。既存のログイン許可ドメインと内部署名設定を維持して Docker で再合成し、`cdk diff --method=template` と配布済みテンプレートの比較で確認した。API Lambda と ECS に同じ許可先を追加し、Lambda のコードと ECS のイメージを更新する差分。監視関数は共有コードの参照のみ更新され、設定に変更なし。再合成時に前回の依存関係警告は再発しなかった。

## 検証環境への反映記録（2026-12-23、T025）

- 承認済みの検証環境のみ反映。本番は未開設。LambdaStack と EcsStack は UPDATE_COMPLETE、反映後のテンプレート差分は0件。ログイン許可ドメインと内部署名設定を維持し、API Lambda と ECS の許可先が指定の1件と一致。ECS は新しいタスク定義で1台稼働、更新完了。
- 公開 API：登録済みの GET・OPTIONS はともに 200 で読み取り許可あり。未登録と旧許可先 localhost:3000 は GET 200 でも読み取り許可なし、OPTIONS 400。計6件成功。
- Chrome：登録画面から通常 GET と事前確認後の GET に成功。未登録画面では GET 200 の応答を読み取れず、別の要求では OPTIONS 400 後に本要求が送信されないことを通信記録で確認。
- 既存の認証済みセッションで実際の PC 一覧を閲覧。ECS 起動中の初回 503 の後、再試行で 200 と表の表示を確認。新規 OAuth ログインは未実施。業務データの書き込みなし。

# 実装計画：CORS 許可オリジンの環境別管理

**ブランチ**：`issue-15-configure-cors-origins` ｜ **作成日**：2026-12-16 ｜ **入力**：[Issue #15 仕様書](spec.md)

## 概要

環境ごとの許可先を CDK の `allowedOrigins` で一度受け取り、API 用 Lambda と ECS コンテナの `ALLOWED_ORIGINS` に同じ文字列を設定する。各プロセスで起動時に正規化し、既存の CORS 判定に渡す。空の場合は別オリジンからの読み取りを許可しない。公開応答に内部の許可判定を流用しない。

## 技術コンテキスト

| 項目 | 内容 |
|---|---|
| 言語・対象 | Python 3.12（Lambda）、3.11（ECS）、AWS 上の Web サービス |
| 依存 | 既存 FastAPI 0.104.1、Mangum、AWS CDK v2、Python 標準ライブラリ。依存追加なし |
| 設定・保存 | 環境別の配布設定とプロセス内の読み取り専用一覧。DB・API スキーマ変更なし |
| 検証 | pytest、TestClient、CDK 合成結果、ブラウザーでの確認 |
| 性能・コスト | 設定解析は起動時のみ。要求ごとの外部設定取得とプリフライト起因の ECS 起動は各0回 |
| 範囲・制約 | ローカル・検証・本番、2サービス。許可一覧の反映には再起動または再配布が必要。既存の認証・署名・操作種別・ヘッダー範囲は維持 |

## 憲章チェック（v1.1.2）

| 原則 | 調査前 | 設計後の確認 |
|---|---|---|
| 日本語・一次資料・機密保護 | 適合 | 適合。既存の `specs/001-pc-management/data-model.md` と `contracts/api.md` の業務定義に変更なし。例はダミーのみ |
| 責務分離・費用 | 適合 | 適合。公開側は Lambda、内部処理は ECS。新規の常駐資源や ALB なし。自動停止に変更なし |
| 命名・用語 | 適合 | 適合。実装に先立ち `docs/ubiquitous-language.md` にオリジン・許可一覧の定義と設定名を追記。Python は snake_case |
| Issue 単位・最小変更 | 適合 | 適合。設計資料は専用ディレクトリ内。画面・AI・業務ロジックは対象外 |

例外なし。実装開始時に再確認する。

## プロジェクト構成

### 設計資料

- Phase 0：[調査と代替案](research.md)
- Phase 1：[設定モデル](data-model.md)、[設定・通信契約](contracts/cors.md)、[運用と検証](quickstart.md)
- 作業分解は次工程。ここでは tasks.md を作成しない。

### 変更予定箇所（リポジトリルート基準）

| パス | 変更内容 |
|---|---|
| `infrastructure/app.py`、`infrastructure/stacks/lambda_stack.py`、`infrastructure/stacks/ecs_stack.py` | 共通入力を両スタックの引数に渡す。API 関数とコンテナだけに注入し、タイムアウト監視関数は除外 |
| `backend/lambda/src/`、`backend/ecs/src/` | 各 `cors_config.py` で解析し `main.py` の固定リストを置換。Lambda の応答転送時だけ下流 CORS ヘッダーを除外 |
| `backend/lambda/tests/test_cors.py`、`backend/ecs/tests/test_cors.py`、`backend/tests/cors-cases.json` | 固定ドメイン依存をダミーの共通ケースに置換。設定別に起動を分離し、プロキシ境界もテスト |
| `infrastructure/tests/unit/test_cors.py` | 合成した両テンプレートの注入先、入力一致、未指定時の値を検証 |
| `docs/ubiquitous-language.md`、`docs/deployment_checklist.md` | 用語を先に定義し、既存の配布手順から本 Issue の運用手順へ案内 |

配布単位を変更せず、共通テストデータで二つの解析処理の差を検出する。リリース時は配布先・従来値を確認し、両スタックの反映後に判定を比較する。

## 完了判定

- FR-001・006 / SC-001：3環境で追加・削除を手順書から再現し、他環境への影響と固定 URL がないことを確認。
- FR-002〜004 / SC-002：通常・事前確認の8ケースと、下流だけが許可する模擬応答を検証。認証済みの既存画面で読み取りを確認。
- FR-005 / SC-003・004：未設定、空、無効のみ、混在を両環境変数の読込処理で確認。いずれかに差異があれば配布を中止する。

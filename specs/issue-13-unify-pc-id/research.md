# Research & Design Decisions: PCおよびPC利用履歴データアクセス層の識別子統一（pcId）

**Feature**: `specs/issue-13-unify-pc-id` | **Date**: 2026-12-09

## 1. テーブル参照と初期化の不整合修正（`db.py` / `PcRepository`）

- **Decision**:
  - `backend/ecs/src/db.py` の `get_db()` は `dynamodb.Table(os.getenv("PCS_TABLE_NAME", "PCs"))` を返すよう修正する。
  - `PcRepository.__init__(self, table=None)` は `table or get_db()`（辞書添字 `["pcs"]` を廃止）とし、`UsageHistoryRepository.__init__(self, table=None)` もオプショナルな `table` 注入を許可する。
- **Rationale**:
  - 旧コードの `get_db()` は小文字 `'pcs'` テーブルを返し、`PcRepository.__init__` は `get_db()["pcs"]` と添字アクセスしていたため、インスタンス化時点で `TypeError` が発生する状態だった。`UserRepository` と同様に環境変数対応＋モックテーブル注入可能にすることで、後方互換性とテスト容易性を両立できる。
- **Alternatives considered**:
  - `get_db()` を辞書返却 `{"pcs": ...}` に変更：`db.py` の docstring（「DynamoDBのPCsテーブルを返す」）と矛盾するため不採用。

## 2. Pydantic v2 キャメルケース永続化と `ownerName` 除外

- **Decision**:
  - `PcRepository.create_pc`: `pc.model_dump(by_alias=True, exclude_none=True, exclude={"owner_name"})` で `put_item` する。
  - `UsageHistoryRepository.create_record`: `record.model_dump(by_alias=True, exclude_none=True)` で `put_item` する。
- **Rationale**:
  - 旧 `dict()` メソッドは Pydantic v2 で非推奨かつ `by_alias=True` が無いため snake_case（`pc_id`, `owner_id`, `user_id`）で出力されていた。
  - `docs/ubiquitous-language.md` の定義により、`ownerName` は DB に保存せず API 応答時に都度解決する属性であるため、永続化時に `owner_name` を除外する必要がある。
- **Alternatives considered**:
  - `by_alias=True` のみ指定：`None` フィールドや `ownerName` が不要に永続化されるため不採用。

## 3. `PcRepository` のキー条件・更新式の正規化

- **Decision**:
  - `models/pc.py` に不足していた `from boto3.dynamodb.conditions import Key` を追加する。
  - `get_pc_by_id` / `delete_pc` のキーを `Key={"pcId": pc_id}`、`get_pcs_by_owner_id` の条件を `Key("ownerId").eq(owner_id)` に統一する。
  - `update_pc(self, pc_id: str, update_data: dict)` は `Key={"pcId": pc_id}` を使用し、渡された更新項目（snake_case キーが渡された場合は `to_camel` で camelCase に正規化、主キー `pcId` と非保存項目 `ownerName` は除外）および `updatedAt` をトップレベル属性の `SET` 式で更新する。
- **Rationale**:
  - 旧 `update_pc` は `SET #data = :val` という実テーブルに存在しないネスト構造へ書き込んでおり、`Pc(**response["Attributes"])` とも整合していなかったため、トップレベル camelCase スキーマに合わせる。
- **Alternatives considered**:
  - `Key` のみ `pcId` に変えて `SET #data = :val` を放置：更新結果が `Pc` スキーマと不整合のまま残るため不採用。

## 4. DynamoDB GSI 未作成箇所と後続 Issue（#43）との境界維持

- **Decision**:
  - インフラ定義（`infrastructure/stacks/database_stack.py`）は変更しない（GSI 追加は行わない）。
  - `UsageHistoryRepository` は `get_by_pc_id` の `pcId = :pcId`、`get_by_user_id` の `userId = :userId`、および `create_record` の camelCase 出力への識別子統一のみ行い、モデル構造や取得方式（Scan vs GSI）の本格改修は Issue #43 に委ねる。
- **Rationale**:
  - Issue #43 で `PCUsageHistories` の実スキーマ整合と取得方式（Scan + Filter または GSI 追加）を設計する方針が明記されているため、本 Issue でインフラやモデル定義を先回り変更するとスコープ逸脱・コンフリクトの原因となる。
- **Alternatives considered**:
  - CDK で `ownerId-index` / `pcId` GSI を追加：コスト・インフラ変更を伴い、ピンポイント修正の方針に反するため不採用。

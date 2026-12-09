# Implementation Plan: PCおよびPC利用履歴データアクセス層の識別子統一（pcId）

**Branch**: `issue-13-unify-pc-id` | **Date**: 2026-12-09 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/issue-13-unify-pc-id/spec.md`

## Summary

Issue #13（「DynamoDBのPC識別子を`pcId`へ統一する」）の残存対応として、未修正のまま残っている `backend/ecs/src/db.py`、`backend/ecs/src/models/pc.py`（`PcRepository`）、および `backend/ecs/src/models/usage_history.py`（`UsageHistoryRepository`）のテーブル名・キー識別子・永続化属性名を正規のキャメルケース（`PCs`, `pcId`, `ownerId`, `userId`）へピンポイントで統一し、単体テストを追加する。
未実装の後続機能（Issue #42 / #43 等）への影響を避けるため既存クラス・関数の削除やインフラ変更は一切行わず、不要コードの削除は各機能実装完了後に別 Issue で実施する。

## Technical Context

**Language/Version**: Python 3.11+ (FastAPI / Pydantic v2)
**Primary Dependencies**: boto3 (DynamoDB `Table` / `Key`), Pydantic v2 (`BaseApiModel`, `to_camel`)
**Storage**: Amazon DynamoDB（既存テーブル `PCs`, `PCUsageHistories` のスキーマ定義に準拠。インフラ変更・データ移行なし）
**Testing**: pytest（`backend/ecs/tests/`）
**Target Platform**: Amazon ECS (Fargate) バックエンドコンテナ
**Project Type**: web-application（本 Issue の変更対象は `backend/ecs/` のデータアクセス層のみ）
**Performance Goals**: N/A（稼働中 API の実行経路に変更なし）
**Constraints**:
- 稼働中 API（`main.py`, `pc_service.py` のトランザクション関数）、フロントエンド、および CDK スタック（`database_stack.py`）には一切変更を加えない
- 既存クラス・メソッドの削除は行わない（後続機能実装後に別 Issue で整理）
- `ownerName` は DB に永続化しないユビキタス言語ルールを遵守する
**Scale/Scope**: 既存バックエンドファイル 3 件のピンポイント修正 ＋ 単体テストファイル 1 件の新規追加

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| 原則 | 適合性（Phase 0 前） | 適合性（Phase 1 設計後） | 確認内容 |
| :--- | :--- | :--- | :--- |
| **Layer 1: 日本語出力** | PASS | PASS | 仕様・計画・契約・テスト説明をすべて日本語で記述 |
| **Layer 1: No Hallucination** | PASS | PASS | `infrastructure/stacks/database_stack.py` および実稼働コードのスキーマ（`PCs.pcId` 等）を一次ソースとして確認・反映 |
| **Layer 1: Security First** | PASS | PASS | 認証・機密情報の変更なし。テストはモックのみ使用 |
| **Layer 2: Mission & Core Value** | PASS | PASS | インフラ変更なしで追加コストゼロ |
| **Layer 3: Hybrid Responsibility & Cost-Awareness** | PASS | PASS | ECS 既存構成のまま変更なし |
| **Layer 3: Clean Code & Naming Convention** | PASS | PASS | Python 内部 `snake_case`・DB/API 境界 `camelCase`、テストファイル `snake_case` を遵守 |
| **Layer 3: Ubiquitous Language** | PASS | PASS | `docs/ubiquitous-language.md`（`pcId`, `ownerId`, `ownerName` DB非保存ルール）に準拠 |
| **Layer 4: Feature-based Documentation** | PASS | PASS | `issue-13-unify-pc-id` ブランチ・`specs/issue-13-unify-pc-id/` で完結管理 |
| **Layer 4: Strict Scope Boundaries** | PASS | PASS | 変更対象を `db.py` / `models/pc.py` / `models/usage_history.py` と新規テストのみに厳格制限 |

**Gate Result**: ALL PASS（違反なし）

## Project Structure

### Documentation (this feature)

```text
specs/issue-13-unify-pc-id/
├── spec.md                           # 機能仕様書
├── plan.md                           # 本ファイル（実装計画）
├── research.md                       # Phase 0: 技術調査・考慮事項の決定
├── data-model.md                     # Phase 1: 境界変換ルールとキー定義
├── quickstart.md                     # Phase 1: 検証手順ガイド
├── contracts/
│   └── repository-contract.md        # Phase 1: 内部リポジトリ契約（外部API変更なし）
├── checklists/
│   └── requirements.md               # 仕様品質チェックリスト
└── tasks.md                          # Phase 2: /speckit-tasks で生成（本コマンドでは未作成）
```

### Source Code (repository root)

本 Issue で変更・新規作成するファイルは以下の 4 ファイルのみに限定する。

```text
backend/ecs/
├── src/
│   ├── db.py                                    # [変更] get_db() のテーブル名を環境変数 PCS_TABLE_NAME（既定 "PCs"）へ統一
│   └── models/
│       ├── pc.py                                # [変更] PcRepository の pcId/ownerId キー統一、Key import、camelCase 永続化（ownerName 除外）
│       └── usage_history.py                     # [変更] UsageHistoryRepository の pcId/userId 識別子統一、camelCase 永続化
└── tests/
    └── test_repository_key_unification.py       # [新規] PcRepository / UsageHistoryRepository / get_db のキー統一単体テスト
```

**Structure Decision**: 既存の `backend/ecs/` 構成を維持し、稼働中エンドポイント（`main.py`）やトランザクションサービス（`pc_service.py`）、フロントエンド、CDK インフラには一切手を触れない最小差分構成とする。

## Complexity Tracking

Constitution Check に違反はないため、該当項目なし。

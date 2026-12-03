# Implementation Plan: PC詳細画面からのPC基本情報・スペック情報編集機能

**Branch**: `issue-41-edit-pc-info` | **Date**: 2026-12-02 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/issue-41-edit-pc-info/spec.md`

## Summary

PC詳細画面（`/pcs/[pcId]`）から編集権限を持つユーザー（管理者、または「利用中」PCのオーナー）が登録済み PC の基本情報（PC名）およびスペック情報（OS、CPU、メモリ、ストレージ、モデル、シリアル番号、メーカー、GPU）を修正・上書き更新できる機能を追加する。
バックエンド（ECS FastAPI）に冪等性・認可制御・必須7項目バリデーション付きの `PATCH /api/pcs/{pc_id}` を実装し、フロントエンド（Next.js）には専用編集ページ `/pcs/[pcId]/edit` と詳細画面からの導線ボタンを追加する。編集ページでは手動編集に加え、PowerShell 出力の貼り付けによる AI スペック再抽出（シリアル番号は外部 AI へ送信せず画面側で直接読み取り）をサポートする。

## Technical Context

**Language/Version**: TypeScript 6.0 (Next.js 16.2 / React 19.2), Python 3.11+ (FastAPI / Pydantic)
**Primary Dependencies**: Next.js (App Router), NextAuth.js, Tailwind CSS, FastAPI, boto3 (DynamoDB), Gemini API（既存 `POST /api/pcs/parse-specs` を再利用）
**Storage**: Amazon DynamoDB（既存テーブル `PCs`, `Users`, `PCUsageHistories`, `SystemActivity` を使用。新規テーブル・新規カラム追加なし）
**Testing**: pytest（`backend/ecs/tests/`）、`npm run build`（フロントエンド型・ビルド検証）
**Target Platform**: PC Web ブラウザ（Windows 11 環境での PowerShell コマンド実行を想定）＋ AWS Lambda プロキシ / Amazon ECS (Fargate)
**Project Type**: web-application（Next.js フロントエンド + FastAPI バックエンド）
**Performance Goals**: 通常の更新・詳細取得は ECS 稼働時に即時応答（1〜2秒以内）、コールドスタート時は既存の自動リトライ機構（最大180秒、待機UI表示）で透過的に完了
**Constraints**:
- 既存インフラ構成（Lambda プロキシ＋ECS 自動停止、ALB なし）を変更せずコスト増を発生させない
- Issue #36（シリアル番号登録）や Issue #42/#43（再割り当て・履歴閲覧）との並行開発コンフリクトを最小化するため、変更対象ファイルを厳格に限定する（`register/page.tsx` は変更しない）
- 固有識別子（`BiosSerialNumber`）を外部 AI（Gemini API）へ送信しない既存セキュリティ要件を維持する
**Scale/Scope**: 社内PC管理台帳（数十〜数百台規模）、新規APIエンドポイント1件・新規画面1ページ・既存詳細画面への導線追加

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| 原則 | 適合性（Phase 0 前） | 適合性（Phase 1 設計後） | 確認内容 |
| :--- | :--- | :--- | :--- |
| **Layer 1: 日本語出力** | PASS | PASS | 仕様書・計画書・契約・UI文言・エラーメッセージをすべて日本語で統一 |
| **Layer 1: No Hallucination** | PASS | PASS | 既存 `PCs` / `Users` / `SystemActivity` スキーマおよび実コードを確認し、`specs/issue-41-edit-pc-info/data-model.md`・`contracts/pc-update-api.md` に一次ソースとして明文化 |
| **Layer 1: Security First** | PASS | PASS | 認証は既存 `Authorization: Bearer` + `get_request_principal` を使用。シリアル番号は外部 AI へ送信せず画面側で直接抽出。機密キー・実データなし |
| **Layer 2: Mission & Core Value** | PASS | PASS | AI スペック再抽出上書きにより手入力負担を削減しつつ、既存 ECS 稼働枠内で追加コストゼロ |
| **Layer 3: Hybrid Responsibility & Cost-Awareness** | PASS | PASS | DB 更新トランザクションを既存 ECS FastAPI へ配置し、Lambda プロキシ・自動停止・冪等機構をそのまま活用 |
| **Layer 3: Clean Code & Naming Convention** | PASS | PASS | Next.js 予約名 `page.tsx`、Python `snake_case`（`test_pc_update_api.py` 等）、既存 `kebab-case`（`pc-api.ts`）を遵守 |
| **Layer 3: Ubiquitous Language** | PASS | PASS | `docs/ubiquitous-language.md` の用語に準拠し、新たに追加された「PC情報更新ログ（`PC Info Update Log` / `reason = "info_updated"`）」を実装前に同ドキュメントへ追記済み |
| **Layer 4: Feature-based Documentation** | PASS | PASS | `issue-41-edit-pc-info` ブランチ・`specs/issue-41-edit-pc-info/` 内でドキュメントを完結管理 |
| **Layer 4: Strict Scope Boundaries** | PASS | PASS | 変更対象を必要最小限に限定。`register/page.tsx` や他画面への無関係なリファクタリングを一切行わない |

**Gate Result**: ALL PASS（違反なし）

## Project Structure

### Documentation (this feature)

```text
specs/issue-41-edit-pc-info/
├── spec.md                       # 機能仕様書
├── plan.md                       # 本ファイル（実装計画）
├── research.md                   # Phase 0: 設計調査・意思決定
├── data-model.md                 # Phase 1: データモデル・バリデーション定義
├── quickstart.md                 # Phase 1: 検証手順ガイド
├── contracts/
│   └── pc-update-api.md          # Phase 1: PATCH /api/pcs/{pc_id} および画面契約
├── checklists/
│   └── requirements.md           # 仕様品質チェックリスト
└── tasks.md                      # Phase 2: /speckit-tasks で生成（本コマンドでは未作成）
```

### Source Code (repository root)

本 Issue で新規作成・変更するファイルは以下の通り限定する。

```text
docs/
└── ubiquitous-language.md                   # [変更] PC情報更新ログ（PC Info Update Log / reason="info_updated"）の定義追記

backend/ecs/
├── src/
│   ├── main.py                              # [変更] PATCH /api/pcs/{pc_id} エンドポイント追加
│   ├── models/
│   │   └── pc.py                            # [変更] PcUpdateRequest モデル追加
│   └── services/
│       └── pc_service.py                    # [変更] update_pc_info_transaction 関数追加
└── tests/
    ├── test_state_changing_route_inventory.py  # [変更] PATCH /api/pcs/{pc_id} を冪等ルートへ追加
    └── test_pc_update_api.py                   # [新規] 認可・バリデーション・更新・冪等性の単体テスト

frontend/src/
├── lib/
│   └── spec-terminal-command.ts             # [新規] PowerShell スペック取得コマンド定数（#36/#39 後に共通化予定）
├── services/
│   └── pc-api.ts                            # [変更] PcUpdatePayload 型・updatePC 関数追加
└── app/pcs/[pcId]/
    ├── page.tsx                             # [変更] 編集権限判定（canEdit）と「編集」ボタン導線のみ追加
    └── edit/
        └── page.tsx                         # [新規] PC基本情報・スペック情報編集ページ（手動編集 + AI再抽出）
```

**Structure Decision**: 既存の Web アプリケーション構成（`backend/ecs/` + `frontend/`）をそのまま踏襲する。詳細画面（`frontend/src/app/pcs/[pcId]/page.tsx`）の変更をボタン導線の追加のみに留め、編集フォーム本体を `/pcs/[pcId]/edit/page.tsx` として独立させることで、並行開発中の Issue #42/#43 とのコンフリクトを回避する。また、Issue #36/#39 と競合しうる `frontend/src/app/pcs/register/page.tsx` には一切触れない。

## Complexity Tracking

Constitution Check に違反はないため、該当項目なし。

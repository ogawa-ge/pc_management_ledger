# Implementation Plan: シリアル番号によるPC個体識別と返却・保管PCの突合

**Branch**: `issue-36-serial-number-identification` | **Date**: 2026-12-04 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/issue-36-serial-number-identification/spec.md`

## Summary

物理テプラの代わりに、メーカーのシリアル番号を PC の個体識別キーとして台帳に保存し、シリアル番号から管理番号を特定できるようにする。

- **登録（P1）**: PC 登録画面で、貼り付けた JSON から `BiosSerialNumber` を画面側で直接読み取り、任意項目の「シリアル番号」欄へ自動入力する（外部 AI には送らない）。`POST /api/pcs` で `serialNumber` を受け取り、既存の `PCs.serialNumber` 属性へ保存する。
- **突合（P2）**: PC 一覧画面に「シリアル番号」列と検索欄を追加し、取得済みの全件をクライアント側で絞り込む（大文字小文字を区別せず、前後空白を無視した部分一致）。
- **重複拒否（P3）**: `POST /api/pcs` で冪等性判定の後、全 PC と正規化値で比較し、一致すれば 409（`duplicate_serial_number` + `existingPcId`）で登録を拒否する。

テーブル・インデックス・インフラ（CDK）の変更は行わない。詳細な判断理由は [research.md](./research.md) を参照。

## Technical Context

**Language/Version**: Python 3.11（ECS バックエンド / FastAPI）、TypeScript 6（Next.js 16 / React 19）

**Primary Dependencies**: FastAPI、boto3（DynamoDB）、Next.js、next-auth

**Storage**: Amazon DynamoDB `PCs` テーブル（既存の `serialNumber` 属性を使用。スキーマ追加なし）

**Testing**: pytest（`backend/ecs/tests`）、ruff。フロントエンドはテストランナー未導入のため `npm run build`（型チェック）と quickstart の手動 E2E で検証

**Target Platform**: AWS（ECS Fargate 上の FastAPI、Lambda ルーティングゲート経由）、モダンブラウザ

**Project Type**: Web アプリケーション（frontend + backend）

**Performance Goals**: 一覧画面の検索は入力ごとに即時反映（クライアント側）。重複チェックによる登録処理の追加時間は数百台規模の scan で 1 秒未満

**Constraints**: シリアル番号を外部 AI（Gemini API）へ送らない。新規 AWS リソース・GSI を追加しない（Cost-Awareness）。PC 情報編集画面（Issue #41）・未使用 PC 一覧画面は変更しない（スコープ最小化）

**Scale/Scope**: PC 数百台規模、変更画面 2（登録・一覧）、変更 API 1（`POST /api/pcs`）

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| 原則 | 判定 | 根拠 |
|---|---|---|
| 日本語出力 | ✅ | 全成果物を日本語で作成 |
| スキーマ推測の禁止 | ✅ | `serialNumber` は既存定義（33-fix-pc-list-and-detail の data-model / contracts、Issue #41 contracts、実装の `pc_service.py`）を一次ソースとして参照。新規カラムは追加しない |
| Security First | ✅ | シリアル番号は Gemini へ送らない（画面側読み取り + 既存の送信前除外を維持）。検証はダミー値のみ |
| Hybrid Responsibility | ✅ | 登録・一覧は既存どおり ECS（FastAPI）で処理。Lambda 側の変更なし |
| Cost-Awareness | ✅ | GSI・補助テーブル・新規リソースなし。重複チェックは既存一覧と同じ scan 方式 |
| AI Logic | ✅ | Gemini 抽出ロジックは変更しない。シリアル番号は構造化済みの JSON キーを直接読むだけで、AI 抽出の対象外（セキュリティ要件による） |
| Clean Code / Naming | ✅ | 新規ファイル `frontend/src/lib/bios-serial-number.ts`（kebab-case）、Python テストは snake_case |
| Ubiquitous Language | ✅（要対応） | 実装前に `docs/ubiquitous-language.md` へ「Serial Number（シリアル番号）」を追加する（R-007 / FR-013） |
| Issue 単位のドキュメント管理 | ✅ | `specs/issue-36-serial-number-identification/` 内で完結 |
| 厳格なスコープ制限 | ✅ | 変更は登録画面・一覧画面・`pc-api.ts`・`POST /api/pcs` 関連・用語集に限定。編集画面のインライン処理は共通化しない |

**Post-Design Re-check（Phase 1 完了後）**: 上記すべて維持。違反なし。Complexity Tracking は不要。

## Project Structure

### Documentation (this feature)

```text
specs/issue-36-serial-number-identification/
├── spec.md
├── plan.md                              # このファイル
├── research.md                          # Phase 0
├── data-model.md                        # Phase 1
├── quickstart.md                        # Phase 1
├── contracts/
│   ├── pc-create-api.md                 # POST /api/pcs の差分契約
│   └── pc-list-serial-search-ui.md      # 一覧画面の検索 UI 契約
├── checklists/
│   └── requirements.md
└── tasks.md                             # Phase 2（/speckit-tasks で作成）
```

### Source Code (repository root)

```text
backend/ecs/
├── src/
│   ├── main.py                          # create_pc_endpoint: serial_number の受け渡し、重複チェック、409 応答
│   ├── models/pc.py                     # PcCreateRequest に serial_number を追加
│   └── services/pc_service.py           # 正規化・重複検索ヘルパー（find_pc_id_by_serial_number 等）
└── tests/
    └── test_pc_serial_number_api.py     # 新規: 登録時保存・未設定・重複 409・REPLAY 非誤検知

frontend/src/
├── lib/bios-serial-number.ts            # 新規: extractBiosSerialNumber / toSerialNumberMatchKey / matchesSerialNumber
├── services/pc-api.ts                   # PcSpecs.serialNumber、ApiError.existingPcId
└── app/pcs/
    ├── register/page.tsx                # シリアル番号欄、自動入力、重複エラー表示
    └── page.tsx                         # シリアル番号列、検索欄、0 件表示

docs/ubiquitous-language.md              # 「Serial Number（シリアル番号）」を追加
```

**Structure Decision**: 既存の Web アプリ構成（`backend/ecs` + `frontend`）をそのまま利用する。新規ファイルはフロントエンドのヘルパー 1 つとバックエンドのテスト 1 つのみ。

## 実装上の注意点

- **`structured_specs` の抽出タプル**: `main.py` の `create_pc_endpoint` にある `("pc_name", ..., "gpu")` に `"serial_number"` を追加しないと、`pc_service.py` の `parsed_specs.get("serial_number")` に値が渡らない（Issue #36 コメントの指摘）。前後空白の除去と、空なら渡さない処理もここで行う。
- **重複チェックの位置**: 冪等性の `claim_idempotent_request` → `idempotency_short_circuit` の**後**に置く（成功済み要求の再送が自分自身と重複扱いされるのを防ぐ）。
- **既存テストへの影響**: `test_owner_registration_api.py` の `assert_called_once_with` は位置引数のみを検証しているため、`serialNumber` を送らないケースでは呼び出し内容が変わらないようにする。
- **Issue #39 とのコンフリクト**: `frontend/src/app/pcs/register/page.tsx` は Issue #39（PC 種別選択 UI）でも変更されるため、変更範囲をシリアル番号欄・抽出処理・エラー処理に限定する。
- **登録画面の `initialSpecs`**: `serialNumber` は必須チェック対象（`specFields` の `required`）に含めない。

## Complexity Tracking

憲章違反なし。記載事項なし。

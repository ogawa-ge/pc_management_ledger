# Implementation Plan: PC返却手続き完了後の自動画面遷移および戻る導線の追加

**Branch**: `issue-38-return-navigation` | **Date**: 2026-12-16 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/issue-38-return-navigation/spec.md`

## Summary

PC返却画面（`frontend/src/app/pcs/[pcId]/return/page.tsx`）に対し、既存画面（`register/page.tsx`・`edit/page.tsx`）と Issue #8 で統一された全画面 UI（`globals.css` の `.ledger-*` クラス群）を流用して以下を追加する。

1. 返却処理成功時にフォームを非表示にして完了メッセージ（「返却処理が正常に完了しました。全PC一覧へ移動します。」）を表示し、`useEffect` + `setTimeout`（2,000ms）で `/pcs`（全PC一覧）へ自動遷移する（アンマウント時の `clearTimeout` クリーンアップおよび重複送信ガードを含む）。
2. ヘッダーの `.ledger-actions` に「PC詳細に戻る」（`/pcs/{pcId}`）リンクを追加し、既存の「全PC一覧へ戻る」（`<PcListBackLink />`）と並列配置する。
3. フォーム下部の `.ledger-actions` に「返却を確定する」ボタンと並べて「キャンセル」（`/pcs/{pcId}`）リンクを追加する。

## Technical Context

**Language/Version**: TypeScript 6.0.3 / React 19.2.5 / Next.js 16.2.4（App Router）

**Primary Dependencies**: `next/link`, `next/navigation` (`useParams`, `useRouter`), `next-auth/react` (`useSession`), 既存共通部品（`PcListBackLink`, `ECSLoadingState`, `LedgerFieldError`, `returnPC`）

**Storage**: N/A（バックエンドおよび DynamoDB テーブルへの変更なし）

**Testing**: `npx tsc --noEmit`（TypeScript 型検査）、`npm run build`（Next.js 本番ビルド）、および `quickstart.md` に基づく手動画面検証（フロントエンドにテストランナー未導入のため新規追加は行わない）

**Target Platform**: Web ブラウザ（デスクトップ 1280px・モバイル 360px レスポンシブ対応、AWS Amplify ホスティング）

**Project Type**: Web application（フロントエンド単一ページ改修）

**Performance Goals**: 戻る導線・キャンセル操作は 1 操作で即時遷移、返却成功後は 2 秒後に自動遷移（3 秒以内に完了）、不要なプリフェッチを抑止（`prefetch={false}`）

**Constraints**:
- 変更対象ファイルは `frontend/src/app/pcs/[pcId]/return/page.tsx` のみに限定（厳格なスコープ制限）
- 新規 npm パッケージ・新規 CSS クラス・バックエンド変更は行わない
- 既存の `returnPC()`（冪等キー付き自動再送）と `ECSLoadingState` 連携を壊さない
- 返却日入力欄・PC 状態選択肢見直しは Issue #45 へ切り分け済みのため対象外

**Scale/Scope**: 単一画面（1 ファイル改修、数十行程度の差分）

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| 原則（`.specify/memory/constitution.md`） | Phase 0 前 | Phase 1 設計後 | 確認内容 |
| --- | --- | --- | --- |
| **Layer 1: 日本語出力** | PASS | PASS | 仕様書・計画・設計成果物・画面文言をすべて日本語で記述 |
| **Layer 1: スキーマ推測の禁止** | PASS | PASS | DB・API 変更なし。既存 `returnPC()` 契約のみ再利用 |
| **Layer 1: Security First** | PASS | PASS | 機密情報・実キー不使用。既存認証・権限エラー表示を維持 |
| **Layer 2: Mission & Core Value** | PASS | PASS | 既存インフラコスト増なし（フロントエンド完結） |
| **Layer 3: Architecture Integrity** | PASS | PASS | Lambda/ECS 分担・2 時間自動停止・ALB 回避に影響なし |
| **Layer 3: Code Standard & Naming** | PASS | PASS | 既存 `page.tsx`・`.ledger-*`・`kebab-case` 部品規約を遵守 |
| **Layer 3: Ubiquitous Language** | PASS | PASS | 新規ドメイン用語なし。既存画面表記（「全PC一覧へ戻る」「PC詳細に戻る」「キャンセル」）に統一 |
| **Layer 4: Feature-based Documentation** | PASS | PASS | `issue-38-return-navigation` ブランチおよび `specs/issue-38-return-navigation/` 配下で完結 |
| **Layer 4: Strict Scope Boundaries** | PASS | PASS | 変更対象を `frontend/src/app/pcs/[pcId]/return/page.tsx` のみに限定し、他画面・バックエンド・共通 CSS は無変更 |

違反項目なし（全ゲート PASS）。

## Project Structure

### Documentation (this feature)

```text
specs/issue-38-return-navigation/
├── spec.md                      # 機能仕様書（/speckit-specify 出力）
├── plan.md                      # 本ファイル（/speckit-plan 出力）
├── research.md                  # Phase 0 設計調査（/speckit-plan 出力）
├── data-model.md                # Phase 1 画面状態モデル（/speckit-plan 出力）
├── quickstart.md                # Phase 1 検証手順書（/speckit-plan 出力）
├── checklists/
│   └── requirements.md          # 仕様品質チェックリスト
├── contracts/
│   └── ui-navigation.md         # Phase 1 UI・ナビゲーション契約
└── tasks.md                     # Phase 2 実装タスク（/speckit-tasks で作成予定）
```

### Source Code (repository root)

```text
frontend/
└── src/
    ├── app/
    │   ├── globals.css                      # 参照のみ（Issue #8 共通 .ledger-* スタイル）
    │   └── pcs/
    │       ├── register/page.tsx            # 参考実装（2秒後 /pcs 自動遷移）
    │       └── [pcId]/
    │           ├── edit/page.tsx            # 参考実装（ヘッダー2リンク・キャンセル・pcId正規化）
    │           └── return/
    │               └── page.tsx             # 【唯一の変更対象】
    ├── components/
    │   ├── pc-list-back-link.tsx            # 既存再利用（全PC一覧へ戻る）
    │   ├── ecs-loading-state.tsx            # 既存再利用（ECS起動待機表示）
    │   └── ledger-field-error.tsx           # 既存再利用（入力バリデーション表示）
    └── services/
        └── pc-api.ts                        # 既存再利用（returnPC・ApiError）
```

**Structure Decision**: 既存の Next.js App Router 構成と Issue #8 統一スタイル（`globals.css`）をそのまま利用し、ソースコード変更は `frontend/src/app/pcs/[pcId]/return/page.tsx` の 1 ファイルに厳格に限定する。

## Complexity Tracking

Constitution Check に対する違反はないため、例外記録は不要。

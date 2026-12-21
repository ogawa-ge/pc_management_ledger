# Implementation Plan: 未使用PC一覧画面の認証ガード・再試行・表記統一

**Branch**: `issue-40-fix-unused-pcs` | **Date**: 2026-12-18 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/issue-40-fix-unused-pcs/spec.md`

## Summary

Issue #40 に関し、現在の `main` で既に実装済みの ECS 起動待機・自動リトライ（`usePcList('Unused')` + `ECSLoadingState`）および「全PC一覧へ戻る」導線（`<PcListBackLink />`）を維持したまま、未対応として残っている以下の 4 点をフロントエンドの最小変更で仕上げる。

1. `frontend/src/app/pcs/unused/page.tsx` への認証ガード（`useSession` / `useRouter` による未ログイン時 `/login` リダイレクト、`status === 'loading'` 表示、`usePcList('Unused', status === 'authenticated')` による未認証時 API 呼び出し抑止）
2. `<PcListState allowRetry ... />` の有効化および `frontend/src/components/pc-list-state.tsx` のエラー案内文言（「時間をおいて再試行してください。」）統一
3. `getPcTypeDisplay` / `formatSpecValue` の適用による PC種別・スペック項目の表記統一
4. 登録日（`createdAt`）の不正・空値に対する `-` フォールバック追加

## Technical Context

**Language/Version**: TypeScript 6.0 / React 19.2 / Next.js 16.2（App Router, Client Component）

**Primary Dependencies**: `next` (`^16.2.4`), `next-auth` (`^4.24.14`), `react` (`^19.2.5`)

**Storage**: N/A（フロントエンド画面制御のみ。バックエンド・DynamoDB 変更なし）

**Testing**: `npx tsc --noEmit`（型チェック）、`npm run build`（Next.js プロダクションビルド）、および [quickstart.md](quickstart.md) に基づくブラウザ手動検証（フロントエンド単体テスト基盤は未導入のため、既存プロジェクト構成に準拠）

**Target Platform**: Web ブラウザ（社内 PC 管理台帳 Next.js フロントエンド）

**Project Type**: Web application（`frontend/` のみ対象）

**Performance Goals**: 未認証時の無駄な API リクエスト 0 件、再試行ボタン押下時にページリロードなしで即座に再取得開始

**Constraints**: 変更対象を `frontend/src/app/pcs/unused/page.tsx` と `frontend/src/components/pc-list-state.tsx`（1行のみ）の 2 ファイルに限定し、Issue #8 の UI 契約（10列構成・戻るリンク・共通スタイル）および他画面（`/pcs`, `/pcs/[pcId]`）を破壊しないこと

**Scale/Scope**: フロントエンド 2 ファイルの局所修正（追加コンポーネント・新規依存パッケージなし）

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **Layer 1（日本語出力）**: PASS — すべての仕様・設計・UI メッセージを日本語で記載。
- **Layer 1（スキーマ推測の禁止）**: PASS — `frontend/src/types/pc.ts` および既存コンポーネント実装を一次ソースとして確認済み。DB/API 変更なし。
- **Layer 1（Security First）**: PASS — 未認証アクセスを `/login` へリダイレクトし、認証前 API 呼び出しを抑止。機密情報・実データの埋め込みなし。
- **Layer 2 / 3（Hybrid Responsibility / Cost-Awareness）**: PASS — 既存の ECS コールドスタート自動待機・リトライ機構（`usePcList` / `ECSLoadingState`）をそのまま維持。
- **Layer 3（Clean Code / Naming Convention / Ubiquitous Language）**: PASS — 既存のファイル名・共通ユーティリティ（`getPcTypeDisplay`, `formatSpecValue`）および `docs/ubiquitous-language.md` の用語をそのまま使用。新規用語追加なし。
- **Layer 4（Issue 単位管理・厳格なスコープ制限）**: PASS — ブランチ `issue-40-fix-unused-pcs` および `specs/issue-40-fix-unused-pcs/` で閉じて管理。変更ファイルは `unused/page.tsx` と `pc-list-state.tsx`（1行）に厳格限定。

**Post-Design Re-check (Phase 1 完了後)**: すべてのゲートに違反なし（PASS）。

## Project Structure

### Documentation (this feature)

```text
specs/issue-40-fix-unused-pcs/
├── spec.md                    # 機能仕様書
├── plan.md                    # 本ファイル（実装計画）
├── research.md                # Phase 0 調査・判断記録
├── data-model.md              # Phase 1 エンティティ表示変換・状態遷移
├── quickstart.md              # Phase 1 検証手順ガイド
├── contracts/
│   └── ui-unused-pcs.md       # Phase 1 UI 振る舞い契約
├── checklists/
│   └── requirements.md        # 仕様品質チェックリスト
└── tasks.md                   # Phase 2 出力（/speckit-tasks で生成）
```

### Source Code (repository root)

```text
frontend/
└── src/
    ├── app/
    │   └── pcs/
    │       └── unused/
    │           └── page.tsx           # [変更] 認証ガード・allowRetry・表記統一・日付フォールバック
    ├── components/
    │   ├── pc-list-state.tsx          # [変更] 未使用PC一覧エラー時の retryHint 文言統一（1行）
    │   ├── pc-list-back-link.tsx      # [既存維持] 「全PC一覧へ戻る」リンク
    │   └── ecs-loading-state.tsx      # [既存維持] ECS起動待機表示
    ├── lib/
    │   └── utils.ts                   # [既存再利用] getPcTypeDisplay / formatSpecValue
    └── types/
        └── pc.ts                      # [既存参照] PC 型定義
```

**Structure Decision**: 既存の Next.js App Router 構成（`frontend/src/`）をそのまま使用し、新規ファイルやバックエンド変更は発生させない。変更対象は `frontend/src/app/pcs/unused/page.tsx` および `frontend/src/components/pc-list-state.tsx` のみとする。

## Complexity Tracking

Constitution Check 違反がないため該当なし。


# Data Model: 未使用PC一覧画面の認証ガード・再試行・表記統一

**Feature**: `issue-40-fix-unused-pcs` | **Date**: 2026-12-18

本機能ではデータベーススキーマやバックエンド API の変更を行わず、既存のフロントエンド型（`frontend/src/types/pc.ts`）およびセッション状態（`next-auth/react`）の表示・状態遷移のみを扱う。

## 1. エンティティと表示変換ルール

### PC（`frontend/src/types/pc.ts` の `PC` インターフェース）

未使用PC一覧画面（`/pcs/unused`）では `status === 'Unused'` でフィルタリングされた `PC[]` を 10 列のテーブルとして表示する。

| 列見出し | 参照フィールド | 型（既存定義） | 表示変換ルール |
| --- | --- | --- | --- |
| 管理番号 | `pcId` | `string` | そのまま表示（行見出し `<th scope="row">`） |
| タイプ | `type` | `string` | `getPcTypeDisplay(pc.type)`: `Notebook`/`N` → `ノートパソコン`、`Desktop`/`D` → `デスクトップパソコン`、その他未設定・空文字・`Unknown` → `-` |
| メーカー | `manufacturer` | `string \| null \| undefined` | `formatSpecValue(pc.manufacturer)`: 未設定・空文字・`Unknown`（大文字小文字不問）→ `-` |
| モデル | `model` | `string \| null \| undefined` | `formatSpecValue(pc.model)` |
| CPU | `cpu` | `string \| null \| undefined` | `formatSpecValue(pc.cpu)` |
| メモリ | `memory` | `string \| null \| undefined` | `formatSpecValue(pc.memory)` |
| ストレージ | `storage` | `string \| null \| undefined` | `formatSpecValue(pc.storage)` |
| OS | `os` | `string \| null \| undefined` | `formatSpecValue(pc.os)` |
| 登録日 | `createdAt` | `string` | 有効な日時文字列は `toLocaleDateString('ja-JP')`、空文字・未設定・解釈不能（`NaN`）は `-` |
| 操作 | `pcId` | `string` | `/pcs/${pc.pcId}` への「詳細」リンク（`prefetch={false}`） |

## 2. 画面状態遷移

### 認証状態（`useSession().status`）とデータ取得（`usePcList`）の連携

```text
[初期表示]
  ├── status === 'loading'
  │     ├── API呼び出し: 抑止（enabled = false）
  │     └── 画面表示: ヘッダー + 戻る導線 + 「ログイン状態を確認しています。」
  │
  ├── status === 'unauthenticated'
  │     ├── API呼び出し: 抑止（enabled = false）
  │     ├── 副作用: router.push('/login')
  │     └── 画面表示: null（描画抑止）
  │
  └── status === 'authenticated'
        ├── API呼び出し: 実行（enabled = true → getPCs('Unused', { onRetryStateChange })）
        └── PcListState による状態表示:
              ├── loading（ECS起動待機中）: ECSLoadingState (inline)
              ├── loading（通常読込中）: 「未使用PC一覧を読み込んでいます。」
              ├── success（0件）: 「未使用のPCはありません。」
              ├── success（1件以上）: 10列テーブル（表記統一済み）
              └── error（取得失敗 / タイムアウト / 401・403）:
                    エラーメッセージ（「時間をおいて再試行してください。」等）+ 「再試行」ボタン
                    └── 「再試行」押下 → fetchPcs() 再実行 → loading へ遷移
```

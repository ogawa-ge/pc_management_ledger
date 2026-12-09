# Data Model: シリアル番号によるPC個体識別と返却・保管PCの突合

**Feature**: [spec.md](./spec.md) | **Date**: 2026-12-04

## 前提（一次ソース）

- `PCs` テーブルの基本定義: [specs/001-pc-management/data-model.md](../001-pc-management/data-model.md)
- `serialNumber` 属性の定義と API レスポンスへの露出: [specs/33-fix-pc-list-and-detail/data-model.md](../33-fix-pc-list-and-detail/data-model.md)、[specs/33-fix-pc-list-and-detail/contracts/api.md](../33-fix-pc-list-and-detail/contracts/api.md)
- 編集時の `serialNumber`（必須）: [specs/issue-41-edit-pc-info/contracts/pc-update-api.md](../issue-41-edit-pc-info/contracts/pc-update-api.md)

本機能では**テーブル・インデックス・カラムの追加は行わない**。既存の `PCs.serialNumber` 属性を、登録時にも書き込むようにする。

## Entity: PC（DynamoDB Table: `PCs`）— 本機能に関係する属性のみ

| Field | Type | 本機能での扱い |
|---|---|---|
| `pcId` | String (PK) | 重複時に `existingPcId` として返す管理番号 |
| `status` | String | 重複チェック・検索は全ステータス（`InUse` / `Unused` / `PendingDisposal` / `Disposed`）が対象 |
| `serialNumber` | String（任意） | **登録時に保存するよう変更**。前後空白を除去した値を表記そのままで保存。空の場合は属性を保存しない（未設定） |

### バリデーション・ルール

| ルール | 内容 | 対応要件 |
|---|---|---|
| V-001 | 登録時の `serialNumber` は任意。未指定・`null`・空白のみはいずれも「未設定」として扱う | FR-005 |
| V-002 | 保存値は前後空白を除去した値（大文字小文字は保持） | FR-006 |
| V-003 | 比較用の正規化値 = 前後空白除去 + 大文字化（DB には保存しない） | FR-009, FR-012 |
| V-004 | 登録時、正規化値が既存 PC（全ステータス）の正規化値と一致する場合は登録を拒否 | FR-012 |
| V-005 | 未設定のシリアル番号は重複チェック対象外（未設定同士は重複とみなさない） | FR-012a |

### 既存データとの関係

- 本機能導入前に登録された PC は `serialNumber` を持たない場合がある。これらは検索にヒットせず、重複チェックでも比較対象外となる（V-005）。
- 既存 PC へのシリアル番号付与は PC 情報編集機能（Issue #41）で行う。編集時の重複チェックは本 Issue の対象外。

## 画面側の値オブジェクト（フロントエンドのみ、永続化しない）

### BIOS シリアル番号の読み取り結果

| 入力 | 出力 |
|---|---|
| 貼り付け JSON の `BiosSerialNumber`（文字列） | 前後空白を除去した値。ただし無効値（[research.md R-002](./research.md#r-002-bios-のメーカー既定値無効なシリアル番号の判定)）・空・文字列以外は `null` |

### 一覧画面の検索条件

| 項目 | 内容 |
|---|---|
| `serialNumberQuery` | 検索欄の入力値（state）。正規化後に空なら絞り込みなし（全件表示） |
| 判定 | `pc.serialNumber` の比較用キー（前後空白除去 + 大文字化）が、`serialNumberQuery` の比較用キーを部分文字列として含む |

## 状態遷移

PC のステータス遷移に変更はない（[specs/001-pc-management/data-model.md](../001-pc-management/data-model.md) の State Transitions のとおり）。

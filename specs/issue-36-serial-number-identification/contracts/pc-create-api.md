# Contract: PC登録 API（シリアル番号対応）

**Feature**: [spec.md](../spec.md) | **Date**: 2026-12-04

既存の `POST /api/pcs`（[specs/001-pc-management/contracts/api.md](../../001-pc-management/contracts/api.md)、[specs/007-fix-pc-registration](../../007-fix-pc-registration/)）に対する**差分のみ**を定義する。認証・認可（管理者の代理登録、一般ユーザーの自己登録）、`Idempotency-Key` ヘッダー、ECS 起動待ち（503 `starting`）・処理中（409 `processing`）の挙動は変更しない。

## Request

`POST /api/pcs`

### Body（追加フィールド）

| Field | Type | Required | 説明 |
|---|---|---|---|
| `serialNumber` | string \| null | 任意 | PC のシリアル番号。前後空白を除去して保存する。省略・`null`・空白のみは未設定扱い |

```json
{
  "ownerId": "user-001",
  "pcType": "N",
  "pcName": "DESKTOP-ABC123",
  "os": "Windows 11 Pro",
  "cpu": "Intel(R) Core(TM) i5-1235U",
  "memory": "16.0",
  "storage": "512.0",
  "manufacturer": "LENOVO",
  "model": "21AH",
  "gpu": "Intel(R) Iris(R) Xe Graphics",
  "serialNumber": " PF4ABCD1 "
}
```

→ `PCs.serialNumber` には `"PF4ABCD1"` が保存される。

### 処理順序

1. 既存: 認可チェック（403）、オーナー存在確認（404 / 503）
2. 既存: 冪等性 claim と short-circuit（`processing` / `idempotency_conflict` / 成功応答の `REPLAY`）
3. **追加**: `serialNumber` が設定されている場合、`PCs` 全件（全ステータス）と正規化値（前後空白除去 + 大文字化）で比較し、一致があれば 409 を返して書き込まない
4. 既存: トランザクション書き込み（`PCs` Put + `PCUsageHistories` Put + 冪等性成功更新）。`PCs` の Item に `serialNumber` を含める

## Responses

### 200 OK（変更なし）

```json
{ "pcId": "N-006", "status": "success" }
```

### 409 Conflict — シリアル番号重複（追加）

```json
{
  "detail": "duplicate_serial_number",
  "existingPcId": "N-005"
}
```

- `status` フィールドを含まないため、フロントエンドの自動再試行（`status: "processing"` のみ対象）の対象外となる。
- PC・利用履歴は一切書き込まれず、新しい管理番号は採番されない。
- 一致する既存 PC が複数ある場合（過去データ）、`existingPcId` には管理番号の昇順で最初の 1 件を返す。

### その他（変更なし）

400（Idempotency-Key 不正）、401、403、404、409（`processing` / `idempotency_conflict`）、500、503 は既存契約のとおり。

## Frontend Client 契約（`frontend/src/services/pc-api.ts`）

| 対象 | 変更 |
|---|---|
| `PcSpecs` | `serialNumber?: string \| null` を追加（`registerPC` の送信ペイロードに含まれる） |
| `ApiError` | 任意プロパティ `existingPcId?: string` を追加。`throwApiError` で応答本文の `existingPcId`（文字列の場合のみ）を設定する |

## 登録画面の表示契約（`frontend/src/app/pcs/register/page.tsx`）

| 状況 | 表示・挙動 |
|---|---|
| 抽出実行時、貼り付け JSON に有効な `BiosSerialNumber` がある | 「シリアル番号」欄に自動入力（Gemini 抽出の成否に関わらず） |
| `BiosSerialNumber` が無い・空・無効値 | 「シリアル番号」欄は変更せず、シリアル番号欄の下に案内「シリアル番号を自動取得できませんでした。PC本体の底面ラベル等を確認して入力してください。」を表示する（再抽出で有効な値を得た場合、または欄を編集した場合は消す） |
| 「シリアル番号」欄 | 任意項目（`*` なし）。補足文「PC本体の底面ラベル等に記載された製造番号です。自動で取得できない場合は手入力してください。」 |
| 409 `duplicate_serial_number` | `role="alert"` で「このシリアル番号は既に管理番号 {existingPcId} のPCとして登録されています。シリアル番号を確認してください。」を表示し、シリアル番号欄にフィールドエラーを付与。入力内容は保持 |

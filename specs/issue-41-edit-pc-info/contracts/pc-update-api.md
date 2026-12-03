# API Contract: PC基本情報・スペック情報更新 API

**Feature**: `specs/issue-41-edit-pc-info` | **Date**: 2026-12-02

## 1. `PATCH /api/pcs/{pc_id}`

登録済み PC の基本情報（PC名）およびスペック情報（8項目）を更新する。

### リクエスト

- **Method**: `PATCH`
- **Path**: `/api/pcs/{pc_id}`
- **Headers**:
  - `Authorization: Bearer <userId>`（必須。`get_request_principal` で検証）
  - `Idempotency-Key: <UUID>`（必須。`claim_idempotent_request` で検証）
  - `Content-Type: application/json`
- **Body (JSON)**:

```json
{
  "pcName": "DESKTOP-DEV01",
  "os": "Microsoft Windows 11 Pro",
  "cpu": "Intel Core i7-13700H",
  "memory": "32.0",
  "storage": "512.0",
  "model": "ThinkPad X1 Carbon Gen 11",
  "serialNumber": "PF4ABCD1",
  "manufacturer": "LENOVO",
  "gpu": "Intel Iris Xe Graphics"
}
```

- **バリデーションルール**:
  - 必須 7 項目（`pcName`, `os`, `cpu`, `memory`, `storage`, `model`, `serialNumber`）は前後空白除去後に 1 文字以上であること。
  - 任意 2 項目（`manufacturer`, `gpu`）は未指定・`null`・空白のみの場合、DynamoDB 上の属性を削除（未設定化）する。

### 認可ルール

1. 未認証 / 無効な `Authorization` ヘッダー → `401 Unauthorized`
2. 対象 `pc_id` が存在しない → `404 Not Found`
3. 呼び出しユーザーのロールが `Admin` 以外の場合:
   - `pc.ownerId != principal.user_id` または `pc.status != "InUse"` → `403 Forbidden`
4. 呼び出しユーザーのロールが `Admin` の場合:
   - オーナーおよびステータスに関わらず許可。

### レスポンス

#### `200 OK`（更新成功／同一 `Idempotency-Key` かつ同一内容の再送リプレイ）

- 変更内容の有無に関わらず正常完了とし、`PCs.updatedAt` を更新のうえ `PCUsageHistories` へ操作ログ（`reason: "info_updated"`）を同一トランザクションで記録する。
- 更新後の `Pc` オブジェクト（`ownerName` 解決済み、`updatedAt` 更新済み）を返す。

```json
{
  "pcId": "N-001",
  "ownerId": "user-123",
  "ownerName": "山田 太郎",
  "type": "Notebook",
  "status": "InUse",
  "pcName": "DESKTOP-DEV01",
  "os": "Microsoft Windows 11 Pro",
  "cpu": "Intel Core i7-13700H",
  "memory": "32.0",
  "storage": "512.0",
  "manufacturer": "LENOVO",
  "model": "ThinkPad X1 Carbon Gen 11",
  "gpu": "Intel Iris Xe Graphics",
  "serialNumber": "PF4ABCD1",
  "createdAt": "2026-04-14T00:00:00",
  "updatedAt": "2026-12-02T08:30:00.123456"
}
```

#### エラーレスポンス

| HTTP ステータス | 条件 | `detail` / 内容例 |
| :--- | :--- | :--- |
| `400 Bad Request` | `Idempotency-Key` 未指定または UUID 形式不正 | `Idempotency-Key header is required` / `Idempotency-Key must be a UUID` |
| `400 Bad Request` | 必須 7 項目のいずれかが未入力または空白のみ | `必須項目が入力されていません: モデル, シリアル番号` |
| `401 Unauthorized` | 認証ヘッダー不備または未登録ユーザー | 既存 `get_request_principal` に準拠 |
| `403 Forbidden` | 一般ユーザーが他人 PC または `InUse` 以外の PC を更新しようとした（トランザクション実行時に `TransactItems[0]` の `PCs` 更新が `ConditionalCheckFailed` となった非管理者のケースを含む） | `このPCを編集する権限がありません` |
| `404 Not Found` | 指定された `pc_id` が存在しない（管理者更新時に `TransactItems[0]` の `attribute_exists(pcId)` が `ConditionalCheckFailed` となったケースを含む） | `PC not found: N-999` |
| `409 Conflict` | 同一 `Idempotency-Key` で処理中（`status: "processing"`, `Retry-After: 3`）または異なる内容での再利用 | 既存 `idempotency_short_circuit` に準拠 |
| `500 Internal Server Error` | `SystemActivity` の冪等オーナーフェンス失敗（`TransactItems[2]` の `ConditionalCheckFailed`）や予期しない DB 例外 | `Failed to update PC: ...` |
| `503 Service Unavailable` | ECS コールドスタート待機中（Lambda プロキシ応答 `status: "starting"`） | フロントエンド `requestWithRetry` が自動待機・再試行 |

---

## 2. フロントエンド画面コントラクト

### 2.1 PC詳細画面（`frontend/src/app/pcs/[pcId]/page.tsx`）

- 編集可否判定:
  ```ts
  const canEdit = isAdmin || (isOwner && pc.status === 'InUse');
  ```
- `canEdit === true` の場合のみ、ヘッダー操作エリアに `/pcs/${encodeURIComponent(pc.pcId)}/edit` への「編集」ボタンを表示する。

### 2.2 PC編集画面（`frontend/src/app/pcs/[pcId]/edit/page.tsx`）

- **初期表示**:
  - 未ログイン時は `/login` へリダイレクト。
  - `getPCById(pcId)` で PC 情報を取得し、`canEdit` を判定。権限がない場合はエラーメッセージと「PC詳細に戻る」ボタンを表示（編集フォームは表示しない）。
  - 取得成功かつ権限ありの場合、9 項目のフォームに現在値をプリセットし、変更不可項目（管理番号・PC種別・オーナー・ステータス）を読み取り専用サマリーとして表示。
- **ターミナル出力からの再抽出**:
  - PowerShell スペック取得コマンドのコピー（既存 `TerminalCommand` コンポーネント利用）と貼り付け入力欄を提供。
  - 「スペックを抽出」実行時:
    1. 貼り付け欄が空／JSON パース不可なら API 呼び出しせずエラー表示（既存フォーム値は保持）。
    2. パース済み JSON から `BiosSerialNumber` を画面側で直接読み取り、空でなければ `serialNumber` state を更新（外部 AI へ送信しない）。
    3. `parseSpecs(terminalOutput)` を呼び出し、返却された各項目のうち `null`・空でない項目のみ既存フォームへ反映（未抽出項目は既存値を保持。`memory` / `storage` は数値なら小数点第 1 位へ整形）。
    4. 抽出失敗時はエラーメッセージを表示し、既存フォーム値は一切変更しない。
- **保存・キャンセル**:
  - 保存前バリデーションで必須 7 項目をチェックし、不足があれば未入力項目名を明示して送信を中止。
  - `updatePC(pcId, payload, session.user.id, { onRetryStateChange: syncRetryState })` を呼び出し、成功時は完了メッセージを表示して `/pcs/${encodeURIComponent(pcId)}` へ遷移する。
  - キャンセル時は保存せず `/pcs/${encodeURIComponent(pcId)}` へ遷移する。

### 2.3 フロントエンド API クライアント（`frontend/src/services/pc-api.ts`）

- `PcUpdatePayload` 型および `updatePC(pcId, payload, userId, options)` 関数を追加。
- 内部で既存の `requestWithRetry<PC>` を使用し、`Idempotency-Key` 自動付与・ECS コールドスタート待機（`503 starting` / `409 processing`）に対応する。

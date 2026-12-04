# Quickstart: シリアル番号によるPC個体識別と返却・保管PCの突合 — 検証手順

**Feature**: [spec.md](./spec.md) | **Contracts**: [pc-create-api.md](./contracts/pc-create-api.md), [pc-list-serial-search-ui.md](./contracts/pc-list-serial-search-ui.md)

## 前提

- `backend/ecs` の仮想環境（pytest / ruff が利用可能）がセットアップ済みであること。
- `frontend` で `npm install` 済みであること。
- 検証データは**ダミーのシリアル番号**（例: `PF4ABCD1`, `TEST-SN-0001`）のみを使用し、実機の実シリアル番号を Issue・PR・ログへ記載しないこと（Security First）。

## 1. バックエンド単体テスト

```powershell
cd backend/ecs
pytest
ruff check .
```

期待結果: 既存テストを含め全件成功。本機能で追加するテストが次を検証していること。

| 観点 | 期待 |
|---|---|
| `serialNumber` 付き登録 | `create_pc_transaction` に前後空白除去済みの `serial_number` が渡り、`PCs` Item に `serialNumber` が含まれる |
| `serialNumber` 未指定・空白のみ | 未設定として登録され、重複チェックは行われない |
| 重複（大文字小文字・前後空白違い、`Disposed` の PC 含む） | 409 `{"detail": "duplicate_serial_number", "existingPcId": ...}`、書き込みなし |
| 成功済み要求の再送（REPLAY） | 重複扱いにならず、保存済みの成功応答が返る |
| Gemini 送信内容 | `BiosSerialNumber` が除外されたまま（既存テストの維持） |

## 2. フロントエンドのビルド確認

```powershell
cd frontend
npm run build
```

期待結果: 型エラー・ビルドエラーなし。

## 3. 手動 E2E 検証（ローカルまたは検証環境）

バックエンド（ECS FastAPI）とフロントエンド（`npm run dev`）を起動してログインする。

### 3-1. 登録時の自動入力と保存（User Story 1）

1. `/pcs/register` を開き、次のダミー JSON を貼り付けて「スペックを抽出」を押す。
   ```json
   {"WindowsProductName":"Microsoft Windows 11 Pro","WindowsVersion":"2009","TotalPhysicalMemory":17179869184,"BiosSerialNumber":" PF4ABCD1 ","ProcessorName":"Intel(R) Core(TM) i5-1235U","GPUName":"Intel(R) Iris(R) Xe Graphics","Manufacturer":"LENOVO","Model":"21AH","PCName":"TEST-PC-01","StorageTotalBytes":512110190592}
   ```
2. 「シリアル番号」欄に `PF4ABCD1` が入ることを確認する。
3. 登録し、PC 詳細画面でシリアル番号 `PF4ABCD1` が表示されることを確認する。
4. シリアル番号欄に `MANUAL-0001` と手入力した後、`BiosSerialNumber` を `"To be filled by O.E.M."` にした JSON で抽出し、欄が `MANUAL-0001` のまま変わらず、手入力を促す案内が表示されることを確認する。
5. シリアル番号欄を空のまま登録でき、詳細画面でシリアル番号が未設定表示になることを確認する。

### 3-2. 重複登録の拒否（User Story 3）

1. 3-1 と同じシリアル番号を小文字（`pf4abcd1`）で入力して登録する。
2. 「このシリアル番号は既に管理番号 N-XXX のPCとして登録されています。」が表示され、入力内容が残っていることを確認する。
3. 全 PC 一覧で PC が増えていないことを確認する。
4. シリアル番号を別の値に修正して再登録し、成功することを確認する。

### 3-3. シリアル番号検索（User Story 2）

1. `/pcs` を開き、表に「シリアル番号」列があることを確認する。
2. 検索欄に ` pf4abc ` を入力し、3-1 で登録した PC のみが表示されることを確認する。
3. 一致しない値（`ZZZ-NOT-FOUND`）で「該当するPCがありません。」が表示されることを確認する。
4. 検索欄を空にすると全件表示に戻ることを確認する。

## 4. 後片付け

検証環境で作成したダミー PC は、必要に応じて管理者がステータス更新等で整理する（本機能に削除機能はない）。

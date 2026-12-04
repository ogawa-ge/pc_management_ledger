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

## 3. 手動 E2E 検証

検証は次の 2 段階に分ける。

| 段階 | 環境 | 台帳への書き込み | 内容 |
|---|---|---|---|
| 3-A | ローカルのフロントエンド + 本番 API（マージ前） | **なし** | 自動入力・案内表示・検索（画面側の変更のみ） |
| 3-B | 本番（マージ・デプロイ後） | 実運用の登録のみ | 重複拒否、登録時の保存、および 3-A の再確認 |

登録が成功してシリアル番号が保存されること自体は、バックエンド単体テスト（1.）で確認済み。ローカル検証では「PCを登録」を成功させず、ダミー PC を台帳に作らない。

検証結果を記録する際は、実機の実シリアル番号を書かず、管理番号と OK / NG のみを記録する（Security First）。

### 3-A. ローカル検証（マージ前・書き込みなし）

**構成**: ログイン処理（`/api/auth/sync-user` 等）は Lambda 側にあり、ローカルで起動できる ECS（FastAPI）単体ではログインできない。そのため、ローカルのフロントエンドを本番 API に接続し、**画面側の変更のみ**を確認する。本番のバックエンドは本 Issue の変更前のままなので、バックエンドの変更が必要な重複拒否は 3-B で確認する。

**手順**:

1. `frontend/.env.local` の `NEXT_PUBLIC_API_URL` を、本番 API の URL（Amplify の環境変数 `NEXT_PUBLIC_API_URL` と同じ値）に一時的に変更する（元の値は控えておく。`.env.local` は秘密情報を含むため、変更は各自で行い、コミットしない）。
2. `frontend` で `npm run dev` を実行し、http://localhost:3000 で Google アカウントにログインする。
3. 以下の 3-A-1〜3-A-3 を実施する。3-A-3 には、シリアル番号が設定済みの既存 PC が台帳に 1 台以上必要（PC 情報編集画面（Issue #41）で保存した PC にはシリアル番号が入っている）。無い場合は 3-B で確認する。
4. 終了後、`npm run dev` を停止し（ポート 3000 の node プロセスが残る場合は停止する）、`.env.local` の `NEXT_PUBLIC_API_URL` を元の値に戻す。

#### 3-A-1. 自動入力（User Story 1）

1. `/pcs/register` を開き、次のダミー JSON を貼り付けて「スペックを抽出」を押す。
   ```json
   {"WindowsProductName":"Microsoft Windows 11 Pro","WindowsVersion":"2009","TotalPhysicalMemory":17179869184,"BiosSerialNumber":" PF4ABCD1 ","ProcessorName":"Intel(R) Core(TM) i5-1235U","GPUName":"Intel(R) Iris(R) Xe Graphics","Manufacturer":"LENOVO","Model":"21AH","PCName":"TEST-PC-01","StorageTotalBytes":512110190592}
   ```
2. 「シリアル番号」欄に前後空白なしの `PF4ABCD1` が入ることを確認する（Gemini 抽出が失敗した場合でも入ること）。
3. 「PCを登録」は押さずに次へ進む。

#### 3-A-2. 無効値時の案内（User Story 1）

1. シリアル番号欄に `MANUAL-0001` と手入力する。
2. `BiosSerialNumber` を `"To be filled by O.E.M."` にした JSON を貼り付けて「スペックを抽出」を押す。
3. 欄が `MANUAL-0001` のまま変わらず、「シリアル番号を自動取得できませんでした。…」の案内が表示されることを確認する。
4. 欄を編集すると案内が消えることを確認する。

#### 3-A-3. シリアル番号検索（User Story 2）

1. `/pcs` を開き、表に「シリアル番号」列があることを確認する。
2. 既存 PC のシリアル番号の一部を、小文字かつ前後に空白を付けて検索欄に入力し、その PC が表示され「{n}件が一致しました。」が出ることを確認する。
3. 一致しない値（`ZZZ-NOT-FOUND`）で「該当するPCがありません。」が表示されることを確認する。
4. 検索欄を空にすると全件表示に戻ることを確認する。

### 3-B. 本番検証（マージ・デプロイ後）

1. 3-A-1〜3-A-3 を本番環境で再度確認する（いずれも書き込みなし）。
2. **重複登録の拒否（User Story 3）**: `/pcs/register` で必須項目を埋め、シリアル番号欄に既存 PC のシリアル番号を小文字で入力して「PCを登録」を押す。「このシリアル番号は既に管理番号 N-XXX のPCとして登録されています。…」が表示され、入力内容が残り、全 PC 一覧で PC が増えていないことを確認する（拒否されるため台帳には書き込まれない）。
3. 実運用で次に PC を登録する際（実機の PC を新規登録するタイミング）に、ターミナルの実行結果を貼り付けて登録し、PC 詳細画面と全 PC 一覧にシリアル番号が表示されることを確認する。確認のためだけのダミー PC は登録しない。
4. 3. で登録した PC のシリアル番号で一覧検索し、該当 PC が表示されることを確認する。

## 検証記録

| 日付 | 段階 | 項目 | 結果 | 備考 |
|---|---|---|---|---|
| 2026-12-04 | 3-A（ローカルのフロントエンド + 本番 API） | 3-A-1 自動入力 | OK | ダミー JSON で確認 |
| 2026-12-04 | 3-A（ローカルのフロントエンド + 本番 API） | 3-A-2 無効値時の案内 | OK | ダミー JSON で確認 |
| 2026-12-04 | 3-A（ローカルのフロントエンド + 本番 API） | 3-A-3 シリアル番号検索 | OK | 既存 PC で確認（実シリアル番号は記載しない） |

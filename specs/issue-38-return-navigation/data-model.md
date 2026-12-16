# Data Model: PC返却手続き完了後の自動画面遷移および戻る導線の追加

**Feature**: `issue-38-return-navigation`
**Date**: 2026-12-16

## 1. バックエンド・永続データへの影響

本機能では、DynamoDB テーブル（`PCs`, `ReturnRecords`, `PCUsageHistories`, `SystemActivity`, `Users`）および API リクエスト／レスポンススキーマへの変更は **一切ない**。
既存の `POST /api/pcs/{pcId}/return` 契約（`frontend/src/services/pc-api.ts` の `returnPC()`）をそのまま利用する。

## 2. フロントエンド画面状態モデル（`ReturnPage`）

PC 返却画面（`frontend/src/app/pcs/[pcId]/return/page.tsx`）で管理するクライアント状態は以下のとおり。
※ 現行の `message` state（`{ type: 'success' | 'error'; text: string } | null`）は **廃止** し、完了メッセージの二重表示を防ぐため `submitSuccess` と `errorMessage` に置き換える（`register/page.tsx`・`edit/page.tsx` と統一）。

| 状態名 | 型 | 初期値 | 役割 |
| --- | --- | --- | --- |
| `pcId` | `string \| undefined` | ルートパラメータ正規化値 | 対象 PC の管理番号。配列の場合は先頭要素を使用 |
| `detailHref` | `string` | `pcId ? /pcs/${encodeURIComponent(pcId)} : '/pcs'` | 「PC詳細に戻る」「キャンセル」の遷移先 URL |
| `formData` | `{ returnReason: string; pcStatusAtReturn: string }` | `{ returnReason: '', pcStatusAtReturn: '' }` | 返却理由・返却時 PC 状態の入力値（エラー時は保持。成功時はフォーム自体を非表示にするため空文字リセット不要） |
| `isLoading` | `boolean` | `false` | 返却 API 実行中フラグ（送信ボタン無効化・重複送信防止） |
| `submitSuccess` | `boolean` | `false` | 返却正常完了フラグ。`try` ブロック内（`finally` の `setIsLoading(false)` より前）で `true` に設定し、フォーム非表示・完了メッセージ表示・2 秒後の `/pcs` 自動遷移タイマーを起動 |
| `errorMessage` | `string \| null` | `null` | 返却失敗時のエラーメッセージ（送信開始時に `null` クリア、失敗時のみ `role="alert"` で表示） |
| `ecsLoading` | `useECSLoadingState()` | `idle` | ECS コールドスタート・処理待ち時のインライン待機表示（既存流用） |
| `fields` | `useLedgerFieldErrors()` | `{}` | 入力必須バリデーションエラー状態（既存流用。成功時に `fields.resetErrors()` を実行） |

## 3. 画面状態遷移

```text
[入力中 (submitSuccess=false, isLoading=false)]
   │
   ├── ヘッダー「PC詳細に戻る」 / フォーム「キャンセル」 ──▶ /pcs/{pcId}（pcId 欠落時は /pcs）
   ├── ヘッダー「全PC一覧へ戻る」                        ──▶ /pcs
   └── 「返却を確定する」送信
          │
          ▼
[送信中 (isLoading=true)]（ECS 停止時は起動待ち自動再送を継続）
   │
   ├── 失敗（401/403, start_timeout, その他エラー）
   │      └──▶ [入力中へ復帰 (isLoading=false, submitSuccess=false, errorMessage 設定, formData 保持)]
   │
   └── 成功
          ▼
[返却完了・自動遷移待機中 (submitSuccess=true, isLoading=false)]
   │  ・フォーム非表示、完了メッセージ表示
   │  ・2,000ms 後に router.push('/pcs') を予約
   │
   ├── 2 秒経過                  ──▶ /pcs（全PC一覧へ自動遷移）
   └── 2 秒以内に手動リンク遷移  ──▶ クリーンアップで clearTimeout 実行 → 移動先に留まる
```

## 4. バリデーション・ガードルール

- `isLoading || submitSuccess` が `true` の間は `handleSubmit` を即時リターンし、重複送信を防止する（FR-009）。
- `pcId` が未取得の場合は送信を行わず、エラーメッセージを表示する。
- 必須項目（`returnReason`, `pcStatusAtReturn`）の検証は既存の `useLedgerFieldErrors`（`LedgerFieldError`）をそのまま維持する。

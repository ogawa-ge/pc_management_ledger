# Research & Design Decisions: PC詳細画面からのPC基本情報・スペック情報編集機能

**Feature**: `specs/issue-41-edit-pc-info` | **Date**: 2026-12-02

## 1. 編集UIの画面構成（専用ページ vs 詳細画面インライン編集）

- **Decision**: 専用ページ `frontend/src/app/pcs/[pcId]/edit/page.tsx` を新設し、既存の PC 詳細画面 `frontend/src/app/pcs/[pcId]/page.tsx` には編集権限に応じた「編集」リンクボタンのみを追加する。
- **Rationale**:
  - PC詳細画面（`[pcId]/page.tsx`）は Issue #42（再割り当て）・Issue #43（利用履歴閲覧）でも変更予定のため、詳細画面への変更を最小限（ボタン追加のみ）に抑えることで並行開発時のマージコンフリクトを防止できる（Constitution Layer 4 Strict Scope Boundaries）。
  - 編集フォームは 9 項目の入力欄に加え、PowerShell コマンドコピー・貼り付け入力欄・AIスペック再抽出 UI を含むため、専用ページにした方が視認性・操作性が高い。
  - 既存の返却画面（`/pcs/[pcId]/return`）と同じルーティングパターンに統一でき、キャンセル／保存完了後の `/pcs/[pcId]` への戻り導線も明確になる。
- **Alternatives considered**:
  - 詳細画面内のインライン編集モード切り替え：コンポーネントが肥大化し、Issue #42/#43 とのコンフリクトリスクが高まるため不採用。

## 2. 更新APIの設計とトランザクション・冪等性

- **Decision**: ECS FastAPI（`backend/ecs/src/main.py`）に `PATCH /api/pcs/{pc_id}` を新設し、既存の `IdempotencyService` および DynamoDB `transact_write_items` パターンを踏襲する。
- **Rationale**:
  - 既存の `POST /api/pcs`、`POST /api/pcs/{pc_id}/return`、`PATCH /api/pcs/{pc_id}/status` と同じ `claim_idempotent_request` + `idempotency_short_circuit` + `transact_write_items` 構造を使うことで、ECS コールドスタート時の自動再試行やボタン連打に対して安全に冪等性を保証できる。
  - `backend/ecs/tests/test_state_changing_route_inventory.py` が状態変更エンドポイントの網羅性を検証しているため、`("PATCH", "/api/pcs/{pc_id}")` を明示的に分類追加する。
  - 一般ユーザー更新時は DynamoDB の `ConditionExpression` に `attribute_exists(pcId) AND ownerId = :ownerId AND #status = :inUse` を含めることで、権限チェックと更新の間のレースコンディション（直前の返却など）も防止できる。
- **Alternatives considered**:
  - 既存の `PcRepository.update_pc` を流用：既存メソッドはキー名が `pc_id` かつ `SET #data = :val` という旧実装であり、実テーブル（PK: `pcId`、トップレベル属性）および冪等トランザクションに対応していないため不採用。

## 3. 必須・任意項目のバリデーションおよび空欄（クリア）の保存方式

- **Decision**:
  - 必須 7 項目（`pcName`, `os`, `cpu`, `memory`, `storage`, `model`, `serialNumber`）は前後空白をトリムし、空文字または未指定の場合は `400 Bad Request` を返す。
  - 任意 2 項目（`manufacturer`, `gpu`）は前後空白をトリムし、空文字または `null` の場合は DynamoDB の `UpdateExpression` の `REMOVE` 句で属性を削除する（値がある場合は `SET` 句で更新）。
- **Rationale**:
  - 新規登録画面（`frontend/src/app/pcs/register/page.tsx`）の必須 6 項目に加え、Issue #36 で必須化予定のシリアル番号を合わせた計 7 項目を必須とすることで、台帳全体の入力ルールを統一できる。
  - 任意項目を空文字ではなく属性削除（未設定）として扱うことで、PC詳細画面の `formatSpecValue` が一貫して `-` を表示できる。
- **Alternatives considered**:
  - 任意項目を空文字列 `""` で保存：詳細画面や一覧画面での未設定判定（`null` / `undefined` / `""`）の揺れを生むため不採用。

## 4. ターミナル出力からのスペック再抽出とシリアル番号の保護

- **Decision**:
  - 既存の `POST /api/pcs/parse-specs`（Gemini API 連携）を再利用してスペック項目を抽出する。
  - シリアル番号（`BiosSerialNumber`）は Issue #36 のセキュリティ要件（外部 AI へ固有識別子を送信しない）に従い、フロントエンド側で `JSON.parse` したターミナル出力から直接読み取って `serialNumber` 欄へ反映する。
  - 抽出結果が `null` / 空だった項目は、編集フォームの既存入力値を上書きせず保持する（FR-009）。
  - メモリ・ストレージは新規登録画面と同じく小数点第1位（`toFixed(1)`）へ正規化して反映する。
- **Rationale**:
  - `backend/ecs/src/services/gemini_service.py` は既に `BiosSerialNumber` を AI 送信前に除外しているため、バックエンドの Gemini 連携コードを変更せずに要件を満たせる。
  - `frontend/src/app/pcs/register/page.tsx` は Issue #36 / #39 で他開発者が編集中のため、共通化のために `register/page.tsx` を編集することは避け、厳格なスコープ制限を守る。
- **Alternatives considered**:
  - `register/page.tsx` からコマンド定数や抽出ロジックを共通モジュールへ切り出すリファクタリング：Issue #36 / #39 とのコンフリクト原因となるため、本 Issue では行わない。

## 5. 更新レスポンス形式と操作履歴（PCUsageHistories）

- **Decision**:
  - `PATCH /api/pcs/{pc_id}` の成功レスポンスは更新後の `Pc` モデル（`ownerName` 解決済み）を返す。
  - 更新成功時（値の変更がない保存操作を含む）は、同一の `transact_write_items` トランザクション内で `PCUsageHistories` へ操作ログレコード（`userId`: 操作者ID、`status`: 現在のPCステータス、`reason`: `"info_updated"`、`date`: 更新時刻）を必ず記録する。
- **Rationale**:
  - 更新後の `Pc` をそのまま返すことで、フロントエンドは追加の再取得なしで最新状態（特に `updatedAt`）を確認・表示できる。
  - 誰がいつPC情報を編集・確認保存したかの操作ログを `PCUsageHistories` に統一的に残すことで、監査性および将来の履歴閲覧機能（Issue #43）との整合性を高める。
- **Alternatives considered**:
  - `PCUsageHistories` へ記録せず `updatedAt` のみ更新：操作者や過去の編集履歴が追えなくなるため不採用。

# Research: シリアル番号によるPC個体識別と返却・保管PCの突合

**Feature**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md) | **Date**: 2026-12-04

## R-001: 登録画面でのシリアル番号読み取り方式

- **Decision**: PC 登録画面（`frontend/src/app/pcs/register/page.tsx`）の「スペックを抽出」処理で、`JSON.parse` 済みの貼り付け内容から `BiosSerialNumber` を画面側で直接読み取り、`serialNumber` state に反映する。読み取り・正規化・無効値判定は新規ヘルパー `frontend/src/lib/bios-serial-number.ts`（`extractBiosSerialNumber(parsedJson): string | null`）に切り出す。シリアル番号の自動反映は Gemini 抽出（`parseSpecs`）の成否と独立して行う。
- **Rationale**:
  - Issue #41 の PC 情報編集画面と同じ方式（画面側で直接読み取り、外部 AI へ送らない）であり、FR-002/FR-003 を満たす。
  - バックエンドの `gemini_service.py` は `_SENSITIVE_KEY_PATTERNS` で `BiosSerialNumber` を Gemini 送信前に除外済みのため、貼り付け全文を `/api/pcs/parse-specs` に送っても外部 AI には渡らない（既存動作を維持）。
  - Gemini 抽出が失敗してもシリアル番号は貼り付け内容から確定できるため、独立して反映したほうが利用者の手入力を減らせる。
- **Alternatives considered**:
  - バックエンドの `parse-specs` レスポンスにシリアル番号を含める → 既存の Gemini 抽出 API の契約変更になり、スコープ外の影響が大きい。却下。
  - 編集画面（`[pcId]/edit/page.tsx`）のインライン処理を共通ヘルパーへ置き換える → 編集画面は Issue #41 の範囲であり、厳格なスコープ制限に反する。本 Issue では登録画面のみヘルパーを利用する（共通化は将来の別 Issue 候補）。

## R-002: BIOS のメーカー既定値（無効なシリアル番号）の判定

- **Decision**: 前後空白を除去した値を大文字小文字を区別せず比較し、以下に該当する場合は「取得できなかった」とみなして自動入力しない（`null` を返す）。
  - 空文字
  - `To be filled by O.E.M.` / `Default string` / `System Serial Number` / `Not Specified` / `None` / `N/A` / `Not Applicable` / `Chassis Serial Number` / `0123456789`
  - `0` のみで構成される値（例: `0`, `00000000`）
- **Rationale**: 自作 PC や一部ベンダー機で BIOS が返す代表的な既定値であり、個体識別に使えない値を台帳へ入れると誤った重複検知（FR-012）の原因になる。固定リストは画面側の自動入力の判定にのみ使い、利用者の手入力は制限しない。
- **Alternatives considered**:
  - バックエンドでも無効値を拒否する → 利用者が刻印を見て意図的に入力した値まで拒否する可能性がある。手入力は利用者の判断を尊重し、却下。

## R-003: シリアル番号の保存形式と正規化

- **Decision**:
  - 保存時（`POST /api/pcs`）は前後空白を除去した値をそのまま（大文字小文字を保持して）`PCs.serialNumber` に保存する。除去後に空文字となる場合は属性を保存しない（未設定）。
  - 比較用の正規化（重複チェック・検索）は「前後空白除去 + 大文字化」で行う。正規化値は DB に保存しない。
- **Rationale**: 表示は刻印・BIOS と同じ表記のほうが現物との照合がしやすい。比較用の値は小規模データ（数百台）であれば都度計算で十分で、新規カラムの追加を避けられる。
- **Alternatives considered**:
  - 正規化済みの `serialNumberNormalized` カラムを追加 → データモデル変更と既存データのバックフィルが必要になり、規模に対して過剰。却下。

## R-004: 重複チェックの方式（登録拒否）

- **Decision**: `POST /api/pcs` で冪等性の claim と short-circuit 判定の**後**、トランザクション書き込みの**前**に、`PCs` テーブルを `ProjectionExpression="pcId, serialNumber"` でページング scan し、正規化値が一致する PC があれば `409 Conflict`（`detail: "duplicate_serial_number"`, `existingPcId`）を返して書き込まない。シリアル番号が未設定（空）の登録はチェックしない。全ステータス（`Disposed` 含む）を対象とする。
- **Rationale**:
  - 冪等性の short-circuit より後に置くことで、成功済み登録の再送（`REPLAY`）が自分自身の PC と重複扱いされる誤検知を防げる。
  - GSI や一意制約用の補助アイテムを追加せず、既存の一覧 API と同じ scan 方式で実現でき、インフラ変更・追加コストがない（Cost-Awareness）。台帳規模（数百台）では scan コストは無視できる。
  - 拒否時、claim 済みの冪等性レコードは `PROCESSING` のまま残り 5 分で stale となる（既存の例外時と同じ挙動）。フロントエンドは登録操作ごとに新しい `Idempotency-Key` を発行するため、シリアル番号を修正しての再登録は妨げられない。
- **Alternatives considered**:
  - DynamoDB の一意性保証用アイテム（`SERIAL#<値>`）をトランザクションで同時 Put → 完全な競合排除が可能だが、`PCs` の一覧 scan に補助アイテムが混入する、または別テーブル（CDK 変更）が必要になる。同時に同一シリアル番号を登録する競合は運用上ほぼ発生しないため、過剰と判断し却下。
  - 正規化シリアル番号の GSI を追加して query → CDK 変更と既存データのバックフィルが必要。却下。
  - 冪等性 claim の前にチェック → 成功済み要求の再送が 409 になる誤検知が発生するため却下。

## R-005: 重複エラーのフロントエンドへの伝達

- **Decision**: 409 応答本文を `{"detail": "duplicate_serial_number", "existingPcId": "N-005"}` とし、`frontend/src/services/pc-api.ts` の `ApiError` に任意プロパティ `existingPcId?: string` を追加して `throwApiError` で読み取る。登録画面は `status === 409 && detail === 'duplicate_serial_number'` のとき「このシリアル番号は既に管理番号 N-005 として登録されています。」を表示し、入力内容を保持する。
- **Rationale**: 既存の `requestWithRetry` は 409 を `status: "processing"` の場合のみ再試行対象とするため、`status` を含まない本応答は再試行されず即座にエラーとなる。既存の `ApiError` 利用箇所に影響しない追加のみの変更で済む。
- **Alternatives considered**:
  - `detail` を `"duplicate_serial_number:N-005"` のような文字列に埋め込む → パースが暗黙的で可読性が低い。却下。
  - FastAPI の `HTTPException(detail={...})` で `detail` をオブジェクトにする → 既存の `throwApiError` が文字列 `detail` 前提のため、互換性を崩す。却下。

## R-006: PC 一覧画面でのシリアル番号検索

- **Decision**: PC 一覧画面（`frontend/src/app/pcs/page.tsx`）に「シリアル番号で検索」入力欄を追加し、取得済みの全件リストをクライアント側で絞り込む（前後空白除去 + 大文字化した部分一致）。一覧表に「シリアル番号」列を追加する。0 件時は「該当するPCがありません。」を表示し、入力を空にすると全件表示に戻す。検索ロジックは `frontend/src/lib/bios-serial-number.ts` の `toSerialNumberMatchKey` / `matchesSerialNumber` を利用する。
- **Rationale**: 一覧 API（`GET /api/pcs`）は既に全件を返しており、数百台規模ではクライアント側絞り込みが最も単純で、API 契約・バックエンドの変更が不要。入力ごとに再描画のみで即時に結果が出るため SC-002（30 秒以内の特定）を満たす。
- **Alternatives considered**:
  - `GET /api/pcs?serialNumber=` のサーバー側検索 → API 変更が増え、ECS 呼び出し（コールドスタート）を伴うため体験が悪化する。却下。
  - 未使用 PC 一覧画面（`/pcs/unused`）にも検索を追加 → 突合は全 PC 一覧で十分であり、スコープ最小化のため対象外。

## R-007: ユビキタス言語の更新

- **Decision**: `docs/ubiquitous-language.md` の「2. PC・デバイス関連」に **Serial Number（シリアル番号）** を追加する（`serialNumber` カラム、正規化ルール、重複不可の旨）。
- **Rationale**: 憲章（Ubiquitous Language）および FR-013 により、実装前の用語追加が必須。

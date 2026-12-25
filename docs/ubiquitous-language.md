# Ubiquitous Language (ユビキタス言語)

本ドキュメントは、PC Management Ledger プロジェクトにおける共通言語（ユビキタス言語）を定義します。
開発者、AIアシスタント、およびステークホルダー間の認識のズレを防ぐため、コード内の命名（変数名、カラム名、ファイル名など）やドキュメントでは、必ず以下の定義に従ってください。

## CORS 設定

- **Origin（オリジン）**：画面の通信方式・ホスト・実効ポートの組み合わせ。パスを含まない。
- **Allowed Origins（環境別許可一覧）**：別オリジンから応答を読み取れる提供元の一覧。CDK の `allowedOrigins` から API Lambda と ECS の環境変数 `ALLOWED_ORIGINS` に同じカンマ区切り文字列を渡す。空一覧では別オリジンを許可しない。

## 1. ユーザー・権限関連 (User & Role)

| 用語 (English) | 日本語訳 | 定義・説明 | 備考・関連データ |
| :--- | :--- | :--- | :--- |
| **User** | ユーザー | システムを利用する人物。Google Workspace アカウント（`@genuine-pt.jp`）でログインする。 | `Users` テーブル。`userId` は Google の `sub` |
| **Admin** | 管理者 | システムの全機能（全PCの閲覧、代理登録、廃棄済みへのステータス変更など）を利用できる権限。 | `role` カラムの値 |
| **General User** | 一般ユーザー | 自身のPCの登録・返却、およびPC一覧の閲覧ができる権限。 | `role` カラムの値 (`User`) |
| **Owner** | オーナー | PCの所有者として紐付けられるUser。管理者による代理登録では、オーナー候補から明示的に選択する。 | `PC.ownerId` が参照するUser |
| **Owner ID** | オーナーID | PCとOwnerを紐付けるUserの一意な識別子。画面表示名ではなく、この値を登録APIへ送信する。 | `ownerId` / `User.userId` |
| **Owner Candidate** | オーナー候補 | 管理者がPCの代理登録時に選択できる、Usersに登録済みのUser。 | `GET /api/users` の返却対象 |
| **Available User** | 利用可能なユーザー | PC登録時の再確認においてUsersに存在するOwner Candidate。未定義の有効・無効属性は推測せず、削除済みまたは存在しないUserは含めない。 | Owner検証時のUser存在確認 |
| **Owner Name** | オーナー名 | PC一覧・PC詳細で表示するOwnerの表示名。`Owner ID` から `Users` を引いて解決し、`name` を優先、未設定時は `email` を用いる。DBには保存せず、API応答時に都度解決する。 | `ownerName`（APIレスポンス / フロントエンド型） |
| **Unassigned** | 未割り当て | PCに現在の利用者が割り当てられていない状態を示す画面表示。`Owner ID` が未設定のPC、およびステータスが「利用中（`InUse`）」以外（`Unused` / `PendingDisposal` / `Disposed`）のPCが該当する（DB上の `ownerId` は履歴として保持するが、表示上は未割り当てとする）。 | `ownerName = null` のときの表示文言 |
| **Unknown User** | 不明なユーザー | ステータスが「利用中（`InUse`）」かつ `Owner ID` が設定されているが、対応するUserが `Users` に存在しない（削除済み等）場合の代替表示名。画面エラーを防ぎ、未割り当てと区別するために用いる。 | `ownerName = "不明なユーザー"` |

## 2. PC・デバイス関連 (PC & Device)

| 用語 (English) | 日本語訳 | 定義・説明 | 備考・関連データ |
| :--- | :--- | :--- | :--- |
| **PC** | PC | 管理対象となるパーソナルコンピュータ。 | `PCs` テーブル |
| **Management Number** | 管理番号 | PCを一意に識別するための番号。自動採番される。 | `pcId` カラム。例: `N-001`, `D-001` |
| **Notebook** | ノートパソコン | 持ち運び可能なPC。管理番号は `N-` から始まる。 | `type` カラムの値 |
| **Desktop** | デスクトップパソコン | 据え置き型のPC。管理番号は `D-` から始まる。 | `type` カラムの値 |
| **Specs** | スペック情報 | PCのハードウェアおよびソフトウェアの構成情報。 | CPU, Memory, Storage, OS, Manufacturer, Model |
| **Serial Number** | シリアル番号 | メーカーがPC本体に付与する製造番号（Service Tag を含む）。本体底面のラベルやBIOSから確認でき、物理的な管理番号シールに代わってPC個体と台帳を結び付ける個体識別キー。登録時は任意だが、既存PCと同じシリアル番号では登録できない。外部AI（Gemini API）へは送信しない。 | `serialNumber` カラム。保存時は前後空白を除去し表記を保持。比較（重複チェック・検索）は前後空白除去 + 大文字化した値で行う |

## 3. ステータス関連 (Status)

PCの現在の状態を表します。（`status` カラムの値）

| 用語 (English) | 日本語訳 | 定義・説明 |
| :--- | :--- | :--- |
| **InUse** | 利用中 | ユーザーに割り当てられており、現在使用されている状態。 |
| **Unused** | 未使用 | 誰にも割り当てられておらず、利用可能な状態。 |
| **PendingDisposal** | 廃棄待ち | 故障等により使用できず、社内で廃棄を待っている状態。 |
| **Disposed** | 廃棄済み | すでに処分され、社内からなくなった状態（管理台帳には履歴として残る）。 |

## 4. 履歴・記録関連 (History & Record)

| 用語 (English) | 日本語訳 | 定義・説明 | 備考・関連データ |
| :--- | :--- | :--- | :--- |
| **Return Record** | 返却記録 | ユーザーがPCを返却した際の記録。 | `ReturnRecords` テーブル |
| **Condition** | PCの状態 | 返却時のPCの物理的・ソフトウェア的な状態（例: 初期化済み、故障など）。 | `condition` カラム |
| **Reason** | 返却理由 | PCを返却する理由。 | `reason` カラム |
| **PC Usage History** | PC利用履歴 | 1台のPCが過去にいつ、誰に、どのようなステータスで利用されていたか、およびステータス更新・基本情報／スペック情報編集の操作履歴。 | `PCUsageHistories` テーブル |
| **PC Info Update Log** | PC情報更新ログ | PCの基本情報・スペック情報を編集・保存（変更なし保存を含む）した際に `PC Usage History` へ記録される操作ログ。ステータスやオーナーは変化せず、`userId` には操作者IDが記録される。 | `PCUsageHistories` テーブル（`reason = "info_updated"`） |

## 5. システム・外部連携関連 (System & Integration)

| 用語 (English) | 日本語訳 | 定義・説明 | 備考・関連データ |
| :--- | :--- | :--- | :--- |
| **Gemini API** | Gemini API | ターミナルから取得した非構造化テキストデータから、必要なスペック情報のみを抽出・整形するために利用するAIサービス。 | |
| **Terminal** | ターミナル | ユーザーがPCのスペック情報を取得するためのコマンドを実行するインターフェース。 | |
| **Proxy Registration** | 代理登録 | 管理者が特定のユーザーを指定して、そのユーザーの代わりにPCを登録すること。 | |
| **Paste Input Field** | 貼り付け入力欄 | PC登録画面で、ユーザーがターミナルの実行結果（JSON文字列）を貼り付けるための入力欄。一般ユーザーの自己登録・管理者の代理登録の両方で共通して使用する。 | `terminalOutput`（フロントエンドstate） |
| **Extraction Retry** | Gemini API呼び出しリトライ | 貼り付け入力の抽出（Gemini API呼び出し）が失敗した場合に、システムが自動的に最大3回まで再試行する処理。3回失敗した場合はエラーを画面に表示し、手動入力を促す。 | `retriesExhausted`（レスポンスフィールド） |

## 6. ECSランタイム制御・安全性関連 (Runtime Control & Safety)

| 用語 (English) | 日本語訳 | 定義・説明 | コード表記 |
| :--- | :--- | :--- | :--- |
| **Backend Runtime State** | バックエンド稼働状態 | ECSバックエンドの停止中、起動中、稼働中、停止処理中、起動失敗を区別する状態。DynamoDB上の状態だけでなくECSの実状態と照合して扱う。 | `runtimeState`: `STOPPED`, `STARTING`, `RUNNING`, `STOPPING`, `START_FAILED` |
| **Start Lock** | 起動ロック | 同時に到着した起動要求のうち、1要求だけへECSの稼働数更新権を与える期限付きの排他情報。取得できない要求は起動失敗ではなく進行中の状態を共有する。 | `startOwnerRequestId`, `startLockExpiresAt`, `startRequestedAt` |
| **Idempotency Key** | 冪等キー | 利用者の1回の状態変更操作を再送間で識別し、同じ内容を一度だけ成立させるUUID形式の値。異なる内容での再利用は競合として拒否する。 | HTTP `Idempotency-Key`, `request#{idempotencyKey}` |
| **In-flight Operation** | 処理中操作 | LambdaがECSへ転送を開始し、成功・失敗・例外のいずれでも終了していない操作。1件以上存在する間は自動停止しない。 | `inFlightCount` |
| **Runtime Generation** | 稼働世代 | 起動・停止と新規操作の競合を検出する単調増加番号。停止処理後に世代が変化していれば、新しい操作を優先して再起動する。 | `generation` |
| **Internal Request Signature** | 内部要求署名 | Lambdaから公開IPのECSへ転送する要求について、メソッド、正規化URL、本文、要求ID、冪等キー、送信時刻、秘密世代をHMAC-SHA256で保護する署名。利用者認証・認可を代替しない。 | `X-Internal-Signature` および関連する `X-Internal-*` ヘッダー |
| **Secret Generation** | 秘密世代 | 内部要求署名用共有秘密のローテーション単位。Lambdaは現行1世代で署名し、ECSは移行中だけ現行・次期の最大2世代を検証する。 | `keyId`, `current`, `next` |
| **System Activity** | システム活動状態 | バックエンド全体の稼働状態および活動時刻・処理中要求数・起動ロック等を保持する単一集約レコード。 | `SystemActivity` テーブル (`entityId="global"`) |
| **Last Activity Time** | 最終活動時刻 | アイドル自動停止（2時間経過判定）の基準となる最終有効活動時刻。起動要求受付時（`record_request_accepted` / `_claim_start`）に現在時刻で初期化され、業務要求の正常完了時（`finish_in_flight(succeeded=True)`）に最新時刻へ更新される。 | `lastActivityAt`（フォールバック: `startRequestedAt` → `lastAcceptedAt`） |
| **Routing Gate** | ルーティングゲート | 受信したHTTP要求のパスを判定し、正規業務APIパス（`/api/*`）のみをバックエンド処理基盤の起動・転送対象とし、非業務パス（`/robots.txt` 等）は起動処理を行わず即座に 404 Not Found で遮断する境界。 | `@app.api_route("/api/{path:path}")`, `proxy_to_ecs` |
| **Idle Auto-Sleep Patrol** | 定期アイドル監視パトロール | 15分間隔で実行され、`inFlightCount == 0` かつ `lastActivityAt` から規定アイドル時間（7,200秒＝2時間）が経過した稼働中または起動ロック期限切れの孤立タスクを検知して自動停止（タスク数0）させる制御処理。 | `check_and_auto_sleep`, `lambda_handler_cloudwatch_timeout_check` |
| **Cold Start** | コールドスタート | ECSバックエンドが停止（`STOPPED`）状態から最初の要求を受けて起動し、稼働（`RUNNING`）するまでの待機期間。この間、ルーティングゲートは HTTP 503（`status: "starting"`）を返し、フロントエンドは自動で再試行する。 | `runtimeState=STARTING`, `Retry-After` |
| **Startup Wait Display** | ECS起動待機表示 | コールドスタート中などの自動待機中に、スピナーと残り待機秒数を画面に表示するUI。成功・エラー・タイムアウトのいずれの場合も、待機が終われば必ず解除する。 | `ECSLoadingState` コンポーネント, `ecsLoading.setIsLoading` |

---
※ 新しい用語や概念が登場した場合は、実装前に必ずこのドキュメントを更新し、チーム全体（AI含む）で認識を同期させてください。

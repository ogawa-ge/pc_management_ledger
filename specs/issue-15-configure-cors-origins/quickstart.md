# 実装後の設定・検証手順（PowerShell）

リポジトリルートで開始する。以下は実装後の手順であり、検証済みの配布記録ではない。例示ドメインは実際に管理する画面のオリジンに置換する。[入力規則](data-model.md)と[応答の判定表](contracts/cors.md)を参照。

## 1. ローカルと自動テスト（配布なし）

### 1.1 準備

Python 3.11、既存の AWS モック設定、Docker、CDK CLI を用意する。バックエンド（pytest 7.4.3）とインフラ（pytest 8.4.2）は別環境にする。以下は同じ PowerShell で順に実行し、各コマンドが失敗したら中止する。既存の `.venv` は変更しない。

```powershell
$root = (Resolve-Path (git rev-parse --show-toplevel)).Path
$infra = Join-Path $root 'infrastructure'
py -3.11 -m venv .venvs/cors-backend
py -3.11 -m venv .venvs/cors-infra
$py = Join-Path $root '.venvs/cors-backend/Scripts/python.exe'
$cdkPy = Join-Path $root '.venvs/cors-infra/Scripts/python.exe'
& $py -m pip install -r backend/lambda/requirements.txt -r backend/ecs/requirements.txt
& $cdkPy -m pip install -r infrastructure/requirements.txt -r infrastructure/requirements-dev.txt
```

### 1.2 MVP（T017、T006〜T008 の範囲のみ）

```powershell
$env:ALLOWED_ORIGINS = 'http://localhost:3000,http://localhost:3001'
& $py -m pytest -q backend/lambda/tests/test_cors.py
& $py -m pytest -q backend/ecs/tests/test_cors.py
Push-Location $infra
try { & $cdkPy -m pytest -q tests/unit/test_cors.py } finally { Pop-Location }
git grep -n 'amplifyapp\.com' -- backend/lambda/src/main.py backend/ecs/src/main.py
```

3回ともテスト成功、最後の検索は一致なし（終了コード1）が期待値。ローカルの両起動シェルでも同じ変数を設定し、変更のたびに再起動する。単一指定は `http://localhost:3000` のみ。3環境相当の入力を分け、旧のみ→新旧併用→新のみ→0件の順に切り替え、両サービスと合成結果が一致し、他環境が変化しないことを確認する。

- 未設定、空、空白のみ、`*,null,https://bad.example/path` は全件拒否。設定モデルの混在例では2件のみ許可。方式違い、ポート違い、類似ドメインは拒否。

### 1.3 通信契約（T021 完了後の T022）

1.2 のバックエンド用 pytest 2コマンドを再実行し、[応答の判定表](contracts/cors.md) と以下を照合する。T017 の完了条件には含めない。

- 許可・未許可 × GET・OPTIONS × 2サービスの8件。事前確認では ECS 起動呼び出しが0回。Origin なしの従来動作も比較する。
- ECS の模擬応答だけに旧許可先を残し、公開応答に許可が出ないことを確認。両方で許可した場合も許可先は1件だけ。

### 1.4 回帰テスト（T023）

リポジトリルートから、配布に使わないテスト専用の PowerShell で実行する。実キーを読み込む `.env.local` は使用しない。キーの存在だけを確認するテストに限ってダミー値を渡す。実際の Gemini 接続の検証ではない。終了後はこのシェルを閉じる。

```powershell
$py = (Resolve-Path .\.venvs\cors-backend\Scripts\python.exe).Path
$env:AWS_DEFAULT_REGION = 'ap-northeast-1'
$env:AWS_EC2_METADATA_DISABLED = 'true'
$env:AWS_ACCESS_KEY_ID = 'testing'
$env:AWS_SECRET_ACCESS_KEY = 'testing'
$env:AWS_SESSION_TOKEN = 'testing'
$env:GEMINI_API_KEY = $null
& $py -m pytest -q backend/lambda/tests
& $py -m pytest -q backend/ecs/tests -k 'not test_gemini_api_key_exists'
$env:GEMINI_API_KEY = 'dummy-test-only'
& $py -m pytest -q backend/ecs/tests/test_gemini_api_key.py::test_gemini_api_key_exists
```

## 2. 検証環境の設定と反映（Windows / PowerShell 7）

**通常は AWS コンソールを編集しない。** 検証用の許可一覧は Git で共有する [infrastructure/config/cors/qa.txt](../../infrastructure/config/cors/qa.txt) が正本。配布担当者は承認済みのコミットを取得するだけでよく、個人用コピーは不要。旧 `.local/cors/qa.txt` は参照しない。下の PowerShell がファイルを読み、CDK がテンプレートを作り、配布承認後の `cdk deploy` で AWS に反映する。

| 目的 | どこで指定するか | AWS の反映先 | 省略した場合 |
|---|---|---|---|
| 画面からの読み取りを許可 | `qa.txt` → `-c allowedOrigins=...` | API Lambda と ECS の `ALLOWED_ORIGINS` | 空一覧。別オリジンの全画面が読み取れない |
| ログイン可能なメールドメイン | 合成するシェルの `$env:ALLOWED_EMAIL_DOMAIN` | API Lambda の `ALLOWED_EMAIL_DOMAIN` | 空文字列。ログイン時のユーザー登録が失敗する |
| 内部署名に使う鍵の世代 | `-c internalProxyKeyId=...` | API Lambda と ECS の `INTERNAL_PROXY_KEY_ID` | `current`。現行が `next` でも自動継承しない |

**画面 URL、メールドメイン、鍵の世代は別物。** `qa.txt` に書くのは画面のオリジンだけ。ログイン設定と鍵の世代は下記で AWS の現行値を読み、変更せず再利用する。署名鍵そのものは Secrets Manager で管理し、取得・転記しない。監視用 Lambda には上記の値を追加しない。

- **設定を変えずに別の修正を配布する場合**：ファイルを変更せず、承認済みの一覧と照合して §2.1〜§3 を実施する。`cdk deploy` 単独ではこのファイルを読まない。フロントエンドの `.env.local` や Amplify の環境変数もこの CDK 入力の代わりにはならない。
- **ローカル開発だけの場合**：§1.2 の `$env:ALLOWED_ORIGINS` を両方の起動シェルで指定し、プロセスを再起動する。AWS 配布は不要。ローカル画面から AWS に接続する場合は、AWS 側にもその画面の明示的な許可が必要。
- **本番**：2026-12-23 時点で未開設。本番の許可先が確定したら `infrastructure/config/cors/prod.txt` を `qa.txt` と同じ形式で作成し、承認済みの本番オリジンだけを Git で管理する。検証値や仮の URL は入れない。以下は検証専用で、ファイル名だけでは AWS 接続先は変わらない。本番の初回構築は専用アカウント・スタック・ログイン設定・署名設定の承認後、別手順で行う。

### 2.1 設定の管理と差分確認（T024、AWS 更新なし）

#### A. 起動・接続先の確認

運用担当者は環境別の承認記録にアカウント、リージョン、変更理由、新旧の許可一覧、復旧値を残す。配布担当者はレビュー済みのブランチを使用する。設定だけのつもりでも、作業ツリーのアプリ変更も一緒に配布されるため `git status` を確認する。

Docker Desktop を起動し、AWS CLI、CDK CLI、Python 3.11、§1.1 の CDK 用仮想環境を用意する。テスト用ダミー認証情報のない**新しい PowerShell 7** でリポジトリを開き、以降は同じシェルでブロック単位に実行する。エラー時は中止する。

```powershell
$ready = $false
$root = (Resolve-Path (git rev-parse --show-toplevel)).Path
$infra = Join-Path $root 'infrastructure'
$cdkPy = (Resolve-Path (Join-Path $root '.venvs/cors-infra/Scripts/python.exe')).Path
$source = Join-Path $infra 'config/cors/qa.txt'
$profileName = 'genuine-dev'
$region = 'ap-northeast-1'
$env:AWS_REGION = $region
$env:AWS_DEFAULT_REGION = $region
$awsArgs = @('--profile',$profileName,'--region',$region,'--no-cli-pager')
git -C $root status -sb
docker version --format '{{.Server.Version}}'
if ($LASTEXITCODE) { throw 'Docker Desktop を起動してください' }
$account = aws sts get-caller-identity @awsArgs --query Account --output text
if ($LASTEXITCODE -or $account -notmatch '^\d{12}$') { throw 'AWS の認証を確認してください' }
if ((Read-Host '承認記録にある検証用 AWS アカウント ID を入力') -cne $account) { throw '接続先不一致' }
```

期限切れなら `aws login --profile genuine-dev` でブラウザー認証後、A から再実行する。プロファイルがない場合は管理者に検証環境の接続方法を確認する。認証情報・セッションファイル・環境変数一覧を共有しない。

#### B. 共有設定の確認（編集は変更時のみ）

1. 新しい端末でもリポジトリから取得した設定を使う。次のコマンドでコミットと内容を確認し、最新の承認記録と照合する。欠落・不一致なら配布を止め、ブランチとコミットを確認する。変更がなければ C へ進む。

```powershell
git -C $root rev-parse HEAD
Get-Content -LiteralPath $source -Encoding utf8 -ErrorAction Stop
```

2. 変更する場合は許可するフロント画面を開き、ブラウザーのコンソールで `location.origin` を確認する。API の URL ではない。`notepad.exe $source` などで開く。認証情報・署名鍵・メールドメインは記載しない。

3. UTF-8 の **1行だけ** で保存する。変数名、引用符、末尾 `/`、パス、コメント、ワイルドカードは書かない。複数の場合は半角カンマで区切る。例（ダミー）：`https://old.example,https://new.example`。一覧は毎回全置換。移行時は新旧を併記して配布・確認し、旧だけを外して再配布する。プレビューも個別承認が必要。
4. **全件削除の例外**：影響と復旧値を確認し、全件削除の承認を得た場合だけ `CLEAR-ALL` の1行を保存する。空欄やファイル欠落はエラー。0件を維持する再配布でも確認が必要。
5. 変更時は理由・対象環境・復旧値を PR に記録してレビューを受ける。承認済みのコミットで A から再開する。合成成果物や認証情報を含む `.local/` は引き続き Git 管理外とする。

#### C. AWS から既存値を引き継ぐ（毎回）

次の処理は CloudFormation の論理 ID から対象を特定し、必要な設定だけを照合する。現行の許可先だけは変更前の確認用に表示する。承認記録の変更前の値と違う、または両サービスが不一致なら止める。メールドメイン変更や[署名鍵の世代交代](../003-optimize-ecs-costs/quickstart.md)は通常の CORS 変更とは分離し、別の承認を取る。過去の手順から CDK 引数を省略したコマンドをそのまま実行しない。

```powershell
$ready = $false
function Get-QASettings {
  $fn = aws cloudformation list-stack-resources @awsArgs --stack-name LambdaStack --query "StackResourceSummaries[?starts_with(LogicalResourceId,'ApiLambda') && ResourceType=='AWS::Lambda::Function'].PhysicalResourceId" --output text
  if ($LASTEXITCODE -or !$fn -or $fn -match '\s') { throw 'API Lambda を特定できません' }
  $api = aws lambda get-function-configuration @awsArgs --function-name $fn --query 'Environment.Variables.{email:ALLOWED_EMAIL_DOMAIN,key:INTERNAL_PROXY_KEY_ID,origins:ALLOWED_ORIGINS}' --output json | ConvertFrom-Json
  if ($LASTEXITCODE -or [string]::IsNullOrWhiteSpace($api.email) -or $api.key -cnotin @('current','next') -or $null -eq $api.origins) { throw 'Lambda の既存設定を確認してください' }
  $td = aws ecs describe-services @awsArgs --cluster PCManagementCluster --services PCManagementService --query 'services[0].taskDefinition' --output text
  if ($LASTEXITCODE -or !$td -or $td -eq 'None') { throw 'ECS サービスを確認してください' }
  $vars = aws ecs describe-task-definition @awsArgs --task-definition $td --query "taskDefinition.containerDefinitions[].environment[?name=='INTERNAL_PROXY_KEY_ID' || name=='ALLOWED_ORIGINS'][]" --output json | ConvertFrom-Json
  if ($LASTEXITCODE -or ($vars | Where-Object name -eq INTERNAL_PROXY_KEY_ID).value -cne $api.key -or ($vars | Where-Object name -eq ALLOWED_ORIGINS).value -cne $api.origins) { throw 'Lambda と ECS の設定不一致' }
  return $api
}
$before = Get-QASettings
"反映前の許可先: $($before.origins)"
```

#### D. 入力検査・合成・差分確認

```powershell
$ready = $false
$target = 'qa'
if (!$before.email -or $before.key -cnotin @('current','next')) { throw 'C からやり直してください' }
$lines = @(Get-Content -LiteralPath $source -Encoding utf8 -ErrorAction Stop)
if ($lines.Count -ne 1 -or [string]::IsNullOrWhiteSpace($lines[0])) { throw '許可一覧の欠落・空・複数行' }
$origins = $lines[0].Trim(' ')
if ($origins -ceq 'CLEAR-ALL') {
  if ((Read-Host "全件削除承認済みの場合のみ CLEAR $target と入力") -cne "CLEAR $target") { throw '全件削除を中止' }
  $origins = ''
} else {
  # 実行時は不正項目を除外するが、通常配布では一つでも不正なら中止する。
  $validator = Join-Path $root 'backend/lambda/src/cors_config.py'
  & $cdkPy -c 'import runpy, sys; check = runpy.run_path(sys.argv[1])["normalize_origin"]; sys.exit(0 if all(check(x) for x in sys.argv[2].split(",")) else 1)' $validator $origins
  if (!$? -or $LASTEXITCODE -ne 0) { throw '許可一覧に無効な項目があります。配布を中止します' }
}
$env:ALLOWED_EMAIL_DOMAIN = $before.email
$out = Join-Path $root ('.local/cors/synth-qa-' + [guid]::NewGuid())
$stacks = @('LambdaStack','EcsStack','--profile',$profileName)
$reviewed = $stacks + @('--app',$out,'--exclusively')
Push-Location $infra
try {
  cdk synth @stacks --app '..\.venvs\cors-infra\Scripts\python.exe app.py' --output $out -c "allowedOrigins=$origins" -c "internalProxyKeyId=$($before.key)" --quiet
  if ($LASTEXITCODE -ne 0) { throw '合成失敗' }
  cdk diff @reviewed --method=template
  if ($LASTEXITCODE -ne 0) { throw '差分確認失敗' }
  $ready = $true
} finally { Pop-Location }
```

ここで一度止める。`$out` の `LambdaStack.template.json` と `EcsStack.template.json` で `ALLOWED_ORIGINS` が承認済みの一覧（全件削除時は空文字列）と一致し、メールドメインと鍵の世代に変更がないことを確認する。監視関数の設定、DB、他環境など承認外の差分があれば配布しない。差分がなければ配布不要。成果物・差分全文は共有しない。入力・コード・接続先が変わったら A からやり直す。

### 2.2 反映（T025、対象環境の配布承認後のみ）

```powershell
if (!$ready -or (Read-Host '検証環境への配布承認後に DEPLOY qa と入力') -cne 'DEPLOY qa') { throw '配布中止' }
$ready = $false
$now = aws sts get-caller-identity @awsArgs --query Account --output text
if ($LASTEXITCODE -or $now -cne $account) { throw '接続先が変わりました' }
$live = Get-QASettings
if ($live.email -cne $before.email -or $live.key -cne $before.key -or $live.origins -cne $before.origins) { throw '現行値が変わりました。再確認してください' }
Push-Location $infra
try {
  cdk deploy @reviewed
  if ($LASTEXITCODE -ne 0) { throw '配布失敗：両スタックの状態を確認' }
} finally { Pop-Location }
```

失敗・中断時は重複実行せず、CloudFormation の両スタックのイベントとロールバック状況を確認する。成功時は次の読み取り専用の確認を行う。

```powershell
foreach ($stack in 'LambdaStack','EcsStack') {
  aws cloudformation describe-stacks @awsArgs --stack-name $stack --query 'Stacks[0].[StackName,StackStatus]' --output table
  if ($LASTEXITCODE) { throw 'スタック確認失敗' }
}
aws ecs describe-services @awsArgs --cluster PCManagementCluster --services PCManagementService --query 'services[0].{desired:desiredCount,running:runningCount,rollout:deployments[].rolloutState}' --output json
if ($LASTEXITCODE) { throw 'サービス確認失敗' }
$after = Get-QASettings
if ($after.origins -cne $origins -or $after.email -cne $before.email -or $after.key -cne $before.key) { throw '反映値不一致' }
Push-Location $infra
try {
  cdk diff @reviewed --method=template --fail
  if ($LASTEXITCODE) { throw '差分あり、または確認失敗' }
} finally { Pop-Location }
```

更新したスタックは `UPDATE_COMPLETE`、ECS は `COMPLETED` で希望数と稼働数が一致、差分は0件が目安。休止中は両方0でもよい。更新中なら完了を待ち、確認だけを再実行する。API の URL は CloudFormation → `LambdaStack` → 出力 → `ApiUrl` で確認する。

## 3. 公開経路の確認と復旧

両スタックの更新完了後、対象の API ベース URL（末尾 `/` なし）を入力する。ECS の直接公開や署名検証の無効化は不要。

```powershell
$base = Read-Host '対象環境の API ベース URL'
$allowed = Read-Host '登録済みの Origin（全件削除時は削除前の Origin）'
foreach ($origin in @($allowed, 'https://not-registered.example')) {
  curl.exe -sS -D - -o NUL -H "Origin: $origin" "$base/"
  curl.exe -sS -D - -o NUL -X OPTIONS -H "Origin: $origin" -H 'Access-Control-Request-Method: GET' -H 'Access-Control-Request-Headers: authorization' "$base/api/pcs"
}
```

登録済みは両応答に一致する許可先があり、OPTIONS は 200。未登録は両応答に許可先がなく、OPTIONS は 400。通常要求の状態コードだけでは判定しない。

通常時は新しいブラウザーセッションで登録済み画面にログインし、PC 一覧を読み取れることを確認する。旧・新の併用後に旧だけを外し、再反映後に両画面を再確認する。全件削除時はログイン成功の確認に代えて、旧許可先すべてで未登録と同じ結果になることを確認する。他環境の許可先が不変であることも記録する。

管理下の未登録画面（API と別オリジン）で新しいブラウザーセッションを開き、開発者ツールのネットワーク記録を開始する。接続先への通信が画面側のポリシーで遮断されていないことを確認し、コンソールで次を実行する。認証情報は使わない。

```javascript
const api = prompt('対象 API のベース URL（末尾 / なし）');
if (!api || new URL(api).origin === location.origin) throw Error('別オリジンの API を指定');
fetch(`${api}/`, {credentials: 'omit'}).catch(console.error);
fetch(`${api}/api/pcs`, {credentials: 'omit', headers: {'X-Cors-Check': '1'}}).catch(console.error);
```

1件目は GET が送られても応答を読み取れないこと、2件目は独自ヘッダーにより OPTIONS が発生し、400 で失敗して `/api/pcs` の GET が送られないことを確認する。コンソールのエラーだけでは合格にしない。

判定差があれば展開を止める。片側だけの更新や設定不一致で C が停止する場合はチェックを外さず、管理者と両スタックの復旧方針を確認する。両側が一致し許可一覧だけを戻す場合は、直前の承認済み一覧から失効した許可先を除いて復旧承認を取り、`qa.txt` に書き戻して §2.1 A から再配布・再検証する。結果と日時を記録し、作業用シェルを閉じる。
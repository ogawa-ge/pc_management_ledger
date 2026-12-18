# 実装後の設定・検証手順（PowerShell）

リポジトリルートで開始する。以下は実装後の手順であり、検証済みの配布記録ではない。例示ドメインは実際に管理する画面のオリジンに置換する。[入力規則](data-model.md)と[応答の判定表](contracts/cors.md)を参照。

## 1. ローカルと自動テスト

Python の開発用仮想環境、既存の AWS モック設定を用意する。CDK の検証には Docker と CDK CLI も必要。新しい PowerShell で実行する。

```powershell
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $py -m pip install -r backend/lambda/requirements.txt -r backend/ecs/requirements.txt -r infrastructure/requirements.txt -r infrastructure/requirements-dev.txt
$env:ALLOWED_ORIGINS = 'http://localhost:3000,http://localhost:3001'
& $py -m pytest -q backend/lambda/tests/test_cors.py
& $py -m pytest -q backend/ecs/tests/test_cors.py
Push-Location infrastructure
& $py -m pytest -q tests/unit/test_cors.py
Pop-Location
git grep -n 'amplifyapp\.com' -- backend/lambda/src/main.py backend/ecs/src/main.py
```

3回ともテスト成功、最後の検索は一致なしが期待値。ローカルの両起動シェルでも同じ変数を設定し、変更のたびに再起動する。単一指定は `http://localhost:3000` のみ。各サービスの起動設定別テストで次を確認する。

- 許可・未許可 × GET・OPTIONS × 2サービスの8件。事前確認では ECS 起動呼び出しが0回。Origin なしの従来動作も比較する。
- 未設定、空、空白のみ、`*,null,https://bad.example/path` は全件拒否。設定モデルの混在例では2件のみ許可。方式違い、ポート違い、類似ドメインは拒否。
- ECS の模擬応答だけに旧許可先を残し、公開応答に許可が出ないことを確認。両方で許可した場合も許可先は1件だけ。

## 2. 検証・本番の設定と差分確認

既存の配布環境ごとに許可一覧を保存し、毎回 `allowedOrigins` として渡す。検証例は `https://qa.example,https://preview.example`、本番例は `https://app.example`。プレビューは個別承認時だけ追加する。未指定・空一覧は既存値の維持ではなく全件拒否となる。

初回は実際の各画面で `location.origin` を確認し、現行の許可先と突き合わせて復旧用に記録する。アカウント・リージョン・スタックが対象環境専用であることを確認できなければ配布しない。既存の他のコンテキスト引数も維持する。

```powershell
Push-Location infrastructure
$origins = Read-Host '対象環境の確認済み許可一覧'
if ([string]::IsNullOrWhiteSpace($origins)) { throw '空一覧の配布を中止' }
cdk synth LambdaStack EcsStack -c "allowedOrigins=$origins"
cdk diff LambdaStack EcsStack -c "allowedOrigins=$origins"
```

合成・差分確認が成功し、API 関数とコンテナだけに同じ設定が入り、他環境・監視関数・DB に変更がないことを確認する。無効な項目は読み飛ばされるため、反映前に全項目を入力規則と照合する。以降は配布承認後に限る。

```powershell
cdk deploy LambdaStack EcsStack -c "allowedOrigins=$origins"
Pop-Location
```

## 3. 公開経路の確認と復旧

両スタックの更新完了後、対象の API ベース URL（末尾 `/` なし）を入力する。ECS の直接公開や署名検証の無効化は不要。

```powershell
$base = Read-Host '対象環境の API ベース URL'
$allowed = Read-Host '登録した画面の Origin'
foreach ($origin in @($allowed, 'https://not-registered.example')) {
  curl.exe -sS -D - -o NUL -H "Origin: $origin" "$base/"
  curl.exe -sS -D - -o NUL -X OPTIONS -H "Origin: $origin" -H 'Access-Control-Request-Method: GET' -H 'Access-Control-Request-Headers: authorization' "$base/api/pcs"
}
```

登録済みは両応答に一致する許可先があり、OPTIONS は 200。未登録は両応答に許可先がなく、OPTIONS は 400。通常要求の状態コードだけでは判定しない。

新しいブラウザーセッションで登録済み画面にログインし、PC 一覧を読み取れることを確認する。管理下の未登録画面では資格情報を渡さず、開発者ツールで事前確認の失敗と本要求が送られないことを確認する。旧・新の併用後に旧だけを外し、再反映後に両画面を再確認する。他環境の許可先が不変であることも記録する。

片側だけの更新や判定差があれば次の環境への展開を止め、直前の承認済み一覧で両スタックの差分確認・再配布・再検証を行う。失効した許可先は復旧用一覧からも除外する。
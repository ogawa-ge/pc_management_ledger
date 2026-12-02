# データモデル: PC管理台帳の画面とナビゲーションの改善

永続スキーマは変更しない。以下は既存データの画面への投影と一時状態であり、テーブルやAPIの新規定義ではない。用語は [ユビキタス言語](../../docs/ubiquitous-language.md) に従う。

| 対象 | 画面で使用する既存情報・関係 |
|---|---|
| セッション／ユーザー | 現在のユーザーと `Admin`／`User` を参照する。画面表示による認可の追加はしない。[認証契約](../004-google-workspace-login/contracts/api.md) を優先する |
| PC | `pcId` を管理番号および詳細・返却URLの識別子とする。全PC一覧では API が解決する `ownerName`（未割り当てと不明なユーザーを区別）と `model` を表示する。[Issue #33 の契約](../33-fix-pc-list-and-detail/contracts/api.md) と [画面契約](contracts/ui.md) を参照。ステータスは既存の表示名に変換し、未使用PC一覧では `Unused` で絞り込む |
| オーナー候補 | 候補ユーザーの `userId` を `ownerId` として登録先に使用する。一般ユーザーは本人、管理者は選択した候補。[オーナー候補契約](../002-fix-owner-user-dropdown/contracts/api.md) を参照 |

参照元: [PCの既存データモデル](../001-pc-management/data-model.md)、[スペック抽出契約](../002-ai-pc-info-extraction/contracts/api.md)、[フロントのPC型](../../frontend/src/types/pc.ts)、[登録画面](../../frontend/src/app/pcs/register/page.tsx)、[返却画面](../../frontend/src/app/pcs/%5BpcId%5D/return/page.tsx)。旧契約と現行コードの差異はこのIssueで解消しない。

## 登録入力

`登録入力` は [登録画面](../../frontend/src/app/pcs/register/page.tsx) の個別の文字列状態をこの文書でまとめて指す論理名であり、コード上の型や API のオブジェクト名ではない。[既存クライアント](../../frontend/src/services/pc-api.ts) の `parseSpecs` と `registerPC` への引き渡しを以下に示す。抽出結果は既存どおり編集できる。

| 項目 | 画面での既存制約 | 引き渡し先 |
|---|---|---|
| `登録入力.terminalOutput` | 貼り付け入力欄。抽出を実行する場合のみ、空白だけではなく JSON として解析できること。手入力での登録には不要 | `parseSpecs` の `specsText`。登録には渡さない |
| `登録入力.pcName` | PC名。登録時必須 | `registerPC` の `specs.pcName` |
| `登録入力.os` | OS。登録時必須 | `registerPC` の `specs.os` |
| `登録入力.cpu` | CPU。登録時必須 | `registerPC` の `specs.cpu` |
| `登録入力.memory` | メモリ（GB）。登録時必須。抽出結果の反映時は数値に変換できる値を小数第1位まで表示 | `registerPC` の `specs.memory` |
| `登録入力.storage` | ストレージ（GB）。登録時必須。抽出結果の反映時は数値に変換できる値を小数第1位まで表示 | `registerPC` の `specs.storage` |
| `登録入力.manufacturer` | メーカー。任意 | `registerPC` の `specs.manufacturer` |
| `登録入力.model` | モデル。画面上で必須。空欄または空白だけの場合は登録せず、抽出で取得できない場合は手入力を案内する | 前後の空白を除去して `registerPC` の `specs.model` に渡す。登録 API の契約は変更しない |
| `登録入力.gpu` | GPU。任意 | `registerPC` の `specs.gpu` |
| `登録入力.ownerId` | 登録時必須。一般ユーザーは本人のセッションID、管理者は取得済みのオーナー候補から選択 | `registerPC` の `ownerId`。`User.userId` → `PC.ownerId` の参照関係を維持 |

## 返却入力

`ReturnFormData` は [返却画面](../../frontend/src/app/pcs/%5BpcId%5D/return/page.tsx) の既存型。対象の `PC.pcId` はURLから取得し、フォームの入力項目には含めない。保存とステータス更新は既存処理に委ねる。

| 項目 | 画面での既存制約 | 引き渡し先 |
|---|---|---|
| `ReturnFormData.returnReason` | 返却理由。必須のテキスト欄 | `returnPC` の `returnData.returnReason` |
| `ReturnFormData.pcStatusAtReturn` | PCの状態。選択必須。値は `良好`、`軽微な傷`、`動作不良`、`その他`。初期値の空文字は未選択であり、選択値には含めない | `returnPC` の `returnData.pcStatusAtReturn` |

## 表示状態の遷移

- **一覧**: 読み込み → 必要に応じて起動待ち → データあり／0件／取得失敗。正常な空配列だけが0件。待機中の表示は終端で解除する。明示的な再試行は既存の操作がある場合に限る。
- **登録・返却**: 入力中 → 入力不備なら該当欄を案内（送信なし）、有効なら送信中 → 必要に応じて起動待ち／処理待ち → 成功または失敗。失敗後は既存の再操作条件に従う。登録は成功表示後に一覧へ遷移し、返却は成功表示とフォーム初期化を維持する。
- **画面離脱**: 戻りリンクは入力を登録・返却に遷移させない。押下前に確定操作で開始済みの処理を取り消す、という意味ではない。
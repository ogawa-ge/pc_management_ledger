---
description: "Issue #8 の実装・検証タスク"
---

# タスク: PC管理台帳の画面とナビゲーションの改善

**入力**: [仕様](spec.md)、[実装計画](plan.md)、[調査](research.md)、[データモデル](data-model.md)、[画面契約](contracts/ui.md)、[検証手順](quickstart.md)

**形式**: `- [ ] T001 [P?] [USn?] 説明`。`[P]` は先行条件を満たした後、別ファイルを担当して並行作業できるタスク。`[USn]` はストーリー別フェーズにのみ付ける。

**範囲**: 既存5画面とその表示部品のみ。Issue #33 のPC詳細画面・管理者操作は対象外で、両一覧の詳細リンクと詳細からの返却導線を維持する。API契約・保存スキーマ・認証認可・登録返却の業務ルール・Gemini抽出・バックエンド起動停止条件は変更しない。新しい依存・定期取得・API先読み・業務画面は追加しない。

**今回の検証方針**: 画面契約と既存コードを照合し、型チェック・ビルドと画面表示・キーボード・導線・状態表示を確認する。実認証・実APIの保存結果・通信障害の原因調査はUI受け入れの対象外。架空応答はブラウザー内で完結させる。未確認のUI条件を合格とは扱わず、UI以外の別Issueを作成しない。

## フェーズ1 — セットアップ

- [X] T001 `D:/workspace/pc_management_ledger/.specify/memory/constitution.md` と `D:/workspace/pc_management_ledger/docs/ubiquitous-language.md` を照合し、変更範囲・命名・既存用語を確認する。`D:/workspace/pc_management_ledger/frontend/package-lock.json` に従い、Node.js 20.9 以上で `npm ci` を実行する。

## フェーズ2 — 共通基盤（全ストーリーの前提）

- [X] T003 [P] `D:/workspace/pc_management_ledger/frontend/src/app/globals.css` に対象画面のルートクラス配下の標準CSSを定義する。見出し・説明・主要／補助操作・フォーム欄の階層、フォーカス表示、長い表示名やコマンドの折り返し、表領域のみの横スクロールを整える。Tailwindの追加や既存の非対象画面へのスタイル変更はしない（FR-001/002/004/006）。
- [X] T004 [P] `D:/workspace/pc_management_ledger/frontend/src/components/ecs-loading-state.tsx` と `D:/workspace/pc_management_ledger/frontend/src/components/ecs-loading-state.css` に、対象画面が明示的に選べる非遮蔽の待機表示を追加する。既存フックと再試行の通知を使い、起動待ち／処理待ちを日本語で区別し、ライブ領域で毎秒のカウントダウンを読み上げない。既定の表示と再試行の挙動は変更しない（FR-005/006）。

## フェーズ3 — US1: ログインしてPC一覧を確認する（P1・MVP）

**独立テスト**: 未認証のログイン画面の案内と操作、認証済み一覧の管理番号・ステータス・表示可能なロール別操作を読める。ログイン失敗時の日本語案内と一覧の読み込み・0件・取得失敗を区別できる。Google認証の成功は判定しない。

- [X] T005 [P] [US1] UI検証: `D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/contracts/ui.md` の `/login` 契約を、`D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` §2–3 の案内・ログイン失敗表示・両幅のキーボード操作で照合する。実ログインの完了は判定しない。
- [X] T006 [P] [US1] UI検証: `D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/contracts/ui.md` の `/pcs` 契約を、`D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` §2–3 の対象版の5列・確認可能なロール別表示・両幅での表移動・一覧3状態で照合する。
- [X] T007 [P] [US1] `D:/workspace/pc_management_ledger/frontend/src/app/login/page.tsx` に共通スタイルを適用し、台帳名、会社のGoogleアカウント案内、ログインボタンを区別する。失敗は利用者向けの日本語で案内し、既存の再操作と成功時の `/pcs` 遷移を維持する。戻りリンクは追加しない（FR-001/005/006）。
- [X] T008 [P] [US1] `D:/workspace/pc_management_ledger/frontend/src/app/pcs/page.tsx` に共通スタイルを適用し、契約の5列を名前付き・キーボードで移動可能な表領域で表示する。`PC.pcId` と `PC.status` は [データモデル](data-model.md) のPC行に従って表示し、同文書のセッション／ユーザー行の `User.role` を使うロール表示・既存操作条件を保持する。PC新規登録と未使用PC一覧はボタンを入れ子にしないリンクにし、ログアウト・詳細リンクは維持、TOPへの自己参照リンクは追加しない（FR-001/002/006）。
- [X] T009 [US1] `D:/workspace/pc_management_ledger/frontend/src/app/pcs/page.tsx` で見出し・主要操作を全状態で残し、取得中、起動待ち、正常な空配列、取得失敗を日本語で区別する。既存 `getPCs`・再試行操作と非遮蔽の待機表示を使い、成功・失敗・タイムアウトで待機を解除する。内部エラー原文を表示しない（FR-005）。

**確認の扱い**: T005–T006 は対象ブランチをローカルで起動し、架空応答でUIを確認済み（§5）。検証URLの6列表示は対象版の判定に流用しない。

**T008 の回帰防止**: API が返す `ownerName` を使い、未割り当てと不明なユーザーを区別する。モデル名は取り込み後と同じ `formatSpecValue(pc.model)` を用い、旧 `modelName` 参照へ戻さない。

## フェーズ4 — US2: 機能画面から全PC一覧へ戻る（P1）

**独立テスト**: 認証済みの新しいタブから未使用PC一覧・PC登録・PC返却へ直接入り、1操作で `/pcs` へ戻れる。未保存フォームからはPOSTされず、未使用PC一覧の0件・取得失敗時も戻れる。

- [X] T010 [P] [US2] UI検証: `D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/contracts/ui.md` の `/pcs/unused` 契約を、`D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` §2–3 の直接遷移、既存10列・両幅・キーボード、一覧3状態で照合する。利用者報告の直接遷移・戻り、架空行による両幅の列・フォーカス・横移動、模擬応答での3状態を確認済み（§5）。
- [X] T011 [P] [US2] 改修後の検証手順: `D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/contracts/ui.md` の `/pcs/register` 契約の戻り導線について、`D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` §2 に従い直接開き、未送信入力から戻る際の登録POST不発生を確認する手順を用意する。
- [X] T012 [P] [US2] 改修後の検証手順: `D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/contracts/ui.md` の `/pcs/{pcId}/return` 契約の戻り導線について、`D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` §2 に従い直接開き、未送信入力から戻る際の返却POST不発生を確認する手順を用意する。
- [X] T013 [US2] `D:/workspace/pc_management_ledger/frontend/src/components/pc-list-back-link.tsx` に共通の「全PC一覧へ戻る」を実装する。`next/link` で `/pcs` に固定し、`prefetch={false}` と共通の補助操作スタイルを使う。履歴・フォーム送信・開始済み処理の取り消しから独立させる（FR-003）。
- [X] T014 [P] [US2] `D:/workspace/pc_management_ledger/frontend/src/app/pcs/unused/page.tsx` に共通スタイルと戻りリンクを適用し、全状態で見出し・導線を残す。`PC.pcId` の管理番号と `PC.status` の対象フィルターは [データモデル](data-model.md) のPC行に従う。既存 `getPCs('Unused', …)` と再試行通知を再利用し、読み込み／起動待ち、正常な空配列、失敗を日本語で区別し、終端で待機を解除する。契約の10列・既存リンクを維持し、名前付きの表領域内でキーボードによる左右移動を可能にする（FR-001/002/003/005/006）。
- [X] T015 [P] [US2] `D:/workspace/pc_management_ledger/frontend/src/app/pcs/register/page.tsx` のページ見出しに共通スタイルを適用し、共通の戻りリンクをフォーム外に置く。直接アクセスでも入力内容を送信せず `/pcs` に戻れるようにする（FR-001/003）。
- [X] T016 [P] [US2] `D:/workspace/pc_management_ledger/frontend/src/app/pcs/[pcId]/return/page.tsx` のページ見出しに共通スタイルを適用し、共通の戻りリンクをフォーム外に置く。直接アクセスでも入力内容を送信せず `/pcs` に戻れるようにする（FR-001/003）。

**確認の扱い**: T010 のUI確認と T011–T012 の戻り手順は §2・§5 に記録済み。全画面を横断する未確認条件は T022 に残す。

## フェーズ5 — US3: 登録・返却の入力と処理結果を見分ける（P2）

**独立テスト**: 直接開いた登録・返却画面で本人表示・代理登録先・入力ラベル・確定と戻りの区別・必須欄エラー・処理失敗・架空応答による成功表示を確認できる。実保存は行わない。両一覧の3状態も文言で区別できる。

- [X] T017 [P] [US3] UI検証: `D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/contracts/ui.md` の `/pcs/register` 契約について、`D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` §2–3 で本人表示・管理者の代理登録先UI、抽出結果の編集と手入力、未入力でPOSTなし、架空の処理失敗・成功応答の表示と遷移、両幅・キーボードを照合する。実登録は行わない。
- [X] T018 [P] [US3] UI検証: `D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/contracts/ui.md` の `/pcs/{pcId}/return` 契約について、`D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` §2–3 で架空の管理番号・入力欄、未入力でPOSTなし、処理失敗、架空成功応答の表示・初期化、両幅・キーボードを照合する。実返却は行わない。
- [X] T019 [P] [US3] `D:/workspace/pc_management_ledger/frontend/src/app/pcs/register/page.tsx` で各欄とラベルを関連付け、確定を「PCを登録」とする。`登録入力.terminalOutput`・`登録入力.pcName`・`登録入力.os`・`登録入力.cpu`・`登録入力.memory`・`登録入力.storage`・`登録入力.manufacturer`・`登録入力.model`・`登録入力.gpu`・`登録入力.ownerId` は [データモデルの登録入力](data-model.md#登録入力) の各項目の制約と引き渡し先に従い、`User.userId` → `PC.ownerId` および `User.role` は同文書のオーナー候補行とセッション／ユーザー行に従う。既存制約を維持し、日本語の項目エラーを関連付ける。候補取得・抽出・送信の待機や失敗を文言で区別し、内部応答を表示せず、保存・抽出から手入力への切り替え・成功後の `/pcs` 遷移を維持する（FR-001/004/005/006）。
- [X] T020 [P] [US3] `D:/workspace/pc_management_ledger/frontend/src/app/pcs/[pcId]/return/page.tsx` で対象管理番号を示し、各欄とラベルを関連付け、確定を「返却を確定する」とする。`PC.pcId` は [データモデル](data-model.md) のPC行、`ReturnFormData.returnReason`・`ReturnFormData.pcStatusAtReturn` は [データモデルの返却入力](data-model.md#返却入力) の各項目の制約と引き渡し先に従う。既存制約を維持した日本語の項目エラー、待機、処理失敗を区別し、既存の返却処理・成功表示・フォーム初期化を維持する。内部応答は表示せず、認証・認可は変更しない（FR-001/004/005/006）。

**確認の扱い**: T017–T018 は対象ブランチの架空Admin/Userセッションと成功／失敗応答でUIを確認済み（§5）。両フォームの待機を終端で解除し、戻りリンクを覆わないという実装要件は維持する。

**T019–T020 の回帰防止**: 登録ではモデル名が空欄・空白のみなら送信せず、抽出で取得できなければ手入力を案内し、有効な値は前後の空白を除去して送信する。返却では既存のセッション由来のユーザーIDを `returnPC` に渡し、取り込み済みの認証ヘッダーと管理番号のエンコードを維持する。

## フェーズ6 — 横断確認・仕上げ

- [X] T021 `D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` §1 に従い、変更後の `tsc --noEmit --incremental false` と `npm run build` をローカルで実行し、結果を記録する。
- [X] T022 UI受け入れ: 対象版の画面で `/login` と `D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` §2–3 の SC-001〜004 の表示・キーボード・導線・架空応答での状態表示・余分な送信の有無を確認する。実認証・実保存・通信障害の原因調査は含めない。改修前との比較も不要。
- [X] T023 T022 のUI条件別の合格・不合格・未確認と対象版を `D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` に記録する。差し替えはブラウザー内で解除し、実データは作らない。UI以外の別Issueは作成しない。

## 依存関係と並行実行例

- **今回の実施順**: T001 → T003–T004 → T007–T009 と T013–T016 → T019–T020 → T021。T005–T006、T010、T017–T018、T022–T023 のUI条件は対象ブランチのローカル画面と架空応答で確認済み。T011–T012 の手順も作成済み。US1 と US2 は独立して実装でき、US3 のフォーム改修は US2 の同一ファイル編集後に行う。
- **共通基盤**: T003 と T004 を並行する。
- **US1**: T007 と T008 を並行する。T009 は T008 の後。
- **US2**: T013 を作成後、T014〜T016 を別担当で並行する。
- **US3**: T019 は T015 の後、T020 は T016 の後に着手でき、両フォームの実装を並行できる。

## 段階的な提供

1. **MVP**: ログインと全PC一覧の表示を実装する。
2. **P1**: 未使用PC一覧と、3画面から全PC一覧へ戻る導線を実装する。
3. **全範囲**: フォームを整え、型チェック・ビルドと5画面のUI確認を行う。既存業務の実API正常系は受け入れ対象外とする。
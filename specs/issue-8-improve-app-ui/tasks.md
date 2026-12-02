---
description: "Issue #8 の実装・検証タスク"
---

# タスク: PC管理台帳の画面とナビゲーションの改善

**入力**: [仕様](spec.md)、[実装計画](plan.md)、[調査](research.md)、[データモデル](data-model.md)、[画面契約](contracts/ui.md)、[検証手順](quickstart.md)

**形式**: `- [ ] T001 [P?] [USn?] 説明`。`[P]` は先行条件を満たした後、別ファイルを担当して並行作業できるタスク。`[USn]` はストーリー別フェーズにのみ付ける。

**範囲**: 既存5画面とその表示部品のみ。Issue #33 のPC詳細画面・管理者操作は対象外で、両一覧の詳細リンクと詳細からの返却導線を維持する。API契約・保存スキーマ・認証認可・登録返却の業務ルール・Gemini抽出・バックエンド起動停止条件は変更しない。新しい依存・定期取得・API先読み・業務画面は追加しない。

**今回の検証方針**: 画面契約と既存コードを照合して実装し、変更後にローカルで型チェックとビルドを行う。ブラウザーや実 API を使う動作検証は、利用可能な機能が揃うまで延期する。延期タスクは未完了のまま残し、実装・静的確認の先行条件にしない。成功基準は変更せず、未実施を合格として扱わない。

## フェーズ1 — セットアップ

- [X] T001 `D:/workspace/pc_management_ledger/.specify/memory/constitution.md` と `D:/workspace/pc_management_ledger/docs/ubiquitous-language.md` を照合し、変更範囲・命名・既存用語を確認する。`D:/workspace/pc_management_ledger/frontend/package-lock.json` に従い、Node.js 20.9 以上で `npm ci` を実行する。
- [X] T002 未変更版をローカルで型チェック・ビルドし、`D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` §4 に結果を記録する。検証環境での変更前の動作確認は T022 に延期する。

## フェーズ2 — 共通基盤（全ストーリーの前提）

- [X] T003 [P] `D:/workspace/pc_management_ledger/frontend/src/app/globals.css` に対象画面のルートクラス配下の標準CSSを定義する。見出し・説明・主要／補助操作・フォーム欄の階層、フォーカス表示、長い表示名やコマンドの折り返し、表領域のみの横スクロールを整える。Tailwindの追加や既存の非対象画面へのスタイル変更はしない（FR-001/002/004/006）。
- [X] T004 [P] `D:/workspace/pc_management_ledger/frontend/src/components/ecs-loading-state.tsx` と `D:/workspace/pc_management_ledger/frontend/src/components/ecs-loading-state.css` に、対象画面が明示的に選べる非遮蔽の待機表示を追加する。既存フックと再試行の通知を使い、起動待ち／処理待ちを日本語で区別し、ライブ領域で毎秒のカウントダウンを読み上げない。既定の表示と再試行の挙動は変更しない（FR-005/006）。

## フェーズ3 — US1: ログインしてPC一覧を確認する（P1・MVP）

**独立テスト**: 未認証から会社のGoogleアカウントでログインし、`/pcs` に遷移して管理番号・ステータス・権限に応じた操作を読める。ログインに失敗しても日本語の案内を読み、再操作できる。全PC一覧の読み込み・0件・取得失敗を区別できる。

- [ ] T005 [P] [US1] 実装前検証: `D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/contracts/ui.md` の `/login` 契約を、`D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` §2–3 の正常ログイン・ログイン失敗および両幅のキーボード確認で照合する。
- [ ] T006 [P] [US1] 実装前検証: `D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/contracts/ui.md` の `/pcs` 契約を、`D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` §2–3 の5列・ロール別操作・両幅での表移動・一覧3状態で照合する。
- [X] T007 [P] [US1] `D:/workspace/pc_management_ledger/frontend/src/app/login/page.tsx` に共通スタイルを適用し、台帳名、会社のGoogleアカウント案内、ログインボタンを区別する。失敗は利用者向けの日本語で案内し、既存の再操作と成功時の `/pcs` 遷移を維持する。戻りリンクは追加しない（FR-001/005/006）。
- [X] T008 [P] [US1] `D:/workspace/pc_management_ledger/frontend/src/app/pcs/page.tsx` に共通スタイルを適用し、契約の5列を名前付き・キーボードで移動可能な表領域で表示する。`PC.pcId` と `PC.status` は [データモデル](data-model.md) のPC行に従って表示し、同文書のセッション／ユーザー行の `User.role` を使うロール表示・既存操作条件を保持する。PC新規登録と未使用PC一覧はボタンを入れ子にしないリンクにし、ログアウト・詳細リンクは維持、TOPへの自己参照リンクは追加しない（FR-001/002/006）。
- [X] T009 [US1] `D:/workspace/pc_management_ledger/frontend/src/app/pcs/page.tsx` で見出し・主要操作を全状態で残し、取得中、起動待ち、正常な空配列、取得失敗を日本語で区別する。既存 `getPCs`・再試行操作と非遮蔽の待機表示を使い、成功・失敗・タイムアウトで待機を解除する。内部エラー原文を表示しない（FR-005）。

**確認の扱い**: T005–T006 は延期。ログインと全PC一覧の受け入れ確認は T022 で行う。

**T008 の回帰防止**: API が返す `ownerName` を使い、未割り当てと不明なユーザーを区別する。モデル名は取り込み後と同じ `formatSpecValue(pc.model)` を用い、旧 `modelName` 参照へ戻さない。

## フェーズ4 — US2: 機能画面から全PC一覧へ戻る（P1）

**独立テスト**: 認証済みの新しいタブから未使用PC一覧・PC登録・PC返却へ直接入り、1操作で `/pcs` へ戻れる。未保存フォームからはPOSTされず、未使用PC一覧の0件・取得失敗時も戻れる。

- [ ] T010 [P] [US2] 実装前検証: `D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/contracts/ui.md` の `/pcs/unused` 契約を、`D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` §2–3 の直接遷移、既存10列・両幅・キーボード、一覧3状態で照合する。
- [ ] T011 [P] [US2] 実装前検証: `D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/contracts/ui.md` の `/pcs/register` 契約の戻り導線について、`D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` §2 に従い直接開き、未送信入力から戻る際の登録POST不発生を確認する手順を用意する。
- [ ] T012 [P] [US2] 実装前検証: `D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/contracts/ui.md` の `/pcs/{pcId}/return` 契約の戻り導線について、`D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` §2 に従い直接開き、未送信入力から戻る際の返却POST不発生を確認する手順を用意する。
- [X] T013 [US2] `D:/workspace/pc_management_ledger/frontend/src/components/pc-list-back-link.tsx` に共通の「全PC一覧へ戻る」を実装する。`next/link` で `/pcs` に固定し、`prefetch={false}` と共通の補助操作スタイルを使う。履歴・フォーム送信・開始済み処理の取り消しから独立させる（FR-003）。
- [X] T014 [P] [US2] `D:/workspace/pc_management_ledger/frontend/src/app/pcs/unused/page.tsx` に共通スタイルと戻りリンクを適用し、全状態で見出し・導線を残す。`PC.pcId` の管理番号と `PC.status` の対象フィルターは [データモデル](data-model.md) のPC行に従う。既存 `getPCs('Unused', …)` と再試行通知を再利用し、読み込み／起動待ち、正常な空配列、失敗を日本語で区別し、終端で待機を解除する。契約の10列・既存リンクを維持し、名前付きの表領域内でキーボードによる左右移動を可能にする（FR-001/002/003/005/006）。
- [X] T015 [P] [US2] `D:/workspace/pc_management_ledger/frontend/src/app/pcs/register/page.tsx` のページ見出しに共通スタイルを適用し、共通の戻りリンクをフォーム外に置く。直接アクセスでも入力内容を送信せず `/pcs` に戻れるようにする（FR-001/003）。
- [X] T016 [P] [US2] `D:/workspace/pc_management_ledger/frontend/src/app/pcs/[pcId]/return/page.tsx` のページ見出しに共通スタイルを適用し、共通の戻りリンクをフォーム外に置く。直接アクセスでも入力内容を送信せず `/pcs` に戻れるようにする（FR-001/003）。

**確認の扱い**: T010–T012 は延期。戻り導線と未使用PC一覧の受け入れ確認は T022 で行う。

## フェーズ5 — US3: 登録・返却の入力と処理結果を見分ける（P2）

**独立テスト**: 直接開いたフォームで自己登録・代理登録・返却を行い、入力ラベル・確定と戻りの区別・必須欄エラー・処理失敗・既存の成功結果を確認できる。両一覧の3状態も文言で区別できる。

- [ ] T017 [P] [US3] 実装前検証: `D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/contracts/ui.md` の `/pcs/register` 契約について、`D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` §2–3 で自己登録・代理登録、抽出結果の編集と手入力、未入力でPOSTなし、処理失敗、両幅・キーボードを照合する。
- [ ] T018 [P] [US3] 実機検証（延期）: `D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/contracts/ui.md` の `/pcs/{pcId}/return` 契約について、`D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` §2–3 で本人所有のPCの返却、未入力でPOSTなし、処理失敗、両幅・キーボードを照合する。正常系は T022 で判定する。T002 の型チェック・ビルドは正常系の動作を保証しない。
- [X] T019 [P] [US3] `D:/workspace/pc_management_ledger/frontend/src/app/pcs/register/page.tsx` で各欄とラベルを関連付け、確定を「PCを登録」とする。`登録入力.terminalOutput`・`登録入力.pcName`・`登録入力.os`・`登録入力.cpu`・`登録入力.memory`・`登録入力.storage`・`登録入力.manufacturer`・`登録入力.model`・`登録入力.gpu`・`登録入力.ownerId` は [データモデルの登録入力](data-model.md#登録入力) の各項目の制約と引き渡し先に従い、`User.userId` → `PC.ownerId` および `User.role` は同文書のオーナー候補行とセッション／ユーザー行に従う。既存制約を維持し、日本語の項目エラーを関連付ける。候補取得・抽出・送信の待機や失敗を文言で区別し、内部応答を表示せず、保存・抽出から手入力への切り替え・成功後の `/pcs` 遷移を維持する（FR-001/004/005/006）。
- [X] T020 [P] [US3] `D:/workspace/pc_management_ledger/frontend/src/app/pcs/[pcId]/return/page.tsx` で対象管理番号を示し、各欄とラベルを関連付け、確定を「返却を確定する」とする。`PC.pcId` は [データモデル](data-model.md) のPC行、`ReturnFormData.returnReason`・`ReturnFormData.pcStatusAtReturn` は [データモデルの返却入力](data-model.md#返却入力) の各項目の制約と引き渡し先に従う。既存制約を維持した日本語の項目エラー、待機、処理失敗を区別し、既存の返却処理・成功表示・フォーム初期化を維持する。内部応答は表示せず、認証・認可は変更しない（FR-001/004/005/006）。

**確認の扱い**: T017–T018 は延期。登録・返却・一覧の受け入れ確認は T022 で行う。両フォームの待機を終端で解除し、戻りリンクを覆わないという実装要件は維持する。

**T019–T020 の回帰防止**: 登録ではモデル名が空欄・空白のみなら送信せず、抽出で取得できなければ手入力を案内し、有効な値は前後の空白を除去して送信する。返却では既存のセッション由来のユーザーIDを `returnPC` に渡し、取り込み済みの認証ヘッダーと管理番号のエンコードを維持する。

## フェーズ6 — 横断確認・仕上げ

- [X] T021 `D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` §1 に従い、変更後の `tsc --noEmit --incremental false` と `npm run build` をローカルで実行し、結果を記録する。
- [ ] T022 **延期**: 非本番の検証環境で、機能が利用可能になった時点で変更前の基準結果を記録し、変更後の `/login` と `D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` §2–3 の SC-001〜004、待機解除、アクセス制御、余分な送信の有無を確認する。変更前の結果を取得できなければ未実施とし、推定で補わない。正常系は応答を差し替えない。
- [ ] T023 **延期**: T022 のケース別結果を `D:/workspace/pc_management_ledger/specs/issue-8-improve-app-ui/quickstart.md` に記録する。既存の返却失敗は SC-003 を未達とし、別Issueへの追跡先を残す。検証後は応答差し替えを解除し、架空データを片付ける。

## 依存関係と並行実行例

- **今回の実施順**: T001–T002 → T003–T004 → T007–T009 と T013–T016 → T019–T020 → T021。T005–T006、T010–T012、T017–T018 は実機確認として延期し、T022–T023 にまとめて扱う。US1 と US2 は独立して実装でき、US3 のフォーム改修は US2 の同一ファイル編集後に行う。
- **共通基盤**: T003 と T004 を並行する。
- **US1**: T007 と T008 を並行する。T009 は T008 の後。
- **US2**: T013 を作成後、T014〜T016 を別担当で並行する。
- **US3**: T019 は T015 の後、T020 は T016 の後に着手でき、両フォームの実装を並行できる。

## 段階的な提供

1. **MVP**: ログインと全PC一覧の表示を実装する。
2. **P1**: 未使用PC一覧と、3画面から全PC一覧へ戻る導線を実装する。
3. **全範囲**: フォームを整え、型チェックとビルドを行う。5画面と既存業務の実機検証は延期扱いとする。
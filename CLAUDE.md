# dotfiles - Claude Code ガイド

macOS 開発環境用の dotfiles リポジトリ。vim、tmux、zsh、Claude Code の設定を管理。すべてホームディレクトリからシンボリックリンクで参照。

## 事実確認と情報源

- 情報源を自ら確認し、憶測を事実として述べない
- **以下の場合は自動的に Web 調査を実施**:
  - 時間依存情報（バージョン、API、セキュリティ、ベストプラクティス）
  - 設計・実装方針の判断が必要な場合（他の選択肢・事例の確認）
  - 確信がない情報

## プロジェクト固有のルール

### カラースキーム統一
- すべてのツールでオレンジ/アンバー系（ANSI 色 172-215）に統一
- Vim: カスタム desert テーマ（オレンジハイライト）
- Tmux: colour208 のステータスバー
- Lazygit: オレンジ系カラースキーム

### シンボリックリンク構造
- 設定ファイルは `~/dotfiles/` から `~/` へリンク（**例外: `~/.zshrc` はリンクにせず、`~/dotfiles/.zshrc` を `source` する**。「Zsh (.zshrc)」の項を参照）
- 変更は必ずリポジトリ内のファイルに対して実行
- リンク切れに注意（特に Claude Code 関連）

## よく使うコマンド

### 初期セットアップ
```bash
# シンボリックリンク作成（ホームディレクトリにクローン後）
ln -sf ~/dotfiles/.vimrc ~/.vimrc
ln -sf ~/dotfiles/.tmux.conf ~/.tmux.conf
ln -s ~/.vimrc ~/.ideavimrc
# ~/.zshrc はリンクにしない（実ファイルのまま）。共通設定は ~/dotfiles/.zshrc に置き、~/.zshrc から source する
# この Mac 固有の設定（トークン・パス・gcloud / dotnetup などインストーラの追記）は ~/.zshrc 側に書く
[ -L ~/.zshrc ] && rm ~/.zshrc  # 旧方式（リンク）だったときは、先に外す（中身は dotfiles 側にある）
grep -qs 'dotfiles/.zshrc' ~/.zshrc || echo '[ -f ~/dotfiles/.zshrc ] && source ~/dotfiles/.zshrc' >> ~/.zshrc
# tmux/scripts/ はディレクトリごとリンクする（.tmux.conf が ~/.tmux/scripts/ を参照。スクリプトが増えてもリンクの追加は不要）
# 旧方式（ファイルごとのリンク）で ~/.tmux/scripts が実ディレクトリのときは、先に退避する: mv ~/.tmux/scripts ~/.tmux/scripts.bak
mkdir -p ~/.tmux
ln -sfn ~/dotfiles/tmux/scripts ~/.tmux/scripts
ln -sf ~/dotfiles/claude/agents ~/.claude/agents
ln -sf ~/dotfiles/claude/commands ~/.claude/commands
ln -sf ~/dotfiles/claude/scripts ~/.claude/scripts
ln -sf ~/dotfiles/claude/skills ~/.claude/skills
ln -sf ~/dotfiles/claude/hooks ~/.claude/hooks
ln -sf ~/dotfiles/claude/icons/claude-ai-icon.png ~/.claude/icons/claude-ai-icon.png
ln -sf ~/dotfiles/claude/settings.json ~/.claude/settings.json
ln -sf ~/dotfiles/claude/CLAUDE.md ~/.claude/CLAUDE.md
ln -sf ~/dotfiles/claude/commands ~/.codex/prompts
ln -sf ~/dotfiles/claude/skills ~/.codex/skills
mkdir -p ~/Library/Application\ Support/lazygit
ln -sf ~/dotfiles/lazygit/config.yml ~/Library/Application\ Support/lazygit/config.yml
mkdir -p ~/Library/Application\ Support/com.mitchellh.ghostty
ln -sf ~/dotfiles/ghostty/config ~/Library/Application\ Support/com.mitchellh.ghostty/config
```

### Vim プラグインセットアップ
```bash
mkdir -p ~/.vim/bundle
git clone git@github.com:Shougo/neobundle.vim.git ~/.vim/bundle/neobundle.vim
# vim 起動後に :NeoBundleInstall を実行
```

### Tmux プラグインセットアップ
TPM（Tmux Plugin Manager）で管理。初回のみ手動でクローン：
```bash
git clone https://github.com/tmux-plugins/tpm ~/.tmux/plugins/tpm
```
その後 tmux 内で `Ctrl-t I`（大文字 I）でプラグインをインストール。

**主要キー**:
- `Ctrl-t I` → プラグインインストール
- `Ctrl-t U` → プラグインアップデート
- `Ctrl-t Alt-u` → 不要プラグイン削除

### 依存関係インストール
```bash
brew install coreutils                    # GNU coreutils（gtimeout で使用）
brew install reattach-to-user-namespace  # tmux クリップボード連携
brew install lazygit                      # Git UI（Ctrl-t g で起動）
brew install terminal-notifier            # Claude Code 通知（フック用）
brew install ical-buddy                   # sidebar の「次の予定」カード（Mac のカレンダー。無くても他は動く）
brew install qrencode                       # sidebar の W で、スマホ用 WEB の URL の QR コードを出す（無くても、コピーだけは動く）
brew install --cask swiftbar            # Mac のメニューバーに Agent の状態を出す（tmux/swiftbar/。無くても他は動く）
go get -u github.com/Code-Hex/battery/cmd/battery  # バッテリー情報表示
```

## コアファイルとキーバインド

### Vim (.vimrc)
- `jj` → ノーマルモードへ
- `;` → コマンドモード (`:` の代替)
- `<Space>j/k` → ページ送り/戻し
- `<Esc><Esc>` → 検索ハイライト解除
- 保存時に行末空白を自動削除
- カスタム desert テーマ（オレンジハイライト）

### Tmux (.tmux.conf)
**プレフィックス**: `Ctrl-t`（`Ctrl-b` から変更）

**主要キーバインド**:
- `Ctrl-t |` / `Ctrl-t -` → 縦/横分割
- `Ctrl-t h/j/k/l` → Vim スタイルペイン移動
- `Ctrl-t s` → pane 番号を表示し、押した番号の pane と現在の pane を入れ替え（標準の session 切り替え `choose-tree` は上書き）
- `Ctrl-t S` → window の並び替えポップアップ（`tmux-window-reorder`）。`j`/`k` で選択、`J`/`K` で選択中の window を上下へ移動（`swap-window -d` で即座に反映）、`Enter` で開く、`q` で閉じる、`Esc` で開く前の並びに戻して閉じる
- `Ctrl-t g` → Lazygit 起動
- `Ctrl-t m` → Claude powered コミットメッセージ生成
- `Ctrl-t t` → 背景を全 pane 透過にする（一時的。`Ctrl-t r` で元に戻る）
- `Ctrl-t T` → 背景を不透明にする（全 pane を非アクティブと同じ colour233 で塗る。一時的。`Ctrl-t r` で元に戻る）
- `Ctrl-t r` → 設定リロード
- `Ctrl-t Ctrl-s` / `Ctrl-t Ctrl-r` → セッション保存/復元

**自動機能**:
- 15 分ごとにセッション自動保存
- tmux 起動時に自動復元
- CPU/バッテリー情報をステータスバーに表示
- Claude Code の状態表示と 5h/1w レートリミットは、ステータスバーから **Agent Sidebar へ移した**（下の「Agent Sidebar」参照）
  - ステータスバーには `tmux-claude-agents-status --state-only` だけを残している（表示は無し）。
    sidebar の DONE（完了して未読）判定が使う状態ファイル `/tmp/tmux-claude-agents-state` を更新し続けるため。
    これを外すと sidebar の DONE が出なくなる
  - フォーカスで未読を消す `pane-focus-in` → `tmux-claude-agents-mark-read` も同じ状態ファイルを使う
  - `⬤`（U+2B24）の STIX Two Math 指定（`ghostty/config`）は旧ステータスバー表示の名残で、sidebar は `⬤` を使わない

### Agent Sidebar (tmux/scripts/tmux-agent-sidebar*)
各 window の左端に置く「普通の pane」で、現在の session 内の Claude Code / Codex の状態を一覧表示する。
daemon なし。各 sidebar が 2 秒ごとに tmux と ps を見て描画するだけの軽量スクリプト。

**キー**:
- `Ctrl-t c` → 新規 window を作る（sidebar は自動では付けない。Agent の一覧・選択は cockpit の sidebar が担うため。以前は自動で付けていたが、window の数だけ sidebar のプロセスが増えるため、やめた）
- `Ctrl-t b` → 現在の window に sidebar を追加。すでにあれば二重起動せず sidebar へフォーカス
- sidebar 上で `Ctrl-C` → sidebar だけ終了して pane が閉じる。main pane は残る
- ⚠️ `Ctrl-t a`（Claude 一覧ポップアップ）が使用済みのため、再表示キーは `b`
- sidebar 上で `j` / `k`（`↓` / `↑`、マウスホイール）→ 選択を移動。`j` / `k`（`↓` / `↑`）はそのまま **ポップアップでプレビュー**も開く（`@agent_sidebar_auto_preview`、後述）。マウスホイールは移動だけで、開かない。選択中のカードはオレンジの角丸罫線で囲まれる（sidebar にフォーカスがあるときだけ表示。このとき 2 行目に操作ヒントも出る）
- sidebar 上で `?` → **キー一覧をポップアップで表示**（`show_help`。静的な表示で、何かキーを押すと閉じる）。キーが増えたので、2 行目のヒントは主なもの（`j/k` `⏎` `?`）だけにして、全部はここに出す。項目を 1 つおきに薄い背景（236）で縞にして、グループの間に区切り線を入れ、キーと説明の対応を行で追えるようにする
  - 一覧は sidebar スクリプトの `help_lines`（`キー|説明|補足`、`-` は区切り線）に 1 か所だけ持つ（キーを足したらここだけ直す）。通常の sidebar と cockpit で、効き方が違うキー（`j/k`・`⏎`・`click`・`q`・`p`）は出し分ける
  - ポップアップ（`display-popup`、橙の角丸の枠、画面中央）の中身は、一時ファイル（`/tmp/tmux-agent-sidebar-help-<pid>.txt`）を `bash -c 'cat …; read -rsn1'` で出すだけ。閉じるまで sidebar の再描画は止まる
  - **j/k で行を選ぶ案はやめた**: 一覧は 15 行ほどで、選んでも何も起きない（選択が意味を持たない）うえ、再描画で表示が崩れた。**ポップアップの中で sidebar 自身を動かす案もやめた**: ポップアップの中は `TMUX_PANE` が無く、先頭の「tmux の pane 内で実行してください」の確認で起動前に終了して、一瞬で閉じた
  - 説明は表示幅で収める（日本語は 1 文字 2 桁。`HELP_WIDTH` / `HELP_KEY_COL`）。各行は内側の幅より 1 桁短くする（右端の桁まで書くと、端末によっては折り返して崩れるため）
- sidebar 上で `Enter` / `l` / `h`、または Agent の行を **クリック** → その Agent の window・pane へジャンプ（`r` で即時更新）
- sidebar 上で `R`（大文字）→ 選択中の Claude Code / Codex を **再起動**（バージョンアップや設定の反映用。通常の sidebar・cockpit のどちらでも効く。ヒント行には出さない）
  - `tmux-agent-restart <pane_id>` が、`claude agents --json` で pane の Agent（pid・sessionId・cwd）を特定 → `SIGTERM` で終了 → 戻ったシェルに `claude <引き継ぐ引数> --resume <sessionId>` を入力して実行する
  - **Codex**: Claude が居ない pane で、`tmux-agent-web --list-agents`（sidebar と同じ検出。一覧に Codex のプロセスの `pid` と、cwd・pane のタイトルで対応づけたスレッドの `threadId` を持つ）から特定し、`codex resume <引き継ぐ引数> <threadId>` を入力する。**スレッドが一意に決まらない（unknown と同じ状況）ときは、間違ったセッションを再開しないよう、何もせず終了しない**（メッセージだけ）。引き継ぐ引数の許可リストは、フラグ `--dangerously-bypass-approvals-and-sandbox` / `--approve-for-me` / `--search` / `--no-alt-screen`、値つき `-m` `--model` / `-s` `--sandbox` / `-a` `--ask-for-approval` / `-p` `--profile` / `-c` `--config`（`key=value` の安全な文字のものだけ）。元から `codex resume <id>` で起動していても、サブコマンドと ID は重ねない。`node` 経由の起動（`node …/codex`）なら、スクリプトの 1 語も飛ばす
  - IDLE / DONE は確認なしで再起動。WORKING / WAITING のときは、tmux の確認プロンプト（`y/n`）を挟む（会話は resume で戻るが、実行中の処理は失われる）。結果は `display-message` に出る
  - 引き継ぐ引数は許可リストだけ（`--dangerously-skip-permissions` / `--allow-dangerously-skip-permissions` / `--chrome` / `--no-chrome` / `--ide` / `--model` / `--effort` / `--permission-mode` / `--fallback-model`）。`ps` から引用符つきの引数を正確に復元できないため、`--append-system-prompt` などは引き継がない（落とした数を結果に出す）
  - Agent の cwd がシェルの cwd と違うとき（worktree へ移った場合など）は、`cd <cwd> &&` を付けて再開する
  - **扱わないケース**: Agent が pane の直下で起動されていて、シェルが無い pane（終了すると pane ごと閉じるため）。戻った先が既知のシェル（zsh / bash / sh / dash / ksh / fish）でないときも、何も入力しない
  - 環境変数: `AGENT_RESTART_CLAUDE_CMD` / `AGENT_RESTART_CODEX_CMD`（入力するコマンド名。既定 `claude` / `codex`）、`AGENT_RESTART_LIST_BIN`（Codex の検出に使う `--list-agents` のコマンド。テスト用）
  - ⚠️ **Codex の `SIGTERM` での終了と、戻ったシェルへの入力は、実機の Codex では未確認**（テストは `exec -a codex sleep` の偽のプロセス）。`codex resume` / `codex fork` のコマンド形は `codex-cli 0.166.0` の `--help` で確認。Codex の TUI は常駐デーモンにつながるだけなので、TUI を終了してもスレッドは残る
  - テスト: `test_agent_restart.py`（専用ソケットの tmux・偽の Agent・偽の検出。Claude も、変わっていないことを守る）
- sidebar 上で `f`（fork）→ 選択中の Claude Code / Codex の **セッションを複製して、新しい pane で開く**（通常の sidebar・cockpit のどちらでも効く。ヒント行には出さない）。「別のセッションで質問・調査したい。メインは作業を続けたまま」という用途
  - `tmux-agent-restart <pane_id> --fork (--focus | --notify <sidebar_pane_id>)` が、`claude agents --json` で pane の Agent（pid・sessionId・cwd）を特定 → **Agent は止めずに** 新しい pane で `claude <引き継ぐ引数> --resume <sessionId> --fork-session`（Codex は `codex fork <引き継ぐ引数> <threadId>`）を実行する。複製は元の会話を引き継ぐ新しいセッションで、元のセッションには影響しない（`--fork-session` は新しい session ID を付けるだけで、対話セッションとして開く）
  - WORKING / WAITING でも確認なしで動く（止めないため）。Agent がシェルを介さずに起動されていても使える
  - 新しい pane の作り方（置き場所・分割の向き・`--focus` で移動 / `--notify` で cockpit の右の枠へ入れる・複製が Agent として検出されたら選択）は `n` と同じ処理（`tmux-agent-new`）に任せる。anchor は複製元の pane。`tmux-agent-new` は環境変数 `AGENT_NEW_CMD`（入力するコマンドの差し替え）と `AGENT_NEW_LABEL`（完了メッセージの名前）を受け付ける
  - 新しい pane は **Agent の cwd** で開く（セッションは cwd ごとに保存されるため、同じ場所でないと `--resume` で見つからない）
  - 引き継ぐ引数は `R` と同じ許可リストだけ（落とした数はメッセージに出る）。Codex もスレッドが決まらなければ何もしない。空きシェルの欄では「Agent が起動していません」と出す
- sidebar 上で `n` → 選択中のカードの **リポジトリで新しい pane を作り**、Claude Code / Codex を新規セッションで起動する（tmux のメニューで `c` = Claude / `x` = Codex を選ぶ。通常の sidebar・cockpit のどちらでも効く）
  - **見出しの `+`**: リポジトリの見出し右端（`── dotfiles ──── 3 +`）の `+` をクリックすると、そのリポジトリで `n` と同じメニューが開く（カードを選ばなくてよい。`+` とその前後 3 桁だけが反応し、見出しのほかの場所は何もしない）。NOTES の見出しには付けない。**メニューは `display-menu -M -O`**: クリックは押下で開くので、指を離す操作（ボタンの解放）が届く。マウスを扱わないメニューは、ボタン 1 以外のマウスイベント（解放）で閉じてしまう（押した瞬間に開いて、離すと閉じる症状になった）ため、`-M` でマウスを扱わせ、`-O` で項目の上でない解放では閉じないようにする（項目はクリック / キーで選ぶ）。対象はそのグループの先頭の Agent（`n` と同じ置き場所・ディレクトリ）で、空きシェルだけのリポジトリなら `--here`。クリックの列は `read_key` が `CLICK_COL` に入れ、行 → グループ先頭の対応は `ROW_NEW`。テスト用に `AGENT_SIDEBAR_NEW_BIN`（`tmux-agent-new` の代わり）。テスト: `test_見出しの_プラス_*`
  - `tmux-agent-new <claude|codex> <anchor_pane_id> <dir> (--focus | --notify <sidebar_pane_id> | --print)` が処理する（`--print` は、スマホの Web 画面（`tmux-agent-web`）用。Mac のフォーカスを動かさず、作った pane_id だけを標準出力へ返す）
  - **ディレクトリ**: リポジトリの本体（worktree のカードを選んでいても、大本のディレクトリ。見出しのリポジトリと同じ `AG_RKEY`）。git 管理外のグループはそのディレクトリ
  - **置き場所**: そのリポジトリの **先頭に表示されている Agent の window**（anchor の pane を分割する。幅が 120 以上なら左右、狭ければ上下。anchor が小さくて分割できない（`no space for new pane`）ときは、反対向き → 新しい window の順に切り替える）。anchor が cockpit の枠に入っているときは、元の window を交換用の枠（slot）の位置から割り出す（slot は枠に入った Agent の元の位置に居るため）。割り出せなければ新しい window にする
  - シェルを立ち上げてからコマンドを入力するので、Agent が終了してもシェルが残り、`R`（再起動）がそのまま使える
  - 通常の sidebar（`--focus`）は、作った pane へ移動する。cockpit（`--notify`）は、作った pane を **すぐ右の枠へ入れ、フォーカスもそこへ移す**（sidebar が選ばれたままにならず、すぐ入力できる）。さらに sidebar の pane option `@agent_new_pane` に pane_id を書き、sidebar は **Agent として検出されたら**（Claude は `claude agents --json` に載るまで数秒かかる。40 秒まで探す）そのカードを選択する。検出までは右の枠の中身と選択が合わないので、選択の表示（タブ・罫線）を出さない
  - 起動コマンドは tmux の option で変えられる: `@agent_sidebar_claude_cmd`（既定 `claude`）/ `@agent_sidebar_codex_cmd`（既定 `codex`）。たとえば `set -g @agent_sidebar_claude_cmd 'claude --dangerously-skip-permissions'`
  - パスにクォートや `$` `#` `\` などを含むときは（tmux のコマンド文字列に埋め込むため）扱わない
  - **Agent が 1 つも居ないリポジトリ（空きシェルの欄）**: そのリポジトリに **空いているシェルの pane**（zsh / bash / sh / dash / ksh / fish が前面で動いていて、Agent が居ない）があれば、見出しの下に `┆ + New agent   n` の 1 行の欄を出す（背景なしの点線の縁。種別は内部で `Shell`）
    - 選択して `n` を押すと、**その pane のシェルへそのまま入力して**起動する（`tmux-agent-new ... --here`。pane は分割しない。cwd はシェルの今の場所）。`Enter` / クリックはその pane へジャンプ。`R` は「Agent が起動していません」と出す
    - 対象外: home のシェル（`C-t c` が home で window を開くため、候補だらけになる）、コマンド実行中の pane（vim など）、sidebar、cockpit の slot。同じリポジトリに空きシェルが複数あっても欄は 1 つ（若い window・pane のもの）。Agent が 1 つでも居るリポジトリには出さない（通常のカードの `n` を使う）
    - 起動の直前に `tmux-agent-new` が、anchor がまだ空きシェルか確かめる（実行中のコマンドへ入力してしまわないため）。違えば何もしない
    - 見出しの件数と先頭行の `AGENTS` は Agent だけ数える（欄は数えない）。Agent が起動して欄がカードに変わっても、選択は pane_id で引き継ぐ（`@agent_new_pane` は使わない）
    - cockpit では、欄を選ぶと、その空きシェルの本物の pane が右の枠に入る。そこで `n` を押すと、枠の中のシェルで起動する
- **Dock のバウンス**: Agent が **新しく** WAITING / DONE になったら、tmux のクライアントの端末へ BEL を 1 つ書く。Ghostty は、フォーカスが外れているときの BEL で Dock のアイコンを 1 回跳ねさせる（`bell-features` の `attention`。1.3.1 では既定で有効。**跳ねるのは 1 回だけ**で、フォーカスされるまで跳ね続けることはできない）。Ghostty を見ているときは跳ねない
  - 「新しく」の判定: WAITING / DONE の一覧（`pane_id|status` の行）を共有ファイル `/tmp/tmux-agent-sidebar-bell.txt`（`AGENT_SIDEBAR_BELL_STATE`）に持ち、そこに無い行が現れたときだけ鳴らす。sidebar は window の数 + cockpit だけ居るので、`mkdir` のロックの中で更新し、先に取った sidebar だけが鳴らす（二重に鳴らさない）。WAITING → 作業 → WAITING のように、一度抜けてからもう一度なれば、また鳴る。待ちが解けた（DONE を読んだ・IDLE に戻った）ときは鳴らさない
  - 記録が無い（初回）ときは、そのときの状態を基準にするだけで鳴らさない。収集（2 秒ごと）の間に WAITING → 作業 → WAITING が起きても、一覧が変わらないので鳴らない
  - 切り替え: tmux の option `@agent_sidebar_bell`（`all` 既定 = WAITING と DONE / `waiting` / `off`。収集のたびに読むので 2 秒以内に効く）、環境変数 `AGENT_SIDEBAR_BELL` が先
  - **音**（`play_bell_sound`）: BEL と同じ契機で、状態ごとの音を `afplay` で鳴らす（待たない）。**Ghostty がフォーカスされているときも鳴る**（BEL によるバウンスは Ghostty を見ているときは跳ねない）。既定は WAITING = `Sosumi`（確認が要る・急ぎ）、DONE = `Glass`（完了・軽い音）で、`/System/Library/Sounds/<名前>.aiff`。新しく現れた状態に WAITING があれば WAITING の音、なければ DONE の音を 1 回だけ鳴らす
    - 切り替え（tmux の option。環境変数が先。option は 2 秒以内に効く）: `@agent_sidebar_bell_sound`（`on` 既定 / `off` = 音だけ止める。BEL によるバウンスは残る）、`@agent_sidebar_sound_waiting` / `@agent_sidebar_sound_done`（音の名前、`/` か `~/` で始まる音声ファイルのパス、`off` = その状態だけ鳴らさない）。環境変数は `AGENT_SIDEBAR_BELL_SOUND` / `AGENT_SIDEBAR_SOUND_WAITING` / `AGENT_SIDEBAR_SOUND_DONE`。存在しない名前・読めないファイルは何も鳴らさない
    - 鳴らす対象の状態は `@agent_sidebar_bell`（`all` / `waiting` / `off`）が決める。音だけを `waiting` に絞るのではなく、バウンスと音は同じ契機で動く。音を鳴らすコマンドは `AGENT_SIDEBAR_SOUND_CMD`（既定 `afplay`。テストでは `true` か、引数をログへ書く偽物）。**テストで本物の音を鳴らさない**ため、`render` の既定は `true`
    - 方法 1（Ghostty の `bell-features = …,audio` と `bell-audio-path`）にしなかった理由: どの BEL（vim・補完など）でも鳴り、音が 1 種類で状態を区別できないため
  - **予定の SOON でも鳴らす**: 予定のカードが SOON（開始の 3 分前）になったとき、WAITING / DONE と同じ BEL（Dock のバウンス）と音を鳴らす。記録の行は `@cal|cal_soon|<予定の開始>` で、**予定ごとに 1 回**（同じ予定の SOON のままでは鳴らさない。次の予定が SOON になれば、また鳴る）。急ぎの順は WAITING > SOON > DONE（同時に新しく現れたら、いちばん急ぐ状態の音を 1 回）。音の既定は `Hero`（`@agent_sidebar_sound_calendar` / 環境変数 `AGENT_SIDEBAR_SOUND_CALENDAR`。名前・パス・`off`）。`@agent_sidebar_bell` が `all` のときだけ（`waiting` なら鳴らさない）。sidebar を開いたとき、すでに SOON の予定があれば 1 回鳴る（記録に無いため）。予定のカードを止める `@agent_sidebar_calendar off` は、ベルも止める
  - **Dock のバッジ（件数）は付けられない**: Ghostty に仕組みが無い。`lsappinfo setinfo -app Ghostty StatusLabel=…` は値を保存できたが、文字列として入るだけで、バッジとして表示されるかは確認できていない（非公式なのでおすすめしない）
  - テスト: `test_agent_sidebar_usage.py` の `test_ベル_*`（pty のクライアントに届いた出力の `\a` を数える。Codex の WAITING で確認。DONE は Claude 風のプロセスと `claude agents` のキャッシュ・状態ファイルを偽装して作る）と `test_音_*`（音のコマンドを偽物にして、引数のパスをログで確認）
- sidebar 上で `o` → Obsidian の Daily Note を開く（`open obsidian://daily`。以前 crontab から通知していた `-open` と同じ URL。通常の sidebar・cockpit のどちらでも効く）
  - **Daily カード**: Agent 一覧の **先頭**に、`── NOTES ──` の見出しつきで Agent と同じ 3 行のカードを出す（種別は内部で `Daily`。以前は TOOLS 区画の 1 行だったが、気づけなかったので、WAITING / DONE と同じ「状態色のカード」にした）。1 行目 `📝 Daily Note`、2 行目 `更新 4h00m 前`（今日のノートが無ければ `今日のノートがありません`）、3 行目 状態ピル + 右寄せの `o open`
    - **状態は 4 つ**（`daily_status`。AG_STATUS に `daily_*` を入れる）: `OK`（IDLE と同じ緑。2 時間以内）/ `CHECK`（黄。2 時間超 3 時間以内。`DAILY_WARN_SEC`）/ `UPDATE`（赤。**カード全体が WAITING と同じ暗い赤の色味**になる。3 時間超、または今日のノートがまだ無い。`DAILY_ALERT_SEC` / `DAILY_STALE`）/ `NONE`（灰。夜・休日で、今日のノートが無い）。**CHECK / UPDATE は勤務日の勤務時間帯だけ**（`DAILY_WORK`。夜・休日は古くて当然なので、古くても `OK` のまま）
    - ノートの場所が決まらないとき（`DAILY_STATE=off`）は、カードを出さない。Agent の件数（`AGENTS N`・見出し）には数えない。Agent が 1 つも居なければ、カードの下に `No agents running`。**選択の既定は Agent**（Agent が居れば、Daily カードは自分で選んだときだけ）
    - 選択できるカードなので、`j` / `k` の流れの中で選べる。選ぶと、cockpit は右の枠に Daily ダッシュボードを出す（下記）。`Enter` / クリックは Daily Note を開く（cockpit のクリックは、ダッシュボードを出すだけでフォーカスは移さない）。`n` / `R` / `f` は「Agent ではありません」と断る。プレビュー（`p` / 通常の `j` `k`）は Daily カードでは開かない（ポップアップの添字は `PREVIEW_OFF` でずらす）
    - **弱点**: 先頭に固定してはいない（一覧と一緒にスクロールする）。Agent が多く、選択が下の方にあると、Daily カードは画面の外になる
    - 内部では擬似レコード（`AG_ID=@daily`。`prepend_daily`）なので、pane 前提の処理（`jump_to` など）には渡さない
  - **点滅**: 最終更新から 3 時間（`DAILY_ALERT_SEC`）を超え、かつ平日（`%u` が 1〜5）の 9 時以上 25 時（翌 1 時）未満（`DAILY_WORK_FROM` / `DAILY_WORK_TO`。25 などの 24 超えも書ける）のときだけ、`📝` を `⏰` と 1 秒ごとに入れ替える（端末の点滅属性は絵文字に効かないため）。夜・休日はノートが古くて当然なので点滅しない。今日のノートがまだ無いとき（赤の `未作成`）も、勤務日の 10 時以降（`DAILY_MISSING_FROM`）は点滅する（朝一番から点滅しないための 1 時間の猶予）。ダッシュボードを見ている間（Daily カードを選んでいる間）も点滅しない。ノートを更新すると、次の判定（最大 30 秒）で止まる。**24 時を過ぎた深夜（0 時台）は前日の続きとして数え、前日の曜日・前日のノートで判定する（Obsidian の `obsidian://daily` は日付が変わると新しい日のノートを開くが、sidebar は前日のノートの古さを見る）。**止めるには** tmux の option `@agent_sidebar_daily_blink off`（環境変数 `AGENT_SIDEBAR_DAILY_BLINK` が先。option の変更は 2 秒以内に効く）。点滅中は 1 秒ごとに再描画する（working のスピナーと同じ）。「古いか」は 30 秒ごとの判定（`DAILY_STALE`）、「点滅させるか」は描画のたびの判定（`daily_blinking`）
  - ノートのディレクトリは、環境変数 `AGENT_SIDEBAR_DAILY_DIR` → tmux の option `@agent_sidebar_daily_dir` → **Obsidian の設定**の順で決める。ふだんは何も設定しなくてよい: `~/Library/Application Support/obsidian/obsidian.json` で開いている vault（無ければ vault が 1 つのときその vault）の `.obsidian/daily-notes.json` の `folder` を使うので、プロジェクトが変わって Obsidian の Daily Notes の場所を直せば追従する。ファイル名は `<dir>/YYYY-MM-DD.md`。ファイル名の形式（`format`）が既定以外のときは推測せず、カードは出ない（`o` で開くだけ。option で明示すれば使える）。パスの解決は `tmux-agent-daily --print-dir` に 1 か所だけ持つ（sidebar はそれを呼ぶ）
  - 設定の解決と mtime（`stat -f %m`）で fork するので、30 秒に 1 回だけ（`DAILY_REFRESH_SEC`）。`AGENT_SIDEBAR_OPEN_CMD`（既定 `open`）はテスト用
  - **Daily ダッシュボード**（`tmux-agent-daily` の画面）: 「前回の更新（ノートの mtime）以降に動いた Claude Code / Codex のセッション」をリポジトリごとに一覧し、ノートの「やったこと」の抜粋を添える。何を書くか思い出すための画面。時刻はセッションの最終更新（開始ではない）。同名のセッションは 1 行にまとめ、`codex exec`（statusline の翻訳用の非対話実行）は除く
    - **Daily カードを選ぶ（cockpit）**: 右の枠の Agent を元へ戻して、ダッシュボードを出す（`tmux-agent-cockpit view daily`。window option `@agent_cockpit_view=daily`。描くのは slot で、10 秒ごとに描き直す。Agent の pane は入れ替えない）。`j` / `k`・クリック、または `d` で選ぶ。`d` は Daily カードへ移り（直前の選択を `DAILY_PREV_KEY` に覚える）、もう一度 `d` でその Agent へ戻る。`j` / `k`・クリックで Agent に移ると、`show` が解除する。**選択とダッシュボードの表示は一体**（Daily カードが橙のタブになる。以前の `d` は「選択を外して別の表示を出す」例外で、`selection_detached` が Daily の分も持っていたが、今は検出待ちの `PENDING` だけ）。この間の `Enter` は Daily Note を開く（右の枠は操作する pane ではないため）。ノートの場所が決まらず Daily カードが消えたのにダッシュボードが残っていれば、選択中の Agent を出し直す
    - 選択の保存・復元は Agent と同じ（`@agent_sidebar_last_sel` に `@daily|Daily`。`@agent_sidebar_last_view=daily` も書く）。復元は、枠にすでに入っている Agent → ダッシュボード（出している / 出していた）→ 保存した選択 → 既定の順
    - **`d`（通常の sidebar）**: 同じ画面をポップアップで出す（何かキーを押すと閉じる）
    - **`c`**: 前回の更新以降の作業を Markdown の箇条書き（リポジトリ → タブ字下げの作業名。ノートの `- mimi` と同じ形）でクリップボードへコピーして、`display-message` で件数を知らせる。作業が無いときはクリップボードを書き換えない。コピーコマンドは `AGENT_SIDEBAR_CLIP_CMD`（既定 `pbcopy`）
    - ノートへは書き込まない（会話ログには機密が含まれうるうえ、vault は git で同期されるため。貼るのは人が確認してから）
    - 画面が縦に収まらないときは、作業の一覧を古いリポジトリから省いて `… 他 N 件` にし、「やったこと」は 8 行で切る（`--height`。`c` のコピーは省かない）
    - 単体でも使える: `tmux-agent-daily`（画面）/ `--markdown`（貼る形）/ `--print-dir`（ディレクトリの解決だけ）
- **予定のカード**（Mac のカレンダー）: Daily カードの下に、同じ `── NOTES ──` の見出しで 3 行のカードを出す（種別は内部で `Cal`）。1 行目 `📅 予定名`、2 行目 `10:30-11:00`（同じ開始の予定が他にもあれば ` +1`）、3 行目 状態ピル + 右寄せの残り時間（`in 25m` / `25m left`。ASCII にしているのは、右寄せの桁数を文字数で数えるため）
  - **状態は 3 つ**（`read_calendar`。AG_STATUS に `cal_*`）: `NEXT`（IDLE と同じ緑。12 時間先まで。`CALENDAR_HORIZON_SEC`）/ `SOON`（琥珀色。**開始の 3 分前から**。`CALENDAR_SOON_SEC`。tmux の option `@agent_sidebar_calendar_soon` に分で書けば替わる。環境変数 `AGENT_SIDEBAR_CALENDAR_SOON_MIN` が先）/ `NOW`（**WORKING と同じ黄色 + スピナー**。進行中）。開始前の予定が SOON の範囲に入ったら、進行中の予定よりそちらを優先する（次の予定に気づくため）。終わった予定は出さない
  - 選べるカードで、`j` / `k` の流れの中にある。cockpit は、選ぶと右の枠に **今日と明日の予定**（`tmux-agent-calendar --agenda`。window option `@agent_cockpit_view=calendar`。slot が 10 秒ごとに描き直す）を出す。画面は **Google カレンダーの「日」表示**: 左に 1 時間ごとの時刻、右に縦の時間軸があり、予定は開始の時刻の行から時間の長さだけ縦に伸びる色つきのブロック（1 行目タイトル、2 行目 `10:30-11:00`。これから = 橙、進行中 = 黄、終わった = 灰）で、**予定の無い所が空き**。いまの行は黄色の線と現在時刻で示す。重なる予定は横に並べる。上 2 行は、日付 + **空きの合計**（今日は `空き 残り 6h / 全体 6h30m`、明日は `空き 9h`）と、**空き時間の一覧**（`空き 12:20-13:00 14:00-15:00`。30 分以上の隙間だけ。今日はいま以降）。連続する予定の境目が分かるよう、各ブロックの最後の行に **黒い下線**を引く（`ESC[4m` + 下線の色 `ESC[58;5;16m`。文字色のままだと白っぽくて目立ちすぎた。tmux 3.8 は `Setulc` で外側の端末へ通す）。幅が 80 以上なら今日と明日を左右に並べ、狭ければ今日だけ（今日の時間帯が終わっていれば明日）。1 行が表す時間は、行数に収まる最も細かい刻み（15 分 → 30 分 → 1 時間）にし、1 時間でも収まらなければ、いまの付近の時間帯だけを出す。**空きは勤務時間 10〜19 時の中だけで数える**（`AGENT_CALENDAR_DAY_FROM` / `_DAY_TO`）。表示する時間帯も基本は同じで、はみ出す予定があれば表示だけ広がる（広がった分は空きに数えない）。`tmux-agent-calendar --agenda --list` は、同じ内容を「埋まり具合の横棒（`█` と `░`）+ 予定の一覧（会議の URL つき）」にした別の画面（slot は使わない）。「リモートの場合はあけておく」のような自分用のブロックも予定として出る（除きたければ `AGENT_CALENDAR_EXCLUDE`）。`Enter` / クリックは **会議の URL を開く**（無ければ `open -a Calendar`）。`n` / `R` / `f` は「Agent ではありません」と断る。プレビューの対象外。選択の保存・復元は Daily カードと同じ（`@cal|Cal`）。表示の仕組み（右の枠の画面の名前）は `VIEW_NAME`（`daily` | `calendar`）
  - **作業の列**（予定表の `--agenda`）: 今日の予定と明日の間に **「作業」の列**を出し、今日 Claude Code / Codex で動いたセッションの **活動の時間帯**を、予定と同じ時間軸に色つきのブロックで並べる（Claude = 青緑 / Codex = 紫。見出しに凡例。1 行目 セッション名、2 行目 `リポジトリ 10:00-10:40`。同じ時間の作業は横に並ぶ）。「この会議の前後、何をしていたか」を振り返るための表示。見出しに **稼働の合計**、その下の行に **リポジトリごとの時間**（`mimi-server 33m  wow_client 4m`）。**稼働は、各セッションの時間を重なりを引かずに足した値**（並列で動かした効率を見せるため。2 並列で 8 時間なら 16 時間）。並列で重なったときだけ、実時間（重なりを 1 つにまとめた長さ）と並列度を添える（`稼働 2h (実 1h44m ×1.2)`）。リポジトリごとの時間も重なりを引かないので、合計が稼働と一致する。作業が無ければ「まだありません」。**今日だけ**（昨日以前は出さない）。**幅が 98 以上のときだけ**（予定 30 + 作業 28 + 明日 30 + 時刻の欄と隙間。狭いときは従来の表示）。取得できなかったとき（`tmux-agent-daily` が無い・失敗）は列ごと出さない。時間軸は、勤務時間（10〜19 時）の外の作業（深夜など）があれば、予定と同じ規則で表示だけ広がる（空きの計算には入れない）
    - **ブロックをクリック**すると、そのセッションがまだ動いていれば、**その Agent を右の枠へ出して、フォーカスする**（通知のクリックと同じ流れ。sidebar の選択も `@agent_new_pane` で追従し、予定表の表示は解除される）。**もう動いていなければ**（終了した・Agent として特定できない）、何も開かず `display-message`（「そのセッションは、もう動いていません…」）で知らせる。ブロックの外・ボタンを離す操作・ホイールは何もしない
      - 作業とセッションの対応は **セッション ID**: Claude は transcript のファイル名 = `claude agents --json` の `sessionId`、Codex は rollout の `session_meta` の id = 常駐デーモンのスレッド ID（どちらも実機で一致を確認）。`--timeline` の各要素が `session` を持ち、`tmux-agent-web --list-agents` の各 Agent が `sessionId` を持つ（`pid` / `threadId` と同じく内部用で、スマホ向けの `/api/agents` には出さない）。**Codex でスレッドが一意に決まらない Agent は `sessionId` が空**で、クリックしても「動いていない」扱いになる
      - 実体は 2 段: slot（`tmux-agent-cockpit-slot`）が、予定表を出している間だけマウス報告（SGR）を有効にして、左ボタンの押下を読み、`tmux-agent-calendar --agenda --hit 行,桁 --width N --height N`（描いたときと同じ大きさ。ブロックの位置を `day_column` が `hits` に残す）で `pane<TAB>%12` / `gone<TAB>タイトル` / 空を得る。見つかれば `tmux-agent-cockpit show` → sidebar の選択を追従 → `select-pane`。bash 3.2 は小数の `read -t` が使えないので、マウスの続きの文字も整数秒で待つ（ふつうは一度に届くのですぐ読める）。予定表以外（Agent の表示・Daily）では、マウス報告を切る（クリックを tmux 本来の処理に戻すため）
      - 描いてからクリックまでに時間帯の範囲が変わると（作業が増えて時間軸が広がるなど）、ブロックの位置がずれて別のブロック・空白に当たることがある（10 秒ごとに描き直すので、すぐ直る）
      - 環境変数（テスト用）: `AGENT_CALENDAR_AGENTS_CMD`（`--list-agents` の代わり）
      - テスト: `test_agent_cockpit_daily.py` の `CockpitWorkClickTest`（専用ソケットの tmux で、slot にマウスの列を送り、Agent が枠に出る・動いていなければ何もしない・外のクリック・マウス報告の入り切り）、`test_agent_calendar.py` の `test_hit_*`、`test_agent_web.py`（`sessionId`）、`test_agent_daily.py`（`session`）
    - 取得は `tmux-agent-daily --timeline --since <今日の 0 時の epoch>`（JSON）。トランスクリプトの user / assistant（Codex は全レコード）の時刻を、**間が 15 分以内のものでつないで 1 つの時間帯**にする（`WORK_GAP_SEC`。昼休みなどで空けば別の時間帯）。名前・リポジトリ・除外（名前の無いセッション・`codex exec`）の規則は Daily ダッシュボードと同じ
    - トランスクリプトは数 MB あるので、ファイルごとに「読み終えた位置・時間帯・名前」を `/tmp/tmux-agent-daily-timeline.json`（0600。`AGENT_DAILY_TIMELINE_CACHE`）へキャッシュし、**伸びた分だけ**読む（書きかけの最終行は次回に回す）。初回は全部読む（約 0.4 秒）が、2 回目以降は約 50ms（cockpit の slot が 10 秒ごとに描き直す）。大きさが変わらないファイルは読み直さず、書き直されたら（小さくなったら）読み直す
    - ⚠️ 時間帯は **トランスクリプトに記録された時刻**から求めるので、Agent が長い処理（15 分超）を 1 つの応答の中でしていると、その間が空いた扱いになり、時間帯が分かれる。ブロックの長さは「やり取りがあった時間」で、人が画面に向かっていた時間ではない
    - 環境変数: `AGENT_CALENDAR_TIMELINE_CMD`（取得コマンド。空白区切り。テストでは偽物、または `false` で「取得できない」）。**予定表のテストは `false` を既定にして、本物の `~/.claude` を読まない**
    - テスト: `test_agent_daily.py` の `TimelineTest`（つなぎ方・間が空いたとき・やり取りでないレコード・起点・Codex・差分読み・キャッシュ）、`test_agent_calendar.py` の `test_作業の列_*`（偽の取得コマンドで、並び・合計・幅・取得失敗）
  - **取得は `tmux-agent-calendar`**（Python。icalBuddy を呼んで、`/tmp/tmux-agent-sidebar-calendar.txt` に `F|取得時刻` と `E|開始|終了|タイトル|会議の URL` を書く）。sidebar が `CALENDAR_TTL`（30 秒）ごとに裏で起動する（collect の中。`.attempt` で重複を防ぐ）。取得が 5 分（`CALENDAR_MAX_AGE`）止まっていたら、古い予定は出さない。**icalBuddy が無い Mac では何もしない**（カードが出ないだけ）
  - 取得元の icalBuddy は `brew install ical-buddy`（EventKit から読むので、Calendar.app に入っている iCloud / Google / Exchange / CalDAV が全部取れる。約 0.05 秒）。**初回は、macOS のカレンダーの許可のダイアログが出る**（許可はターミナルアプリ = Ghostty に付く。許可が無いと、**エラーにならず予定が空で返る**ので、カードが出ないだけに見える。`tmux-agent-calendar --check` でカレンダーの件数を確認できる。0 件なら、システム設定 → プライバシーとセキュリティ → カレンダー）
  - **終日の予定**（日付だけの予定。祝日・誕生日・Google カレンダーの終日の予定）は、カード（次の予定）・キャッシュには出さず（空き時間にも数えない）、**予定表（`--agenda`）の時間軸の上**に、Google カレンダーのように置く（行の左に `終日`、紫がかった灰のバー。日ごとに最大 3 行で、超えた分は最後の行を `+N` にする。複数日の予定はかかる日すべてに出す。`--list` では日の見出しの下に `終日 タイトル`）。そのため icalBuddy には `-ea`（終日を除く）を **渡さない**。icalBuddy は Google カレンダーの終日の予定を、日付だけの行（`2026-11-15 ¦ 七五三`。複数日は `開始日 - 終了日`）で返すほか、「0:00 〜 翌日以降の 0:00」の時刻つきの予定として返すこともあるので、`parse` はどちらも `allday` つきにする（後者は「0:00 開始・0:00 終了・24 時間以上」で判定。しないと、予定表に 1 日ぶんの `00:00-00:00` のブロックが出る）。**同じ予定が終日と時刻つきで 2 つ出るとき**（共有カレンダーの `[公開]タイトル` の終日の枠と、自分のカレンダーの `タイトル` 10:00-16:30。実例: 巡回接種）は、先頭の `[…]` のタグを除いたタイトルが同じで日が重なれば、終日のほうを除く（`drop_allday_twins`。時刻つきのほうが実際の時間が分かるため）。**辞退した予定は除けない**（icalBuddy が参加ステータスを出さないため。出てしまう）。除きたいカレンダーは環境変数 `AGENT_CALENDAR_EXCLUDE`（カンマ区切り）/ 対象を絞るなら `AGENT_CALENDAR_INCLUDE`
  - 会議の URL は、予定の本文・場所・URL から Zoom / Google Meet / Teams / Webex のものを 1 つ拾う（社内ツールの URL などは拾わない）。複数のカレンダーに同じ予定があれば（開始・終了・タイトルが同じ）1 つにする
  - 切り替え: tmux の option `@agent_sidebar_calendar off`（環境変数 `AGENT_SIDEBAR_CALENDAR` が先。2 秒以内に効く）で、取得もカードも止まる
  - **直接カレンダーのデータベースを読む案はやめた**: 広い権限（フルディスクアクセス）が要り、スキーマが非公開で、繰り返し予定の展開が自前になるため
  - 環境変数（主にテスト用）: `AGENT_SIDEBAR_CALENDAR_BIN`（取得コマンド。テストでは `true`）/ `AGENT_SIDEBAR_CALENDAR_CACHE` / `AGENT_CALENDAR_ICALBUDDY`（icalBuddy の代わり）/ `AGENT_CALENDAR_CACHE` / `AGENT_CALENDAR_NOW`（`--agenda` の「いま」）
  - テスト: `test_agent_calendar.py`（偽の icalBuddy で、解析・URL・重複・失敗時・画面）、`test_agent_sidebar_usage.py` の `test_cal_*`（キャッシュを直接書いて、状態・色・Enter・cockpit の表示）
- sidebar 上で `t` → Obsidian の **タスク**（vault の `12-task/12-01-tasks`。1 ファイル 1 タスク）を **ポップアップで一覧・完了にする**（`tmux-agent-tasks`。通常の sidebar・cockpit のどちらでも効く。Daily Note のテンプレートが埋め込む `active-tasks.base` の表と同じ元データ）
  - **Tasks 欄**: TOOLS 区画の WEB 欄の上に `📋 Tasks 123 (80 old)  t list` を出す。件数は未完了（`done: true` の完了待ちは数えない）、`old` は **30 日を超えて残っている**もの（黄）。ディレクトリが決まらなければ欄ごと出さない（TOOLS 区画は 2 行に戻る）。幅に収まらないときは `(N old)` → ヒントの順に省く。数えるのに全ファイルを読むので `TASKS_REFRESH_SEC`（30 秒）ごと
  - **完了 = `done: true` にするだけ**: vault の GitHub Actions（`daily-task-organizer.yml`、毎日 2:00 JST）が、前日の Daily Note から Claude がタスクを作ったあと、`^done: true$` に一致する行を持つファイルを **削除**する（`done` のまま残るタスクは普段ほとんど無い）。そのため `x` は frontmatter の done 行を **ちょうど `done: true`**（大文字・引用符なし。CI の grep と同じ書式）にするだけで、移動も削除もしない。もう一度 `x` で `done: false` に戻せる（CI が消すまで）。`done: true` は一覧の最後へ回り、`✓` と薄い色で出る
  - 一覧の中: `j` `k`（`↑` `↓`）移動 / `g` `G` 先頭・末尾 / `Ctrl-d` `Ctrl-u` 半ページ / `Enter` **Obsidian で開く**（`obsidian://open?path=<絶対パス>`。vault の名前を決めなくて済む）/ `e` エディタで開く（`$EDITOR`、無ければ vim。戻ったら読み直す）/ `x` 完了にする・戻す / `s` 並び替え（古い順 → 新しい順 → プロジェクト別 → 名前順）/ `f` プロジェクト（タグの 1 つ目）で絞り込み（タスクの多い順）/ `r` 読み直し / `q` `Esc` 閉じる
  - 列は 経過日数（30 日超で黄、60 日超で赤）・プロジェクト（タグの 1 つ目）・カテゴリ（2 つ目）・タイトル。ファイル名は `mimi-…` のようにプロジェクト名で始まることが多いので、一覧ではプロジェクト列と重複する先頭を省く。下に、選んだタスクの本文（`## 関連情報` は省く）を出す
  - **書き込みの安全策**: 読み込み後に Obsidian やスマホ側（vault は obsidian-git で同期される）でファイルが変わっていたら **上書きしない**（mtime を見る。`r` で読み直す）。一時ファイル（`.<名前>.<pid>.tmp`）に書いて置き換える（途中で止まってもタスクが壊れない）。frontmatter が無いファイルは書き換えない。書き換えるのは done 行だけで、本文・タグには触れない
  - **ディレクトリの決め方**（上が優先）: 環境変数 `AGENT_TASKS_DIR` → tmux の option `@agent_sidebar_tasks_dir` → Obsidian の設定（`obsidian.json` で開いている vault。無ければ vault が 1 つのときその vault）の `12-task/12-01-tasks`。決め方は `tmux-agent-tasks` に 1 か所だけ持つ（sidebar は `--status` の出力から受け取る）。単体でも使える: `tmux-agent-tasks`（一覧）/ `--status`（`未完了 30日超 完了待ち ディレクトリ`）/ `--list`（色なし）/ `--print-dir`
  - タスクの作り方（`daily-task-organizer.yml` と `98-ai/98-01-promptos/01-daily-task-organizer.md`）: ファイル名は `YYYY-MM-DD-タイトル.md`、frontmatter は `done: false` と `tags`（1 つ目 = プロジェクト、2 つ目 = カテゴリ）、本文に「元の Daily Note」へのリンク。**この形を前提にしている**ので、プロンプトの書式を変えたら `tmux-agent-tasks` も見直す
  - 環境変数（主にテスト用）: `AGENT_SIDEBAR_TASKS_BIN`（取得・一覧のコマンド）/ `AGENT_TASKS_NO_TMUX` / `AGENT_TASKS_TODAY`（`YYYY-MM-DD`）/ `AGENT_TASKS_OPEN_CMD`（既定 `open`）/ `AGENT_DAILY_OBSIDIAN_CONFIG`（Daily と共通）
  - テスト: `test_agent_tasks.py`（読み書き・CI の書式・`--status`・専用ソケットの tmux で対話画面を動かす）、`test_agent_sidebar_usage.py` の `test_tasks_*`（欄の表示・`t` でポップアップが開く。pty でクライアントをつなぐ）
- sidebar 上で `w` → スマホ用 Web サーバー（`tmux-agent-web`、後述「Agent Web」）の **モード**を切り替える（**auto → on → off → auto**）。`W`（大文字）→ 起動中なら URL（トークンつき）をクリップボードへコピーし、**続けて QR コードをポップアップに出す**（後述）。`H`（大文字）→ **いまのネットワークを「自宅」に登録 / 解除**（通常の sidebar・cockpit のどちらでも効く）
  - **モード**（既定は `auto`）: `auto` = **自宅のネットワークなら ON、離れたら OFF**（基本はこれ）/ `on` = 常に ON / `off` = 常に OFF。切り替えた直後に反映する（on は起動、off は停止、auto は判定して起動か停止）。モードは `~/.cache/tmux-agent-web/mode`（状態ファイルと同じディレクトリ。`AGENT_WEB_MODE_FILE`）に書くので、tmux を再起動しても残る
  - **自宅の判定は、SSID ではなく「デフォルト経路のルーターの MAC アドレス」**（`netstat -rn -f inet` の `default` のうち `en*` だけ = VPN は除く → `arp -n`。ARP に無ければ 1 回 ping して取り直す）。理由: macOS 15 では位置情報の許可が無いと SSID を取れない（`networksetup -getairportnetwork` は未接続と返し、`ipconfig getsummary` は `<redacted>`）うえ、**自宅では有線（USB LAN）でつながっていて、SSID が無い**ため。MAC は有線でも無線でも同じ値になり、同じ SSID の別の場所や、同じ `192.168.11.1` のルーターとも混ざらない。取れる値は `tmux-agent-web-toggle home`（いまのネットワークと、自宅かどうか）で確認できる
  - **登録**: `H`（= `tmux-agent-web-toggle home toggle`。`home add` / `remove` / `list` / `status` もある）。登録は `~/.config/tmux-agent-web/home-networks`（`AGENT_WEB_HOME_FILE`。1 行 1 MAC、`#` 以降はコメント。本人だけが読める 0600。**リポジトリには入れない**。MAC の書き方（先頭の 0 の省略・大文字）はそろえて比べる）。**登録が無ければ auto は絶対に起動しない**（初回は、自宅で `H` を押す）。複数の場所（実家・事務所など）を登録してもよい
  - **判定**: sidebar が、モードが auto のとき **15 秒ごと**（`WEB_AUTO_SEC`）に裏で `tmux-agent-web-toggle auto --notify` を呼ぶ。複数の sidebar（window ごと + cockpit）が呼んでも、スクリプト側の `mkdir` ロック（`~/.cache/tmux-agent-web/auto.lock`。60 秒を超えた取り残しは捨てる）で 1 つだけが判定する。**自宅なら起動、自宅でなければ「2 回続けたとき」に停止**（ARP の一時的な欠落で落とさないため。続けた回数は `auto-miss`）。ネットワークを取れなければ「自宅でない」扱い。auto はモードが auto のときだけ動き、on / off のときは何もしない（手で起動したものも、on / off のときは止めない）。**モードを auto に切り替えた直後だけは、続けずにすぐ判定どおりにする**。**自宅のままで LAN 側の IP が変わったとき（有線 ↔ Wi-Fi、Wi-Fi のつなぎ直し、DHCP の更新）は、起動し直す**（`restart_if_ip_changed`）: サーバーは起動した時点の IP に結びつくので、IP が変わると「ON」のまま、スマホからつながらなくなる（「一度 off → on を経由して auto にすると直る」症状の原因）。状態ファイルの `hostAuto`（`--host` を付けず IP を自動で選んだ起動）が true のときだけ、`tmux-agent-web --print-host`（いまの LAN 側 IP）と状態ファイルの `host` を比べる。`--host` を指定して起動したものは、指定どおりなので触らない。環境変数 `TMUX_AGENT_WEB_LAN_IP` は、テスト用の IP の差し替え
  - **auto の起動は URL をクリップボードへコピーしない**（別のものをコピーしている最中に上書きしないため。必要なら `W`）。on にしたときは従来どおりコピーする。auto の起動・停止は `display-message`（`web: auto: …`）に出る
  - TOOLS 区画の最下行の **WEB 欄**に状態を出す（● / ○ は実際に動いているか）: `● WEB auto ON :8765  W copy`（auto で ON。閲覧のみのときは `ro`）/ `○ WEB auto off  H home`（auto で、自宅が**未登録**。登録を案内する）/ `○ WEB auto off  w mode`（auto で、自宅を離れている）/ `● WEB ON :8765  W copy  w mode`（on）/ `○ WEB on` / `○ WEB off  w mode`。端末の高さが 14 未満のときは USAGE 欄と同様に出さない。幅に収まらないときはヒントを後ろから省く
  - 実際の入り切りは `tmux-agent-web-toggle`（`R` と同じく、sidebar からは裏で `--notify` つきで呼ぶだけ。起動の待ちで sidebar を止めない）。結果は `display-message` に出る
  - 環境変数（主にテスト用）: `AGENT_SIDEBAR_WEB_BIN`（sidebar が呼ぶトグルのコマンド。テストの既定は `true`）/ `AGENT_WEB_NETWORK_CMD`（ネットワークの指紋を 1 行ずつ出すコマンド。本物の netstat / arp の代わり）/ `AGENT_WEB_HOME_FILE` / `AGENT_WEB_MODE_FILE`。**sidebar のテストは、`AGENT_WEB_HOME_FILE` を一時ディレクトリにして、自宅でテストを回しても本物のサーバーを起動しないようにしている**
  - テスト: `test_agent_web.py` の `ToggleAutoTest`（モード・auto の起動と停止・2 回続けて止める・ロック・クリップボードに触れない・自宅の登録。ネットワークの指紋は偽物で差し替え）、`test_agent_sidebar_usage.py` の `test_web_*`（WEB 欄の表示・`w` / `H` / `W` の呼び出し・auto の判定を 15 秒おきにだけ呼ぶ）
  - 状態は `~/.cache/tmux-agent-web/state.json`（`tmux-agent-web` が書く。pid・ポート・URL）。sidebar は毎 tick（約 1 秒）これを fork なしで読み、変わったときだけ再描画する。pid が死んでいれば OFF 扱い（古い状態ファイルは無視される）
  - 手動（端末）で起動した `tmux-agent-web` も同じ状態ファイルを書くので、WEB 欄に ON と出て、`w` で止められる。**状態ファイルを書かない古い版で起動したものは、WEB 欄に出ず、`w` でも止められない**（二重起動はポート衝突で失敗する）。止めてから `w` で起動し直す
  - **`W` の QR コード**: コピーに続けて、スマホのカメラで読み取る QR を、画面中央のポップアップ（橙の角丸の枠、`WEB QR`。何かキーを押すと閉じる）に出す。`qrencode`（`brew install qrencode`）が要る。無い・サーバーが止まっているときは、QR は出さず、コピーだけ（`tmux-agent-web-toggle qr --check` が失敗する）
    - QR の元は **IP 版の URL**（状態ファイルの `ipUrl`。`.local` 名は Android で引けないことがあり、読み取った直後に開けないと困るため。QR はそのとき作るので、IP が変わっても追従する）。**白地に黒の ANSI + UTF-8**（`-t ANSIUTF8 -m 2 -l L`。端末の配色に左右されない。黒地に白の反転した QR は、読めない端末がある）
    - **トークンつきの URL が画面に出る**ので、画面共有・録画中は `W` を押さない。QR はファイルに書かず、ポップアップの中で作る（大きさを測るために `qr --size` で 1 回、表示で 1 回、qrencode を呼ぶ）
    - 実体は `tmux-agent-web-toggle qr [--check|--size]`（`--size` は「桁数 行数」）。環境変数 `AGENT_WEB_QR_CMD`（qrencode の代わり。テスト用）
    - テスト: `test_agent_web.py` の `test_qr_*`（偽の qrencode）、`test_agent_sidebar_usage.py` の `test_web_W_*`（pty のクライアントに QR のポップアップが届くか。出せないときはコピーだけ）
- sidebar 上で `p`（または Space）→ 選択中の Agent の pane を **ポップアップでプレビュー**（`tmux-agent-sidebar-preview`）
  - 中身は `tmux capture-pane -e -p`（色つき・読み取り専用）を 1 秒ごとに更新。Agent には影響しない
  - ポップアップ内で `j` / `k`（`↓` / `↑`、Tab）→ 前後の Agent に切り替え、`Enter` → その pane へ移動、`q` / Esc / `p` / Space → 閉じる
  - ポップアップは sidebar の **右隣**に開く（幅が 40 未満なら中央に大きく）。j/k で切り替えるたびに、裏の sidebar の選択（罫線）も追従する
    （ポップアップが `<result_file>.cur` に現在の添字を書いて sidebar へ SIGUSR1 を送り、`display-popup` をバックグラウンドで起動した sidebar のハンドラが
    即座に読んで再描画する。`display-popup` はポップアップが閉じるまで戻らないため。ポーリングだと最大 0.2 秒の遅れが出ていた）
  - 閉じると、sidebar の選択位置は最後に見ていた Agent に引き継がれる
  - **自動プレビュー** `@agent_sidebar_auto_preview`（実行中のサーバーでは `tmux set -g ...` で 2 秒以内に反映）:
    `key`（既定。j/k で開く）/ `focus`（さらに sidebar がアクティブになったときも開く）/ `off`（p のみ）
  - `focus` は端末のフォーカスイベント（`ESC[?1004h` → `ESC[I`）で検知する。`focus-events on` が前提（`.tmux.conf` に明示）。
    ポップアップを閉じた直後の 2 秒は開き直さない。ポップアップ中は tmux の prefix キーが効かない（ポップアップがキーを受けるため）ので、
    他の pane へ移るときは q で閉じるか Enter で移動する
  - 幅の広い pane は自動折り返し（DECAWM）を切ってターミナルに右端でクリップさせる。下部の空行は落として、下から表示行数ぶんを出す

**仕組み**:
- 識別は pane option `@agent_sidebar=1`（sidebar プロセス自身も起動時に付与）。Agent 検出対象と `tmux-window-name` の共通パス計算から除外される
- `-f` 付き split なので、main pane が複数ある window でも window 全体の左端・全高に置かれる
- main pane が全て閉じて sidebar だけが残った window は、sidebar が自分で終了して window ごと閉じる
- 入力は `read -t 1` で待つ（データ更新は 2 秒ごと、キー入力・リサイズは 1 秒以内に反応）。
- **収集は裏のサブシェルで行う**（`collect` の結果を `/tmp/tmux-agent-sidebar-collect-<pid>` に書き、sidebar は入力待ちから戻ったときに取り込む。最初の 1 回だけ同期）。以前は同期で、`ps`・`tmux`・`claude agents --json`（約 0.26 秒、3 秒ごと）・ai-title の更新（約 0.25 秒、30 秒ごと）・git（約 0.4 秒、全 dir が同時に期限切れ）が、キー入力を読むループを 100〜600 ms 止めていた（j/k・フォーカス移動がもっさりしていた原因）。専用 tmux に 14 個の pane を立てて測ると、j を押してから選択が動くまでが p90 516 ms・最大 1.1 s → p90 約 75 ms・最大 約 130 ms になった
  - bash 3.2（macOS の `/bin/bash`）では、シグナルが `read -t` を中断しない（トラップは `read` が終わってから動く）。そのため、収集が終わったことで入力待ちを起こせず、**結果の取り込みは最大 1 秒（`TICK`）遅れる**
  - 収集の最中にフォーカスなどのイベント（`last_collect=-999`）があったときは、古い結果で今の状態（`FOCUSED` など）を上書きしないよう、届いた結果を捨ててすぐ取り直す。20 秒（`COLLECT_MAX_SEC`）固まった収集は捨ててやり直す。親の sidebar が終わっていたら、結果は書かない
  - 取り込み側（`apply_collected`）で重いのは `parse_records` の git。リポジトリ・worktree の判定は 60 秒（`GIT_TTL`）キャッシュし、期限切れの取り直しも 1 回の取り込みで 3 件まで（`GIT_REFRESH_MAX`。初めて見る dir は数えない）に分ける。**ブランチは git を呼ばず `<git dir>/HEAD` を毎回読む**ので、`checkout` にはすぐ追従する
  - 速度を測るとき: 専用ソケットの tmux に `exec -a codex sleep` の pane を十数個立て、`send-keys` → `capture-pane` で選択の罫線（`╭`）が動くまでを測る。`claude agents` の遅さは、0.26 秒 sleep する偽物（`AGENT_SIDEBAR_CLAUDE_BIN`）で再現できる。`bash -x` や `gdate` を足した計測は fork で数字が膨らむ
- クリックは SGR マウス報告（`ESC[?1000h` + `?1006h`）で受け取り、行→Agent の対応表で対象を決める。tmux の `mouse on` が前提
- ジャンプは `select-window -t <pane_id>` + `select-pane -t <pane_id>`（`scope=all` で別 session の Agent なら `switch-client` も行う）
- 設定: `@agent_sidebar_width`（既定 32）、`@agent_sidebar_scope`（`session` | `all`）、`@agent_sidebar_icons`（`nerd` | `plain`）。`.tmux.conf` に定義
- 見た目は Orca の worktree 一覧を意識したカード表示。 **リポジトリごと**の見出し（`── dotfiles ─────── 3`、右端は Agent の件数）で区切り、各 Agent は背景色を敷いた 3 行のカードで、左端のバーが状態色
  - **グルーピング**: cwd の git から判定する（`git rev-parse --path-format=absolute --show-toplevel --git-common-dir`）。worktree の `--git-common-dir` は本体の `.git` を指すので、同じリポジトリの worktree は 1 つのリポジトリにまとまる。サブディレクトリで動く Agent は、その worktree に含まれる。git 管理外はディレクトリ名で 1 グループ（home は `~`）。結果は cwd ごとに 60 秒キャッシュ（ブランチは別。下記）
  - **worktree / ブランチ**: 見出しには出さず、**各カードの 2 行目**に出す（同じリポジトリでも worktree ごとにブランチが違うため。以前は worktree ごとの小見出しにしていたが、カードに移した）。同じ worktree の Agent は並び順で隣り合う。git 管理外のディレクトリは、ブランチの代わりに親ディレクトリを出す
  - **並び順**: リポジトリは **window 順**（そのリポジトリの Agent が居る最も若い元の window 番号、同じ window なら pane 番号の若い順。それも同じならリポジトリのパス）→ worktree のパス → 元の window 番号 → 元の pane 番号 → session。cockpit での入れ替え（j/k）では動かない（枠に入った Agent は元の window・pane 番号を使う）。一方、`Ctrl-t S` などで window を並び替えたり、若い番号の window に Agent が増えたりすると、リポジトリのまとまりごと動く（window 番号は見出しに出さない。以前は動かないようにリポジトリ名の ABC 順にしていた）
  - 1 行目は **名前**、2 行目は **ブランチ**、3 行目は状態。常に 3 行（`名前 ……… 種別(右寄せ)` / ` ブランチ` / `[ ⠋ WORKING ] 待機理由 ……… 継続時間`）。リポジトリは見出しに出すのでカードには出さない。pane 番号と状態アイコン（●等）も出さない
  - **名前の優先順位**: 会話タイトル（`/tmp/claude-title-<sessionId>.txt`。statusline が書く。`/rename` の名前もここに入る）→
    トランスクリプトの `ai-title`（`~/.claude/projects/*/<sessionId>.jsonl` の `{"type":"ai-title","aiTitle":"…"}`。Claude Code 自身が書くので、
    statusline が動いていないセッションでも取れる。末尾 300KB だけ読み、`/tmp/tmux-agent-sidebar-titles.txt` に 30 秒キャッシュ）→ セッション名（`~/.claude/sessions/<pid>.json` の `nameSource` が `derived` 以外のとき。
    `derived` は「ディレクトリ名 + 英数字」で情報が無いので使わない）→ project（cwd 末尾）。名前が無いカードは 1 行目が project（cwd 末尾）になる
  - 状態は背景色付きのピル（WORKING=黄 / WAITING=赤 / DONE=緑 / IDLE=くすんだ灰緑 / UNKNOWN=灰）。IDLE（入力待ち）と DONE（完了・未読）は同じ緑系だが、DONE だけカード全体に強い緑の色味（背景 28）と鮮やかなピルを付けて「新しい結果がある」を目立たせる。IDLE は存在感を抑え、緑は左端のバーと状態ピル（色 65）だけで、カードの背景は通常のカードと同じ（以前は暗い緑の背景 22 で、選択中の IDLE が DONE と同じ色になり紛らわしかった）。working のピルの中でスピナーが回る（`read -t` が整数秒のため 1 秒 1 コマ）
  - 先頭行に状態別の件数（カードのバーと同じ色の `▎1 ▎1`）
  - **選択**（カーソル）と**現在地**（いま見ている pane）は別の表現にして混同を避ける
    - 選択: カードを **オレンジの角丸罫線 `╭─╮ │ │ ╰─╯` で丸ごと囲む**。カード間の区切り行を罫線に兼用するので行数は増えない（区切り行は選択時に上辺/下辺になる）
    - 現在地: 左端を **シアンの `▶`**、project 名を **シアンの太字**にする（選択中は左端が罫線になるため名前の色だけで示す）
  - 文字幅は `char_width`（UTF-8 のバイトからコードポイントを復元して判定。East Asian Ambiguous の `’ “ — → ▶` や罫線は 1 桁、CJK・絵文字は 2 桁）で数える。
    以前は ASCII 以外を一律 2 桁と数えていて、`’` や `—` を含む行で右端の罫線が左へずれていた。
    さらにカードの右端の縁は `ESC[row;colH` で桁を指定して描くので、幅の見積もりがずれても縁の位置は動かない
  - 状態に応じてカードの背景に色味を付ける（WAITING=暗い赤、DONE=強い緑。IDLE は色味なし。選択中は一段明るい）
  - **下部欄は 2 つの区画**（どちらも `── 名前 ───` の見出し。端末の高さが 14 未満のときは両方とも出さない）: `── USAGE ──`（データがあるときだけ。上）と `── TOOLS ──`（常に。下。操作して使う道具をまとめる: Tasks 欄（ディレクトリが決まるときだけ）、その下の最下行が WEB 欄。Daily は一覧の先頭のカードに移した）。見出しの名前は `FOOTER_TOOLS_TITLE`、描画は `footer_heading`
  - 下部に固定の `── USAGE ──` 欄で Claude Code の 5h / 1w レートリミット使用率（バー + % + リセットまでの残り時間。色は `tmux-rate-limits` と同じ段階で 80% 以上は赤）を表示。元データは `statusline.sh` が書く `/tmp/claude-rate-limits.json`。端末の高さが 14 未満、またはファイルが無いときは出さない
  - **リセット時刻を過ぎた窓は出さない**（その後の使用率が分からない古い値のため。契約を替えて `statusline.sh` が書かなくなったファイルの値が、出続けないようにする）。5h だけ過ぎていれば 1w だけ出す
  - **従量課金（usage credits）の行**: データがあれば `💳 $29.84 / $1,300   2%` を 5h / 1w の下に 1 行足す（`💳` は絵文字で 2 桁幅なので、5h / 1w のラベルと列がそろう。StatusLine の 💰 はセッションの推定コストなので、混ざらないよう別の絵文字にした）。サブスクなら 5h / 1w、従量課金なら 💳、両方のデータがあれば全部出る（アカウントごとにデータの有無で決まり、契約の判定はしない）。
    元データは `fetch-usage-credits.sh` が書く `/tmp/claude-credits.json`（`AGENT_SIDEBAR_CREDITS` で変更）。色は **今月の着地予想が上限（= 月の予算）を超えそうか**で変わる（下記）。上限なしなら支出だけ。幅に収まる範囲で 金額 → 上限 → 使用率 → 古さ の順に出す。
    取得が 15 分以上止まっている値には経過時間（`3h` など）を添える。`is_enabled` が false なら出さない。取得は `statusline.sh` が TTL 切れのときに裏で起動する（sidebar は読むだけ）
    - **色 = 今月の着地予想**（`calc_credits_landing`）: 着地予想 = 使用額 × 今月の営業日数 ÷ 今日までに経過した営業日数（営業日 = 平日。祝日は考慮しない）。上限に対する割合で、70% 以下 = 緑（`108`、余裕）/ 70% 超〜100% 以下 = 黄（`220`、注意）/ 100% 超 = 赤（`196`、上限を超えそう）。境目は `CREDITS_LAND_WARN_PCT` / `CREDITS_LAND_ALERT_PCT`
      - 月の上限は時間の経過を見ないと意味が変わる（月初の使用率 30% は使いすぎ、月末の 30% は余裕）ため、使用率の絶対値ではなくペースで判定する。業務で使うので土日を除いて数える
      - 予想できないときは、今の使用率の段階の色（`limit_color`）に戻る: 上限なし / 取得が止まった古い値（15 分以上）/ 月初で営業日がまだ 1 日も経っていない（1 日が土日など。0 で割らない）。月初の数日は予想がぶれやすいが、特別扱いはしていない（月初に様子を見て決める）
      - 今日の日付はテスト用に `AGENT_SIDEBAR_TODAY=YYYY-MM-DD` で固定できる（macOS の `date -j -f`）
    - **身近なものの絵文字で価値を見せる**: 💳 の行の下に、使った額を「同じ値段のもの」に分解して並べる（`$9.67` → `🍜🧃🧃`、`$200` → `🚄🚄`、`$1,000` → `📱`）。ドルだけだと日本人には大きさが想像しにくいため
      - はしご（`CREDITS_LADDER`。大きい単位から。ドル建てなので為替の設定は要らない）: `📱 $1,000`（iPhone 17 ≒ ¥15 万）/ `🎮 $400`（Switch 2 ≒ ¥6 万）/ `🚄 $100`（新幹線 東京〜新大阪 ≒ ¥1.5 万）/ `🍻 $33`（飲み会 1 回 ≒ ¥5,000）/ `🍜 $7`（ラーメン ≒ ¥1,000）/ `🧃 $1`（ジュース ≒ ¥150）。1 ドル = 約 150 円で丸めた値
      - 大きい単位から順に使い、端数（$1 未満）は捨てる。隣り合う単位の比は 3〜5 倍で、`$32.43` は `🍜🍜🍜🍜🧃🧃🧃🧃`、`$33` で `🍻` に繰り上がる。個数は幅に収まる範囲（幅 32 で 13 個）までで、超える分は小さい単位から切り捨てる
      - ドル以外の通貨、$1 未満、credits が無効のときは出さない。値段は変わる（2026 年は Switch 2 が 5 月、iPhone が 7 月に値上げ）ので「≒」の目安。品目や値段を替えるときは `CREDITS_LADDER` を直す（絵文字は異体字セレクタなしで 2 桁幅のものにする。`✈️` のような VS16 付きは端末によって幅が崩れる）
  - **Codex の使用量の行**: データがあれば `🤖 2,542 / 20,000  13%`（`🤖` は画像モードなら Codex のアイコン画像。下記）を、USAGE 区画の最後（💳 と絵文字の行の下）に 1 行足す。単位は **Codex のクレジット**（ChatGPT の「使用状況 > 月間上限」の `2,542/20,000 クレジット使用済み` と同じ値。1 クレジット ≒ $0.04 で、20,000 が $800）。色は 💳 と同じ **今月の着地予想**（`landing_pct` / `landing_color` を共有）。取得が 15 分以上止まっていれば経過時間を添え、着地予想は使わない
    - 元データは `tmux-agent-codex-usage` が書く `/tmp/codex-usage.json`（`AGENT_SIDEBAR_CODEX_USAGE` で変更）。`codex app-server`（stdio）へ JSON-RPC `account/rateLimits/read` を 1 回送り、`individualLimit`（`limit` / `used` / `resetsAt`）を読む。モデルは呼ばれず、約 0.7 秒。Codex 自身のログインを使うのでトークンは扱わない
    - ⚠️ **app-server は experimental**。形が変わったら取得失敗として扱い、前回の値を消さず、表示もしない。`individualLimit` が無いアカウントは `enabled=false` を書いて出さない
    - ⚠️ **Business プランでは `credits.balance` / `primary` / `secondary` が null**（残高も 5h / 1w の枠も無い）。出せるのは個人の月間上限だけ。Plus / Pro など別プランの形は未確認（`individualLimit` が無ければ出さないだけ）
    - 取得は sidebar が `CODEX_REFRESH_SEC`（60 秒）ごとに裏で起動する（`statusline.sh` は Claude 専用で、Codex だけ使う人には走らないため）。スクリプト側にも TTL（300 秒）・ロック（`.lock`）・直近の試行（`.attempt`）があり、ほとんどの起動は何もせず終わる。裏で動く `codex app-server` は sidebar の子なので、Agent としては検出されない（sidebar の pane は検出の対象外）
    - 環境変数: `AGENT_SIDEBAR_CODEX_USAGE_BIN`（取得コマンド。テストでは `true` にして本物の codex を起動しない）/ `AGENT_CODEX_USAGE_CACHE` / `AGENT_CODEX_BIN` / `AGENT_CODEX_USAGE_TTL`。手動で試すなら `tmux-agent-codex-usage --force`
    - テスト: `test_agent_codex_usage.py`（偽の codex で取得・TTL・失敗・ロック）、`test_agent_sidebar_usage.py`（行の描画・色・並び）
    - **USAGE 欄の行頭**（`usage_label`）: 画像モードのときは、`💳`（Claude の credits）の行が **Claude のアイコン**、Codex の行が **Codex のアイコン**になる（Agent 一覧のカードと同じ画像・同じ 2 桁幅）。画像で示せないとき（text モード・passthrough なし・アイコンが読めない）は絵文字（`💳` / `🤖`）のまま。5h / 1w の行は文字ラベルのまま
  - **種別アイコン（画像）** `@agent_sidebar_type_icon`: `text`（既定。project 名の右に `Claude` / `Codex` の文字）| `image`（project 名の左に 2 桁 × 1 行の画像。project 名の幅が増える）
    - 画像は `tmux/assets/agent-icons/{claude,codex}.png`（出所は同ディレクトリの `NOTICE.md`。Simple Icons の SVG を色付け・PNG 化したもの）
    - Kitty graphics protocol の **Unicode placeholders** を使う: 画像データを tmux のパススルー（`ESC P tmux ; … ESC \`）で端末へ一度登録し、
      カードには `U+10EEEE` + 行/列の結合文字（`U+0305` / `U+030D`）の文字を置く（前景色の 256 色番号が画像 ID）。画像が文字として扱われるので、
      window 切り替え・再描画で残像が出ない。10 秒ごとに登録し直す（端末の再接続で消えても戻る）
    - `allow-passthrough on`（既定は off）・Ghostty（Kitty graphics 対応）・アイコンが読めること、が条件。満たさなければ自動で `text` に戻る
    - 画像 ID は 250 / 251（他のアプリと衝突しにくい値）。tmux のパススルーは表示中の window の pane からしか端末へ届かない
  - アイコンは Nerd Font 前提（`@agent_sidebar_icons nerd`）。`plain` にすると記号なしになる
  - 継続時間は `~/.claude/sessions/<pid>.json` の `statusUpdatedAt`、ブランチは cwd の git dir（worktree なら `<本体>/.git/worktrees/<名前>`）の `HEAD` ファイルを毎回読む（fork しない。detached HEAD なら短縮 SHA の 7 桁）
  - カードは常に 3 行（見出し・区切り行は別。リポジトリごとに「見出し → [区切り → カード]… → 閉じの区切り」）。収まらない分は `+N more` にし、選択に追従してスクロールする
- Claude: `claude agents --json`（約 0.2 秒）と各セッションの更新時刻を `/tmp/tmux-agent-sidebar-claude2.txt` に 3 秒キャッシュして全 sidebar で共有。pid の祖先をたどって pane に紐付ける。status は working / waiting / idle。未読の完了は `tmux-claude-agents-status` の状態ファイルを参照して done 表示
- Codex: ps の引数（`codex` 本体、または `node .../codex`）で検出して pane に紐付ける。**状態・名前・モデルは、Codex の常駐デーモンのスレッドから取る**（下記）。取れないときは unknown（推測しない）
  - 取得元: Codex の常駐デーモン（`~/.codex/app-server-control/app-server-control.sock`。unix ソケット上の WebSocket）。TUI の codex はこのデーモンにつながっていて、`thread/loaded/list`（ロード中のスレッド）と `thread/read`（`includeTurns: false`。状態 `status` を含むメタデータ）で起動中の Codex が分かる。読み取りだけで、スレッドは変更しない。約 0.2 秒
  - `tmux-agent-codex-threads` が、スレッドごとに `X|threadId|cwd|status|flags|name|model|effort|since|updatedAt` の 1 行を `/tmp/tmux-agent-sidebar-codex.txt`（`AGENT_SIDEBAR_CODEX_THREADS_CACHE`）へ書く。sidebar が `CODEX_THREADS_TTL`（3 秒）ごとに裏で起動する（複数の sidebar で共有。`.attempt` で重複起動を防ぐ）。`CODEX_THREADS_MAX_AGE`（30 秒）より古い内容は読まない。デーモンに届かないときは **空のキャッシュを書く**（古い状態を残さない）。サブエージェント（`parentThreadId`）と一時スレッド（`ephemeral`）は含めない。`--stdout` で書かずに確認できる
  - 状態: `idle` → IDLE / `active` → WORKING / `active` + `waitingOnApproval` → WAITING（補足 `approval`）/ `active` + `waitingOnUserInput` → WAITING（補足 `input`）/ それ以外（`notLoaded` / `systemError`）→ unknown。名前はスレッドの `name`（無ければ project）、3 行目の補足は `model effort`（待ちのときは待ちの種類）。**DONE（完了して未読）は出さない**（Claude の DONE は statusline の状態ファイル由来で、Codex には無い）
  - 経過時間: API に状態の開始時刻が無いので、キャッシュを書くときに前回と比べ、状態（status + flags）が変わった時刻を `since` に持つ。初めて見た idle は `updatedAt`、初めて見た active は今
  - ⚠️ **スレッドと pane は cwd で対応付ける**（API に pane の情報が無いため）。cwd は実体のパス（`realpath`）にそろえて、tmux の `pane_current_path` と比べる。**一意なときだけ**使う（その cwd の Codex の pane もスレッドも 1 つだけ）。
    同じ cwd に複数あるときは、**pane のタイトル**で見分ける: Codex の TUI は pane のタイトルを `スレッド名 | ディレクトリ…` にするので（`tmux list-panes -F '#{pane_title}'`）、先頭の `スレッド名` が、その cwd のスレッドの `name` と **ちょうど 1 つずつ**一致するときだけ対応づける（pane が 1 つでスレッドが複数のときも、一致すれば使う）。
    タイトルが `名前 | …` の形でない・同名の pane が複数・一致するスレッドが無い、のときは、推測せず unknown にする（スレッドの名前を変えると、タイトルも変わる想定。名前が長くて切り詰められたときの形は未確認で、その場合は一致せず unknown になる）。
    タイトルは自由な文字列（`|` を含む）なので、collect では `P` の欄に混ぜず、`Q|pane_id|pane_title` の別の呼び出しにしている
  - ⚠️ **app-server は experimental**。形が変わったら取得失敗として扱い（空のキャッシュ）、unknown に戻る。`active` と待ちのフラグは、スキーマ上の定義で、実機では `idle` だけを確認した（作業中の Codex での確認は未）
  - `tmux-agent-web` も同じ規則（`build_agents` の `codex_threads` と `pane_titles`。取得は同じスクリプトの `--stdout`、環境変数 `TMUX_AGENT_WEB_CODEX_THREADS_BIN`。空なら使わない）。検出の仕様を変えたら両方を直す
  - 環境変数: `AGENT_SIDEBAR_CODEX_THREADS_BIN`（テストでは `true` にして本物のデーモンへ問い合わせない）/ `AGENT_CODEX_SOCK`（ソケットの場所）
  - テスト: `test_agent_codex_threads.py`（偽のデーモンを unix ソケット上の WebSocket で立てて取得）、`test_agent_sidebar_usage.py` の `test_codex_*`（カードの状態・名前・曖昧なときの unknown・同じ cwd をタイトルで見分ける）、`test_agent_web.py` の `DetectTest`
- 内部は共通レコード `R|session|window|window_name|pane|type|pane_id|active|project|status|detail|elapsed_sec|name|cwd`（`type` は `Claude` / `Codex` / `Shell`）。検出（awk）と表示（render）を分離しているので、状態判定の追加は collect 側だけで済む
- 環境変数（主にデバッグ用）: `AGENT_SIDEBAR_INTERVAL`、`AGENT_SIDEBAR_CLAUDE_BIN`、`AGENT_SIDEBAR_CLAUDE_CACHE`、`AGENT_SIDEBAR_SESSIONS_DIR`、`AGENT_SIDEBAR_RATE_LIMITS`、`AGENT_SIDEBAR_ICON_DIR`、`AGENT_SIDEBAR_ALERT_STATE`、`AGENT_SIDEBAR_PROJECTS_DIR`、`AGENT_SIDEBAR_TITLE_CACHE`、`AGENT_SIDEBAR_DEBUG=1`（stderr を捨てない）

**既知の制限**:
- 別の Mac へ移したときは `~/.tmux/scripts` へのリンクが必要（git では運ばれない）。「初期セットアップ」のとおりディレクトリごとリンクする（以前のファイルごとのリンクは、スクリプトの追加時に漏れていた）。リンクが無いと `C-t b` / `C-t B` が `no such file or directory: ~/.tmux/scripts/tmux-agent-sidebar-open` で失敗する
- tmux-resurrect で復元すると、sidebar pane は空のシェル pane になる（`C-t b` を押す前に邪魔なら閉じる）
- 既存 window へは自動追加しない（必要な window で `C-t b`）
- 起動中のスクリプトを書き換えると bash が壊れた読み方をするため、スクリプトを更新したら sidebar は閉じて開き直す
- **cockpit の slot（`tmux-agent-cockpit-slot`）も常駐する**。スクリプトを更新しても、起動済みの slot は古いコードのまま動く（予定表の作業のクリックが効かなかった実例）。slot を直したら、cockpit を閉じて開き直すか、slot の pane だけを `tmux respawn-pane -k -t <slot の pane_id> ~/.tmux/scripts/tmux-agent-cockpit-slot` で再起動する（slot の pane は `@agent_cockpit_slot_pane=1`。Agent の pane ではないので、再起動しても会話には影響しない）
- **sidebar の生死の記録**: stderr を捨てているため、放置中に sidebar が消えても理由が残らなかった。そこで `/tmp/tmux-agent-sidebar-life.log`（`AGENT_SIDEBAR_LIFE_LOG`）に、起動時 `START`、終了時 `EXIT reason=<経路> status=<終了ステータス>` を 1 行ずつ追記する（200KB を超えたら末尾 300 行だけ残す）。reason は `SIGINT` / `SIGTERM` / `parent_gone` / `read_failures` / `collect_empty` / `cockpit_no_main_panes` / `no_main_panes` / `quit_key`（SIGHUP は無視するので、`SIGHUP` は出ない。下記）。暴走をウォッチドッグが止めたときは `WATCHDOG kill pid=… cpu=…%` の行が残る。**`EXIT` の行が無いまま止まっている sidebar は、SIGKILL など trap できない強制終了**（外から殺された）。cockpit の sidebar は終了時に `teardown` で Agent を元へ戻すので、`EXIT` が残っているのに Agent が枠に残っているなら teardown の失敗を疑う
  - 本体を `main()` に包み、末尾を `main "$@"; exit $?`（**必ず 1 行**。別の行だと main から戻ったあとに書き換え後の内容を読んで暴走する）にしたので、**この版で起動した sidebar** は書き換えの影響を受けない。それ以前に起動したものは従来どおり開き直す
  - 端末が消えて `read` が即失敗し続けると、ビジーループで CPU を使い切る（pane が閉じたのに残った sidebar が約 8 日間 99% で居座った実例がある。SIGTERM が効かず `kill -9` が要った）。bash 3.2 は `read -t` のタイムアウトも EOF も終了ステータス 1 で区別できないため、`note_read_failure` が「同じ秒に 20 回を超えて失敗したら終了」で検知する（通常のタイムアウトは 1 秒に高々 2 回）
  - **`read -t` の最中に届いたシグナルの trap で暴走する（bash 3.2）**: SIGHUP の trap（`exit 0`）が `read` の最中に動くと、`cleanup` の `rm` の子を回収できないまま、またはその前に、シグナルハンドラの中（`sample` では `_sigtramp` だけ）で CPU 100% になり、SIGTERM も効かなかった（5 日間居座った実例。`rm` のゾンビを子に持つ）。bash 3.2 は `read` の最中のシグナルの trap を、ハンドラの中で即座に実行するため。記録つきのコピーでテストを繰り返して再現・特定した（ベル・音のテストで 1〜3 周に 1 回）
    - **HUP は trap しない（`trap '' HUP`）**: 端末が消えれば `read` が即失敗するので `note_read_failure` が、tmux サーバーごと消えたら `parent_gone` が、通常の文脈で終了させる。INT / TERM は trap では印（`QUIT`）だけ立て、メインループの先頭（とプレビューの待ちループ）で `exit` する
    - **`parent_gone`**: 起動時の親（tmux サーバー）が居なければ終了（`kill -0`。親が PID 1 以下のときは見ない）。**`cpu_watchdog`**: 別プロセスで本体の CPU を見て、60% 以上が 3 回（20 秒間隔）続いたら、cockpit なら `teardown` してから SIGKILL。本体が居なくなれば自分で終了する（cleanup では止めない: 終了処理のあとで回った実例があるため）。`AGENT_SIDEBAR_WATCHDOG_SEC` / `_CPU_PCT` / `_STRIKES`
    - 再現のしかた: ベル・音・`tasks_t_` のテストを `AGENT_SIDEBAR_WATCHDOG_SEC=60` で繰り返し、親が 1 で CPU が高い sidebar を探す。sidebar の先頭に `trap … DEBUG` で実行コマンドを書き出す記録を埋め込んだコピーを作り、テストの `SIDEBAR` を差し替えると、止まる直前のコマンドが分かる（`BASH_ENV` は、読み込み中の `$0` が `bash` になるので使えない）
  - 取り残しの疑いがあるときは `ps -Ao pid,ppid,%cpu,etime,command -r | grep tmux-agent-sidebar` で、親が 1 で CPU が高いものを探す
  - テスト: `test_agent_sidebar_usage.py` の `SidebarSurvivalTest`（tmux を使わない。`read` の失敗・`parent_gone`・ウォッチドッグ）と、`test_pane_だけが閉じても_sidebar_は終了する` / `test_window_が閉じても_sidebar_は終了する`（サーバーが生きたまま閉じても、HUP を無視した sidebar が `read_failures` で終了する）

### Agent cockpit (tmux/scripts/tmux-agent-cockpit*)
左に sidebar、右に「sidebar で選択した Agent の **本物の pane**」を出す専用 window。この window だけで、あらゆる window の Claude Code / Codex を確認・指示出しできる。
本物の pane なので、カーソル・上へのスクロール（コピーモード）・マウス・貼り付けがそのまま使える（`capture-pane` の代理表示では出来ない）。

**キー**:
- `Ctrl-t B` → cockpit window を開く（あれば移動）。開くと、選択中の Agent が右の枠に入る。**window があっても sidebar が消えていれば、sidebar を付け直す**（放置中に sidebar だけが終了した場合に、window を選ぶだけでは再開できなかった）
- cockpit の sidebar で `j` / `k`（`↓` / `↑`、ホイール）→ 右の枠の Agent が切り替わる（フォーカスは sidebar のまま）。`Enter` / `l` / `h`、または Agent の行を **クリック** → 右の枠へフォーカス（クリックは、その Agent に切り替えてからフォーカスも移す。戻るのは `Ctrl-t h`）
- **Claude Code の通知（terminal-notifier）をクリック** → cockpit があれば、**元の window へ飛ばず、cockpit の右の枠へその Agent を入れて、そこへフォーカスする**（`claude/hooks/focus-tmux-pane.sh` が `tmux-agent-cockpit show <pane_id>` を呼ぶ）。sidebar の選択も、`@agent_new_pane`（`n` と同じ経路）で追従する。cockpit が無い session、枠へ入れられなかったとき、Agent がすでに cockpit の中にいるときは、従来どおり対象の window・pane へ飛ぶ。tmux の外から呼ばれるので、ソケットは `FOCUS_SOCKET_PATH`（`TMUX=<ソケット>,0,0` で cockpit スクリプトへ渡す）。環境変数 `FOCUS_COCKPIT_BIN`（cockpit スクリプトの場所）・`FOCUS_LOG` はテスト用
- **cockpit を閉じて開き直しても、直前の選択に戻る**: cockpit の sidebar は、選択（Agent）とダッシュボードの表示が変わったときだけ、tmux のグローバル option `@agent_sidebar_last_sel`（`pane_id|種別`）と `@agent_sidebar_last_view`（`daily` か空）に書く（変化のないときは tmux を呼ばない）。起動した最初の 1 回だけ読み戻す。優先順位は、すでに枠に入っている Agent（sidebar だけを付け直したとき）→ 保存した選択 → 既定（いま見ている Agent、無ければ先頭）。保存した Agent が無くなっていれば既定になる。ダッシュボードを出していたなら、ダッシュボードに戻る。option は tmux が生きている間だけ残る（tmux を再起動すると pane_id が変わるため、既定に戻る）。通常の sidebar は対象外（右の枠が無く、選択の意味が薄いため）
- cockpit の sidebar で `d` → Daily カードへ移って、右の枠に Daily ダッシュボードを出す / もう一度で直前の Agent へ戻る（詳細は「Agent Sidebar」の `o` の項）
- `Ctrl-t &` → cockpit window では **先に Agent を元へ戻してから**閉じる（通常の window は従来どおり確認つき kill-window）
- cockpit の sidebar で `q`（または `Ctrl-C`）→ 枠の Agent を元へ戻し、不要になった交換用の枠も消して、**cockpit window ごと閉じる**（通常の sidebar では `q` は何もしない。閉じるのは `Ctrl-C`）
- 「いまアクティブな pane の Agent」(`▶`)は通常 2 秒ごとの収集で更新されるが、フォーカスが動く操作（Enter / フォーカスイベント）の直後は、動き先が分かっているので手元で先に反映してから収集をやり直す（約 30ms で変わる。以前は 1〜2 秒）

**見た目（選択中のカード）**: cockpit の sidebar では、選択中のカードを右の枠と結ぶ（選択 = 右の枠に出ている Agent なので、通常 sidebar の罫線カーソルと現在地の `▶` を一つにまとめる）。橙は「ここに注目」を示し、**形**でフォーカス位置を区別する。
- sidebar にフォーカス（選んでいる最中）= **橙で塗りつぶしたタブ**（背景 130、左端に明るい縁 `█` 208）。塗りつぶしなので状態色は隠れる（ピルは残る）。塗りの上で読めるよう補助の文字色を明るくする
- 右の枠にフォーカス（Enter で移った後・操作している最中）= **状態色のカードを橙（208）の角丸罫線で囲む**。WAITING / DONE などの色味が戻り、罫線は通常の sidebar のカーソルと同じ作り（区切り行を兼用するので行数は増えない）
- どちらも、中段の行末に右の枠を指す矢印（Nerd Font の Powerline `U+E0B0`。`@agent_sidebar_icons plain` のときは `▶`）を置く。矢印の色はタブでは塗りの色、罫線のときは橙
- 通常の window の sidebar は従来どおり罫線のカーソル（sidebar にフォーカスがあるときだけ）

**仕組み**:
- 右の枠には「交換用 pane（slot、`tmux-agent-cockpit-slot`）」が 1 つだけある。Agent を選ぶと、その Agent の pane と slot を `swap-pane` で入れ替える
  （Agent は枠に入ってサイズも枠に合い、slot は Agent の元の位置に移って「cockpit に表示中」と出す）。切り替えは、元へ戻してから次を入れる（slot は使い回す）
- 状態は tmux の option: window `@agent_cockpit`（=1）/ `@agent_cockpit_slot` / `@agent_cockpit_shown`、pane `@agent_cockpit_slot_pane` / `@agent_origin_widx` / `@agent_origin_wname` / `@agent_origin_pidx`
  （枠に入っている Agent の元の window 番号・名前と pane 番号。sidebar は、cwd からリポジトリを判定するので、枠に入っても所属は変わらない。元の window 番号・pane 番号は、worktree 内の並び順に使う。
  pane 番号を記録しないと、cockpit 内の番号で並べ替わってしまい、j/k のたびにカードの順番が入れ替わる）
- `tmux-window-name` は cockpit window と slot を計算から外す（Agent の入れ替えで window 名が変わらないように）
- 制御は `tmux-agent-cockpit open | show <pane_id> | restore | teardown | close | heal`。`teardown` は sidebar の終了時に呼ばれ、`restore` で Agent を戻したあと slot を消す（Agent を戻せなかったときは、巻き込まないよう何も消さない）。`heal` は、枠の Agent が終了して slot が元の window に取り残されたときに slot を cockpit へ戻す（`join-pane` は既定で sidebar と slot を 1:1 に分けてしまうので、戻したあと sidebar を `@agent_sidebar_width` の幅へ直す。slot を作り直すときも同じ）
  （sidebar は起動時と、cockpit の main pane が 0 になったときに呼ぶ。直後に次の Agent が自動で枠に入る）
- `show` は高速パスで動く: 状態の確認を `list-panes -a` の 1 回にまとめ、「元へ戻す → 元の位置を記録 → 入れ替え → 記録」を tmux の複合コマンド（`;` 区切り）1 回で実行する
  （以前は tmux を約 25 回呼んで約 130ms、今は約 26ms）。**外部コマンドの起動（exec）を数えて減らしている**: セキュリティ製品の検査などで exec が 1 回 0.3 秒ほどかかる環境では、j/k の待ちが exec の数に比例するため。
  高速パスの起動は bash 本体 + tmux 2 回（`list-panes -a` と複合コマンド）だけで、`dirname` は使わず（`${0%/*}`）、自分の window は取得済みの一覧から引く（`display-message` を別に呼ばない）。sidebar の `save_cockpit_selection`（選択の保存）は背景で実行し、入力ループを止めない。
  テスト `test_agent_cockpit_show.py` が、PATH 上の偽物で tmux / dirname の起動回数を数えて守る。想定外の状態（slot が無い・表示中の pane が消えた・複合コマンドが途中で失敗）は、確実に直せる従来の処理（`do_show_slow`）に任せる。
  sidebar は j/k で、入れ替えを待たずに先に選択の罫線を描き、そのあとで入れ替える（罫線は約 13ms で動く）
- `display-message -t <存在しない pane>` はエラーにならず空を返すので、pane の存在確認は返ってきた `#{pane_id}` の一致で行う

**危険な点（重要）**: Agent が枠に入っている間に cockpit window を **tmux の外から** 閉じると、Agent も終了する。tmux には「閉じる直前」のフックが無い（`window-unlinked` 等は閉じた後）。
守れる経路: `prefix + &`（差し替え済み）、sidebar の終了、次回起動時の `heal`。**守れない経路**: `prefix :` から `kill-window` を直接実行、`kill-session`、tmux サーバーの終了。
その場合も会話の記録は残る（`claude --resume`）が、実行中の処理は失われる。

### メニューバー（SwiftBar）(tmux/swiftbar/)
Mac のメニューバーに、Agent の状態を常時出す。tmux の外（Ghostty を見ていないとき）でも、WAITING / DONE に気づける。Dock のバウンス・音（sidebar）と同じ目的の、常時表示版。
- **表示**: タイトルは `🔴1 🟢2 🟡1`（WAITING / DONE / WORKING の件数。どれも無ければ `🤖 <Agent の数>`）。開くと **要確認（WAITING・DONE）→ 作業中 → 待機** の順に、`🔴 リポジトリ / 名前 · WAITING 3m` の 1 行ずつ。**項目をクリック**すると、通知のクリックと同じ処理（`claude/hooks/focus-tmux-pane.sh`）でその Agent へ飛ぶ（cockpit があれば右の枠へ入れて、Ghostty を前面に出す）。サブメニューは付けない（付けると、クリックが「ジャンプ」でなく「開く」になるため）
- **仕組み**: プラグイン `tmux/swiftbar/tmux-agents.10s.py`（ファイル名の `10s` が更新間隔。検出が数百 ms かかるので短くしない）が、`tmux-agent-web --list-agents`（sidebar と同じ検出の Python 版。サーバーは起動せず、認証もポートも要らない読み取りだけ。JSON を出して終了）を呼んで整形する。tmux のソケットは `tmux display-message -p '#{socket_path}'` で求める。SwiftBar の PATH は最小限なので、プラグインが `~/.local/bin`（claude）と `/opt/homebrew/bin`（tmux）を足す
- **導入**: `brew install --cask swiftbar` → プラグインのフォルダを `tmux/swiftbar` にする（`defaults write com.ameba.SwiftBar PluginDirectory -string ~/dotfiles/tmux/swiftbar`、または SwiftBar の初回の選択）→ SwiftBar を起動。**このフォルダには、プラグイン以外の実行ファイルを置かない**（SwiftBar が全部プラグインとして実行する）。メニューバーの項目が多くて隠れるときは、Cmd を押しながらアイコンをドラッグして並べ替える
- 検出の仕様（`build_agents`）を変えたら、`--list-agents` の出力も変わる（sidebar とは別実装なので、`tmux-agent-web` 側を直す）
- 環境変数（テスト用）: `TMUX_AGENTS_SWIFTBAR_LIST_BIN`（一覧のコマンド）/ `_FOCUS_BIN`（ジャンプのスクリプト）/ `_SOCKET`（tmux のソケット。空なら「tmux が動いていません」）
- 既知の制限: 件数は WORKING・WAITING・DONE だけ（IDLE は数えない）。DONE（未読）の判定は、状態ファイル（ステータスバーの `--state-only` が更新）に依る。クリックしても、メニューバーの表示は次の更新（10 秒以内）まで変わらない（`refresh=true` で、クリック直後には更新する）
- テスト: `test_swiftbar_plugin.py`（偽の一覧で、件数・並び・クリックの引数・`|` の無害化・取得失敗）

### Agent Web (tmux/scripts/tmux-agent-web)
スマホのブラウザから、この Mac の tmux 上の Claude Code / Codex を **確認・操作**する小さな Web サーバー（Python 3 標準ライブラリのみ）。
メニュー（☰）に sidebar と同じ Agent 一覧、メインに選んだ Agent の pane、下に入力欄とクイックキー（`/` / Esc / Tab / ⇧Tab / 矢印 / Enter / ^C / y / n / 1-3 / ⌫）。
`/` は Claude Code のスラッシュコマンドのメニューを開く（空の入力欄に `/` を 1 文字だけ送る。続きは入力欄で打って送信するか、↑↓ と Enter で選ぶ）。送れるキーは許可リストのみ（`/ y n 1-9` と名前つきキー）。
**入力欄の送信ボタン**は、文字があるときは **「入力」= 文字を入れるだけ（Enter は押さない）**、空のときは **「⏎」= Enter を押す**。
Enter まで一度に押すと、`/` やスキルの補完（Tab・↑↓で選ぶ）を使えないため。文字を入れたあと、補完を選んで、⏎ で確定する。
文字があるときだけ出る **「入力+⏎」**は、従来どおり「文字を入れて Enter まで」を 1 回で済ませる（デスクトップでは Ctrl/Cmd+Enter も同じ）。
1 行の文字は **キーボードで打った形**で届ける（`paste-buffer` の `-p` なし。補完メニューは、貼り付けでは出ないため）。**改行を含む文字だけ**、貼り付け（bracketed paste）の形にする。
文字は `load-buffer` の標準入力で渡すので、「;」で終わる・「-」で始まる文字も、tmux の引数として誤解釈されない（`send-keys -l` だと崩れるため、使わない）。

**起動**（必要なときだけ。常駐させない）:
- **sidebar の `w`**（モード auto → on → off。**auto = 自宅のネットワークなら ON、離れたら OFF**）と `W`（URL のコピー）、`H`（いまのネットワークを自宅に登録 / 解除）。on にしたとき URL がクリップボードに入る（ユニバーサルクリップボードでスマホに貼れる。auto の起動ではコピーしない）。詳細は上の「Agent Sidebar」
- 起動引数を変えたいときは tmux の option: `set -g @agent_web_args '--read-only --idle-timeout 120'`（空白区切りの単純なフラグだけ。サーバー起動中の変更は、次の起動から効く）
- 端末から直接:
```bash
~/.tmux/scripts/tmux-agent-web --copy        # LAN 側 IP で待ち受け。URL をクリップボードへ
~/.tmux/scripts/tmux-agent-web --read-only   # 閲覧のみ
~/.tmux/scripts/tmux-agent-web-toggle status # ON host:port / OFF（トークンは出さない）。ほかに start / stop / toggle / url
~/.tmux/scripts/tmux-agent-web-toggle mode next # auto → on → off。home add / remove / status で自宅の登録
```
他のオプション: `--host IP`、`--port N`（既定 8765）、`--idle-timeout 分`、`--allow-host 名前`、`--state-file パス`。端末に出る URL の `#token=…` つきで開く（トークンは起動のたびに変わる。`TMUX_AGENT_WEB_TOKEN`（20 文字以上）で固定できる）。
スマホは同じ Wi-Fi に繋ぐ。mDNS 名（`<LocalHostName>.local`）でも開ける。
**二重起動はしない**（状態ファイルの pid が生きていれば「すでに起動しています」で終了）。SIGTERM（`w` の OFF）でも Ctrl+C と同じ後片付け（状態ファイルの削除）をする。
状態ファイル `~/.cache/tmux-agent-web/state.json`（`TMUX_AGENT_WEB_STATE` で変更）は **トークンつきの URL を含む**ので、本人だけが読めるディレクトリ（0700）・ファイル（0600）にしている。サーバーのエラーログは同じディレクトリの `server.log`（URL は出さない）

**仕組み・設計判断**:
- 表示は `capture-pane -e -p` の読み取りだけ（1 秒ごとにポーリング。内容が同じなら `rev` 一致で本文を返さない）、入力は `load-buffer` + `paste-buffer -p`（+ Enter）と `send-keys` だけ。
  `swap-pane`・リサイズ・window 切り替えはしないので、Mac 側の画面（cockpit を含む）に影響しない
- 検出は sidebar と同じ方式（`claude agents --json` + ps の祖先 → pane、Codex は ps の引数、DONE は `/tmp/tmux-claude-agents-state`、
  名前は `/tmp/claude-title-<sid>.txt` → トランスクリプトの `ai-title` → セッション名）を **Python で再実装**している。
  `tmux-agent-sidebar` は起動中に書き換えると壊れるので、検出ロジックを共有するための変更はしなかった（検出の仕様を変えたら両方を直す）
- tmux の外で動いている Claude（別ターミナル・アプリ）は pane が無いので一覧に出ない
- 並び順は sidebar と同じ（リポジトリ → worktree → 元の window・pane 番号。cockpit に入っている Agent は元の番号）
- **ソフトキーボードで入力欄が隠れない**ようにしている: viewport の `interactive-widget=resizes-content`（Android の Chrome 108 以降は、既定だとキーボードが画面に重なるだけでページが縮まない）と、
  縮まない端末（iOS Safari 等）向けに `visualViewport` の高さを `--vvh` としてページ高さに反映（ピンチズーム中は反映しない）。実機のキーボードでの確認は人手（テストはメタ・CSS の存在だけ）
- 画面は pane の実際の幅で描かれる。**幅の広い pane はスマホでは読みにくい**ので、表示の「幅に合わせる」（内容の幅で文字サイズを決める。下限 7px）、
  A−/A＋、横スクロール、ピンチズームで調整する。履歴ボタンで過去 500 行も読める

**セキュリティ**（`ssh` と同じ重さの口なので、最小限を重ねている）:
- 待ち受けは **特定の LAN の IPv4 だけ**（RFC1918 / ループバック / リンクローカル / CGNAT）。`0.0.0.0`・公開 IP・ホスト名は起動時に拒否。接続元 IP も同じ範囲だけ許す
- トークン（URL の `#` 以降。サーバーには送られない）→ ログインで **HttpOnly / SameSite=Strict の Cookie**（トークンそのものは Cookie に入れない）。比較は timing-safe。
  **ログインは 30 日間有効で、サーバーを起動し直しても続く**（トークンは起動のたびに変わるが、ログイン済みの端末は再認証なし）。
  記録は `~/.cache/tmux-agent-web/sessions.json`（0600）に **Cookie の sha256 だけ**を残す（ファイルが漏れても Cookie としては使えない）。期限は延長しない（ログインから 30 日。`--session-days` で 1〜365）、最大 32 端末。
  **全端末のログアウトは `tmux-agent-web-toggle revoke`**（= `tmux-agent-web --revoke-sessions`。記録を消す。動いているサーバーも次のリクエストで気づく）。スマホの紛失・譲渡のときに使う
  （⚠️ 紛失したスマホは、取り消すまで最大 30 日 操作できる。画面のメニューの「ログアウト」はその端末だけ）
- **Host ヘッダーを許可名（待ち受け IP・localhost・`.local` 名・`--allow-host`）に限定**（DNS rebinding 対策）。POST は Origin 一致と `X-Requested-With` も必須
- ログイン失敗は IP ごとに 5 回で締め出し（指数的に延びる。最大 15 分）
- 操作できる pane は **検出済みの Agent だけ**（他の pane の番号は 404）。キーは許可リスト、本文は 8000 文字まで、リクエストは 64KB まで
- CSP（script は自分のファイルのみ）、`Cache-Control: no-store`、`Referrer-Policy: no-referrer`
- **HTTP と HTTPS の両方でつながる**（下の「HTTP と HTTPS の両方」）。**HTTP は平文**なので、信頼できる自宅の Wi-Fi でだけ使う。HTTPS は自己署名（警告を越えて使う）なので、暗号化はされるが、なりすましには弱い。URL（トークン）を他人に見せない・共有チャットに貼らない。
  `--dangerously-skip-permissions` で動く Agent があれば、トークンが漏れた時点で Mac のシェルを操作されるのと同じ
- ⚠️ 会社管理（Jamf）の Mac では、LAN に待ち受けるサーバー自体が社内ルールに触れないか確認する

**HTTP と HTTPS の両方**: 同じポート（既定 8765）で、`http://` でも `https://` でもつながる（接続の最初の 1 バイトで見分ける）。
- HTTPS の証明書は **自己署名**で、起動時に無ければ自動で作る（`~/.cache/tmux-agent-web/tls/`、鍵は 0600。`openssl` が要る。無ければ HTTP だけで起動する）。
  ブラウザには「安全ではない」と警告されるが、**「詳細設定 → 続行」で使える**。証明書は 10 年有効で、作り直さない（作り直すと、ブラウザの「続行」の記憶が無効になり、もう一度警告を越えることになる）
- **CA を作ってスマホに入れる方式は、やめた**（一度作ったが、スマホへのインストールが難しく、警告を越えれば足りたため）。警告を消したくなったら、その方式を作り直すことになる（コミット前に削除したので、履歴には残っていない。名前制限（Name Constraints）つきの CA を `openssl` で作り、`/ca.crt` で配る形だった）
- Cookie の `Secure` と Origin の検証は、**接続ごとの scheme**で判断する（https の接続には `Secure` を付け、`Origin` も `https://…` と一致したものだけ通す）。HTTP の接続は、これまでどおり
- HTTPS が要る理由: Android の Chrome が「アプリをインストール」で作るアプリ（WebAPK）は、**スコープを https に書き換える**。http のサイトでインストールすると、起動した URL がスコープの外になり、
  **Chrome のタブで開いてしまう**（実機の `chrome://webapks` で、`URI: http://…` に対して `Scope: https://…` だったことで判明）。**https の URL を開いてインストールすれば、独立したアプリとして起動する**（実機で確認済み）
- `w`（sidebar）で起動すると、**`.local` の URL（`<scheme>://<Mac の名前>.local:8765/#token=…`）がクリップボードに入る**。`.local` が引けない端末用の IP の URL は、端末に出る（状態ファイルの `ipUrl`）
- `--no-tls` で HTTP だけにする。HTTP のままだと、トークンと Cookie が LAN で平文になる（信頼できる自宅の Wi-Fi でだけ使う）

**テスト**: `cd tmux/tests && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v`（`test_agent_daily.py` は Daily ダッシュボード、`test_agent_cockpit_daily.py` は cockpit の `view` と slot。`test_agent_codex_usage.py` は Codex の使用量の取得。`test_agent_codex_threads.py` は Codex のスレッド（状態・名前・モデル）の取得。`test_agent_tasks.py` は Obsidian のタスクの一覧・完了。`test_agent_calendar.py` は Mac のカレンダーの取得・予定表。`test_agent_new.py` は `n` の新規 pane 作成（分割できない anchor）。sidebar のテストは `TMUX` を外さず、専用ソケットの別 tmux だけを見る。外すと sidebar が普段の tmux に問い合わせてしまう）（sidebar の USAGE 欄は `test_agent_sidebar_usage.py`。専用ソケットの別 tmux で本物の sidebar を描画して読む）（検出・セキュリティ・HTTP / HTTPS の結合・証明書・状態ファイル・入り切りスクリプト。`openssl` と `jq` が必要。結合テストは専用ソケット `tmux -S` の別 tmux サーバーだけを使い、普段の tmux には触れない。
入り切りスクリプトのテストは、`AGENT_WEB_CLIP_CMD`（コピー先のコマンド）を偽物にして、本物のクリップボードを書き換えない。`jq` が必要）、
`cd tmux/tests && node --test`（`assets/agent-web/ansi.js` の ANSI 変換）。
環境変数 `TMUX_AGENT_WEB_SOCKET`（tmux のソケットパス）はテスト用。

**新しい Agent の起動**（sidebar の `n` と同じ）: 画面のメニュー（☰）で、リポジトリの見出しの **「＋」**を押し、**Claude Code / Codex** を選ぶ。そのリポジトリのディレクトリで、新しい pane を作って起動する。
- 実体は `tmux-agent-new <kind> <anchor> <dir> --print`。**Mac 側のフォーカスは動かさない**（`--focus` / `--notify` は、Mac の画面を作った pane へ移すので使わない）。起動するコマンドは、sidebar と同じ tmux の option（`@agent_sidebar_claude_cmd` / `@agent_sidebar_codex_cmd`。
  たとえば `--dangerously-skip-permissions` を付けている場合は、スマホからの起動にも付く）
- **ディレクトリと置き場所は、クライアントからは受け取らない**（`POST /api/new` は `id`（検出済みの Agent）と `kind`（`claude` / `codex` の許可リスト）だけを読む）。ディレクトリはその Agent のリポジトリの本体、置き場所はそのリポジトリの先頭の Agent の window。
  閲覧のみのモードでは使えない（403）。失敗の理由は、画面のトーストに出る
- 作った pane が Agent として検出されるまで（Claude は数秒）、画面は 1 秒ごとに一覧を見て、検出されたらその Agent を自動で選ぶ（最長 60 秒）
- テストは、専用ソケットの別 tmux で、本物の `tmux-agent-new` まで通す（起動コマンドを `echo` に差し替えるので、本物の Claude / Codex は起動しない）

**ホーム画面のアイコン**: オレンジのゴースト（`tmux/assets/agent-web/icon.svg` が角丸版、`icon-maskable.svg` が全面塗り版。PNG は `rsvg-convert -w <幅> -h <幅> <svg> -o <png>` で作った
`icon-48/192/512.png`・`icon-maskable-512.png`・`apple-touch-icon.png`）。`manifest.webmanifest`（名前 `tmux agents`、ホーム画面の表示名 `Agents`、`standalone`、アイコン 192/512/maskable）と
`<link rel="icon" / "apple-touch-icon" / "manifest">` を配信する（秘密を含まないのでログイン不要）。表示名・色を変えるときは `manifest.webmanifest` と `index.html` の `apple-mobile-web-app-title` を直す。
`sw.js` は「アプリとして追加」の条件（fetch ハンドラ）を満たすためだけの Service Worker で、**何もキャッシュしない**（認証済みの内容を端末に残さない）。
- **Android の Chrome の「アプリをインストール」**: **https の URL を開いて**インストールする（上の「HTTP と HTTPS の両方」）。証明書の警告は「詳細設定 → 続行」で越える（CA の導入は不要。実機で確認済み）。
  http のままだと、アプリは作られても、タブで開いてしまう。「ホーム画面に追加」（ショートカット）だけだと、アイコンに **Chrome のバッジ**が付く（Android 8 以降が付ける印で、サイト側では消せない）
- 補足（http のまま使う場合のみ）: スマホの Chrome の `chrome://flags`（アドレスバーに手で入力。リンクのタップでは開けない）→ `insecure` → 「Insecure origins treated as secure」に
  `http://<Mac の名前>.local:8765`（末尾の `/` なし）を入れて Enabled → 再起動すると、http でも「アプリをインストール」が出る。ただし上のとおり、起動はタブになる
- ⚠️ 「アプリをインストール」が出ないときは、まず Mac のログ（`~/.cache/tmux-agent-web/server.log`）で、スマホが `manifest.webmanifest` を取得しているか見る。
  取得していなければ、CSP が `manifest-src` を止めている（以前はこれで失敗していた。`default-src 'none'` のままだと manifest も Service Worker も止まるので、CSP に明示している）
- iOS の Safari は、`apple-touch-icon` でホーム画面のアイコンが付く（バッジは付かない）。ホーム画面から開くアプリは Safari と Cookie が別なので、そこで一度ログインし直す

**既知の制限・今後**: Agent の居ない空きシェルの欄からの起動（sidebar の `n` の `--here`）・再起動（`R`）は未対応。pane 表示は端末のミラーなので、読みやすさは pane の幅に依存する
（改善案: トランスクリプトからチャット形式で表示、承認待ちの画面をボタン化）。

### Claude Code (claude/)
**settings.json**: MCP サーバーの事前承認とフック設定
- Serena（セマンティックコード操作）、JetBrains、Context7
- タスク完了/ユーザープロンプト時に terminal-notifier で通知
- カスタム statusLine で使用量とコンテキスト情報を表示

**commands/serena.md**: `/serena` コマンド
- 構造化問題解決用カスタムスラッシュコマンド
- モード: `-q`（クイック）、`-d`（詳細）、`-c`（コード重視）、`-s`（ステップバイステップ）
- 問題タイプ自動検出（デバッグ/設計/実装/レビュー）

**commands/wiki.md**: `/wiki` コマンド
- プロジェクト全体を解析し体系的なドキュメントを自動生成
- 出力先: `wiki/` ディレクトリ（00-目次.md から 11-まとめ.md まで）
- TodoWrite でタスク管理しながら段階的に生成
- `ドキュメント構成.md` でカスタマイズ可能

**hooks: Git add 安全性強化**
- `validate-bash.sh` で `git add -A`、`git add .`、`git add --all` を自動的にブロック
- PreToolUse フックで Claude Code が git add を実行する前に検証
- 機密ファイルの誤コミットを防止
- 補助ツール: `scripts/safe-git-add.sh` で手動実行時も同様の検証を提供

**hooks: default ブランチへの push を ask にする**
- `hooks/guard-default-branch-push.py`（PreToolUse）。`git push` は allow だが、push 先が default ブランチのときだけ確認を出す
- 権限ルールはコマンド文字列にしか当たらず、master 上の素の `git push` を区別できないため、フックで実際の push 先を判定する
- default ブランチは `origin/HEAD` から求める（未設定なら main / master）。現在のブランチ・upstream・refspec（`HEAD:master`、`:master`、`+x:master`）・`--all` / `--mirror` を見る。`cd x && git push` や `git -C x push` も追う
- 判定に失敗したときは何も出さず、通常の権限判定に任せる（force push などは settings.json の ask / deny が引き続き効く）
- テスト: `cd claude/hooks/tests && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v`

**OpenAI Codex CLI 統合**:
- `claude/commands/` は `~/.codex/prompts/` にもリンク
- Codex CLI では `/prompts:serena`、`/prompts:wiki` で実行
- コマンドファイルは両方の AI CLI で共有可能

**skills/my-review-pr/**: PR レビュー自動対応スキル
- ユーザーが「レビューコメントに対応」と依頼すると自動起動
- 完全自動化ワークフロー:
  1. 直前 push 以降のコメントを取得
  2. Claude が修正案を生成（一括承認）
  3. 修正を適用 + commit & push
  4. 返信文を生成（一括承認）
  5. GitHub に一括投稿
  6. (オプション) AI レビュー待機（10 分）→ 新しいコメント検出で再実行
- `auto_reply_pr_comments.sh`: メインスクリプト（JSON 形式でコメント取得）
- `post_pr_reply.sh`: 返信投稿ヘルパー（REST/GraphQL API）
- `wait_and_recheck_pr_comments.sh`: AI レビュー待機スクリプト（30 秒 × 20 回チェック）
- AI 署名を自動追加（透明性確保）

**skills/my-start-worktree/**: worktree 作業開始スキル
- `/my-start-worktree <作業内容>` で、作業内容からブランチ名を決めて worktree を作成
- `bin/create-worktree` で作成 → `EnterWorktree(path)` でセッション移動 → プランモード開始

**skills/my-cleanup-worktrees/**: merge 済み worktree 削除スキル
- 「merge 済みの worktree を消して」で、merge 済みの worktree を検知 → 一覧提示 → 一括承認 → worktree とブランチを削除
- 判定は worktree の HEAD SHA で行い、命名規則に依存しない（`gh api commits/<sha>/pulls` で merged かつ `head.sha` 一致。`gh` が使えなければ merge commit の第 2 親で判定）
- 未コミット変更があってもスキップしない。tracked の変更は削除前に `.claude/tmp/worktree-patches/` へ patch を退避
- `bin/scan-worktrees`（検知、削除なし）/ `bin/remove-worktree`（1 件削除）

**scripts/**: 各種スクリプト
- `statusline.sh`: カスタムステータスライン（会話タイトル、モデル + effort、コンテキスト使用量、プロンプトキャッシュ状態と cold 時の再キャッシュ量、推定コスト、支出上限、PR とレビュー状態、処理時間、バージョン、レートリミット警告を表示）
- `fetch-usage-credits.sh`: usage credits（`/usage` の `$28.49 / $1,300.00`）を取得して `/tmp/claude-credits.json` へ書く。`statusline.sh` が TTL（既定 300 秒）切れのときだけ裏で起動する（StatusLine には表示しない。アカウント単位の値なので、5h / 1w と同じく tmux sidebar の USAGE 欄に `💳 $29.84 / $1,300   2%` と出す。「Agent Sidebar」参照）
  - 取得は `claude -p --input-format stream-json --output-format stream-json --verbose` の標準入力へ `get_usage` の control_request を 1 つ送る（Claude Code 自身のログインを使うのでトークンは扱わない。応答の `total_api_duration_ms` が 0 で、モデルは呼ばれない。実機で約 1.3 秒）
  - ⚠️ **非公式**: Agent SDK の `usage_EXPERIMENTAL_MAY_CHANGE_DO_NOT_RELY_ON_THIS_API_YET` と同じ経路で、公式に「変更されうる」実験的 API。応答の形が変わったら取得失敗として扱い、表示しない
  - 金額は `spend.used.amount_minor` を `exponent` で通貨単位に直す（無ければ `extra_usage.used_credits` を `decimal_places` で）。`2842` は `$28.42`。上限なしなら支出だけ表示する
  - 取得に失敗しても前回の値と `fetched_at` を消さない（0 円と取り違えない）。15 分以上古い値には `(N分前)` を添える。失敗後も TTL の間は再試行しない（`.attempt`）。重複取得は `.lock`（ディレクトリ）で防ぐ
  - 使用率の警告色は gateway の支出上限と同じ閾値（`SPEND_WARN_PCT` / `SPEND_ALERT_PCT`）。Team / Enterprise の席の allowance 内の利用はドル建てでは出ない（超えた分だけが credits）
  - 環境変数: `CLAUDE_CREDITS_CACHE` / `CLAUDE_CREDITS_CLAUDE_BIN` / `CLAUDE_CREDITS_TTL` / `CLAUDE_CREDITS_FETCH_CMD`（statusline 側の起動コマンド）
  - テスト（偽の claude を使うので実際の API は呼ばない）: `cd claude/scripts/tests && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v`
- `extract-title.sh`: 会話タイトル抽出（ルールベース）。トランスクリプトから最初のユーザーメッセージを抽出して 30 文字のタイトルを生成。キャッシュ機構付き
- `generate-title.sh`: 会話タイトル生成（AI 生成）。codex CLI で会話全体を要約してタイトルを作成。失敗時は extract-title.sh にフォールバック
- `translate-title.sh`: プラン承認で付く英語のハイフンつなぎのセッション名（例: `eve-account-takeover-redesign`）を codex で日本語に訳す（statusline から呼ぶ）
- `debug-statusline-input.sh`: statusLine 入力データのデバッグ用
- `fetch_pr_comments.sh`: PR コメント取得（表示専用）
- `auto_reply_pr_comments.sh`: PR コメント自動対応（修正 + 返信）
- `post_pr_reply.sh`: PR コメント返信投稿
- `wait_and_recheck_pr_comments.sh`: AI レビュー待機＆再チェック

**会話タイトル機能について**:
- **statusLine での表示**: 1 行表示の先頭に会話タイトルを表示。例: `📝 statusLine見直し | 🤖 Opus 5.5 xhigh | 💬 ... | 🧊 ~14:38 | ...`
- **タイトルの取得元**: Claude Code が渡す `session_name`（`/rename` の名前か AI 生成タイトル）を優先し、キャッシュファイルにも書き出す。`session_name` が無い間のみ `generate-title.sh` で生成
- **プラン承認後の英語名の翻訳**: Claude Code はプランを承認するとタイトルを `eve-account-takeover-redesign` のような英語のハイフンつなぎに付け替える（言語や形式を変える設定は無い）。
  `session_name` が `^[a-z0-9]+(-[a-z0-9]+)+$` に合うときだけ `translate-title.sh` が日本語にする
  - 訳が無い間はハイフンを空白にした名前を出し、バックグラウンドで codex に訳させる（約 10〜20 秒）。訳が出来たらキャッシュファイルを書き直すので、sidebar・通知にもそのまま反映される
  - 名前だけだと意味を取り違える（"takeover" が「乗っ取り」になる等）ため、トランスクリプトの最後の `ExitPlanMode` のプラン本文（先頭 800 文字）を参考に渡す
  - 訳は `/tmp/claude-title-ja-cache.txt`（`英語名|訳`）に保存し、同じ名前は訳し直さない。誤訳を直すときはこのファイルの該当行を消す
  - statusline が動いていないセッションの sidebar（トランスクリプトの `ai-title` を使う）は英語のまま
- **通知での表示**: タスク完了時の通知タイトルに AI 生成タイトルを含める。例: `✅ Claude Code [dotfiles] - statusLine実装調査`
- **キャッシュ**: `/tmp/claude-title-<session_id>.txt` にキャッシュされ、同じセッション内での重複生成を回避
- **環境変数**:
  - `CLAUDE_DISABLE_AI_TITLE=1`: AI 生成をスキップしてルールベース抽出のみを使用
  - `CLAUDE_TITLE_MAX_LENGTH=30`: タイトルの最大文字数（デフォルト: 30）
- **トラブルシューティング**: キャッシュをクリアする場合は `rm /tmp/claude-title-*.txt`

### Zsh (.zshrc)
- 100 万行の履歴管理
- FZF 統合（`Ctrl-R` で履歴検索）、zoxide（`cd` で `z` を試し、失敗したら組み込み `cd`）
- Homebrew 版 git を優先する PATH（`/opt/homebrew/opt/git/bin` だけ。`brew shellenv` で `/opt/homebrew/bin` 全体を前に出すと `openssl` なども入れ替わり、`tmux-agent-web` の証明書生成に影響しうるため）
- エイリアス: `l`, `ll`, `cfp`

**`~/.zshrc` はリンクにしない（`~/dotfiles/.zshrc` を `source` する実ファイル）**:
- 置き場所の分け方: **共通の設定は `~/dotfiles/.zshrc`**（git 管理）、**この Mac 固有のものは `~/.zshrc`**（git 管理外）
- `~/.zshrc` 側に置くもの: 認証トークン（社内モデルの `szp-on` / `szp-off`）、この Mac 固定のパス（`MIMI_NOTION_ROOT`、`Downloads/google-cloud-sdk 2`）、インストーラが追記するブロック（gcloud・Unity CLI・`dotnetup: begin/end`）
- 理由: gcloud や dotnetup のインストーラは `~/.zshrc` へ直接追記する。リンクにすると、その追記とトークンがそのままリポジトリの差分になる。**トークンは dotfiles に入れない**（`~/.zshrc` に平文で書かれていた。コミットされる前に分けたので、git の履歴には入っていない）
- `~/.zshrc` が実ファイルになるので、**`~/.zshrc` を直接編集してよいが、共通にしたい設定は `~/dotfiles/.zshrc` へ書く**（`~/.zshrc` だけに書くと別の Mac に届かない）
- 旧方式（`~/.zshrc` がリンク）からの移行は、初期セットアップの手順のとおり（リンクを外し、`source` の 1 行を足す）。固有の設定は `~/.zshrc` へ手で移す
- `.tmux.conf` の `source ~/.zshrc` は、この構成でも `~/dotfiles/.zshrc` まで読み込まれる

### Lazygit (lazygit/config.yml)
- オレンジ系カラースキーム
- カスタムコマンド定義
- Worktrees パネルで `n` → `bin/create-worktree` で worktree 作成

### bin/create-worktree
- `create-worktree <branch>` で `../<repo>_worktree_<branch>` に worktree を作成し、未コミット・gitignore 対象のファイルをコピー
- stdout は作成したパスのみ（lazygit と my-start-worktree スキルで共用）

### Ghostty (ghostty/config)
- Dracula テーマ + 透過背景（opacity 0.70）
- フォント: HackGen Console NF（太字化有効）
  - 全角が半角の正確に 2 倍幅で tmux の罫線がズレない
  - `font-codepoint-map` で英数のみ JetBrains Mono に差し替え
  - 同じく `⬤`（U+2B24）のみ STIX Two Math に差し替え
    （tmux のセッション状態表示用。詳細は Tmux の項を参照）
- **Shift+Enter で改行入力**（Claude Code 対応）
- 起動時に tmux の `default` セッションを自動再開（存在しなければ新規作成）
- 全画面モード（非ネイティブ、透過メニューバー）
- カスタムアイコン（オレンジゴースト）

## 注意事項

⚠️ **Tmux プラグイン**: TPM 自動初期化は無効化済み。手動クローンが必要
⚠️ **macOS 専用**: クリップボード統合、terminal-notifier など macOS 固有機能を使用
⚠️ **Claude Code フック**: `/opt/homebrew/bin/terminal-notifier` のインストールが前提
⚠️ **透明化**: vim と tmux で背景透明化を設定（ターミナルテーマと統合）

## ファイル構造
```
.
├── .vimrc                 # Vim 設定（カスタム desert テーマ）
├── .tmux.conf             # Tmux 設定（プレフィックス Ctrl-t）
├── .zshrc                 # Zsh 共通設定（~/.zshrc から source。リンクにしない。固有設定は ~/.zshrc 側）
├── claude/                # Claude Code 設定ディレクトリ
│   ├── CLAUDE.md          # グローバル指示書（~/.claude/ へリンク）
│   ├── settings.json      # 権限設定・フック
│   ├── commands/          # カスタムコマンド
│   │   ├── serena.md      # /serena（構造化問題解決）
│   │   └── wiki.md        # /wiki（ドキュメント自動生成）
│   ├── scripts/           # 通知フックスクリプト
│   ├── agents/            # カスタムエージェント
│   └── skills/            # カスタムスキル
│       ├── my-review-pr/     # PR レビュー自動対応スキル
│       ├── my-sequential-thinking/  # 段階的思考スキル
│       └── ...            # その他スキル
├── tmux/scripts/          # Tmux ステータスバー用スクリプト
│   ├── tmux-claude-agents-status  # sidebar の DONE 判定用の状態ファイルを更新（--state-only、表示なし）
│   ├── tmux-claude-agents-jump    # C-t a のポップアップ一覧（選択したペインへジャンプ）
│   ├── tmux-agent-sidebar         # window 左端に置く Agent 一覧 pane の本体
│   ├── tmux-agent-sidebar-open    # sidebar を window 左端に追加（二重起動防止）
│   ├── tmux-agent-sidebar-preview # sidebar の p で開くポップアップ（pane のライブプレビュー）
│   ├── tmux-agent-cockpit         # Agent cockpit の制御（open / show / restore / close / heal）
│   ├── tmux-agent-cockpit-slot    # cockpit の右の枠に常駐する交換用 pane
│   ├── tmux-agent-restart         # sidebar の R で呼ばれる Claude Code の再起動（終了 → --resume で入り直す）。--fork は f の複製（止めない）
│   ├── tmux-agent-new             # sidebar の n で呼ばれる、リポジトリでの新規 pane + Claude / Codex の新規起動
│   ├── tmux-agent-daily           # 前回の Daily Note 更新以降の Claude / Codex の作業を一覧（--markdown でノートに貼る形）。--timeline は、今日のセッションの活動の時間帯（予定表の「作業」の列）
│   ├── tmux-agent-calendar        # Mac のカレンダー（icalBuddy）の予定を取得して /tmp/tmux-agent-sidebar-calendar.txt へ。sidebar の「次の予定」カードと、cockpit の予定表（--agenda）
│   ├── tmux-agent-tasks           # sidebar の t で開く、Obsidian のタスク（12-task/12-01-tasks）の一覧・完了（done: true。CI が毎日削除）
│   ├── tmux-agent-codex-usage     # Codex の今月の使用量（クレジット）を取得して /tmp/codex-usage.json へ。sidebar の USAGE 欄が読む
│   ├── tmux-agent-codex-threads   # Codex の常駐デーモンから、起動中のスレッドの状態・名前・モデルを取得して /tmp/tmux-agent-sidebar-codex.txt へ。sidebar の Codex カードが読む
│   ├── tmux-agent-web             # スマホのブラウザから Agent を確認・操作する Web サーバー（Python。画面は tmux/assets/agent-web/）
│   ├── tmux-agent-web-toggle      # sidebar の w / W / H から呼ばれる、tmux-agent-web のモード（auto / on / off）・入り切り・URL コピー・自宅の登録
│   ├── tmux-window-reorder        # C-t S の window 並び替えポップアップ
│   ├── tmux-rate-limits   # レートリミット使用率表示（現在はステータスバーから外し、sidebar の USAGE 欄が代替）
│   └── ...                # その他スクリプト
├── lazygit/config.yml     # Lazygit 設定
├── ghostty/config         # Ghostty 設定（Shift+Enter 対応）
├── CLAUDE.md              # このファイル（プロジェクト固有指示）
└── README.md              # セットアップ手順
```

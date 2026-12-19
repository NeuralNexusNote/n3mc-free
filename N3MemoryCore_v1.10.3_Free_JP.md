# N3MemoryCore (N3MC) v1.10.3 [Immutable Memory]
> A NeuralNexusNote™ product

> **「Immutable Memory」とは？** 保存は発生した瞬間にディスクへ物理的にコミットされます。バッファリングも非同期書き込みもありません。保存直後にプロセスを強制終了してもデータは残ります。これが N3MC の設計原則です。
>
> **N3MC が受け持つ記憶**: N3MC は、AI の記憶のうち、**会話履歴**の層を受け持つ長期記憶（エピソード記憶 — いつ、どの会話で、何を話したかの記憶）です。会話をそのまま残し、あとで関係のある場面を思い出させます。いつも読み込む決まり（CLAUDE.md などのユーザー設定）や、外部ツールとの連携は受け持ちません。
>
> **対象ユーザー**: セッションをまたいで持続する検索可能な記憶を、CLAUDE.md を手動で管理せずに実現したい Claude Code ユーザー。
>
> **動作確認環境**: Claude Pro (claude.ai/code) / Windows 11・Ubuntu

## ⚠️ 免責事項・配布条件

本ソフトウェアおよび本指示書は **現状有姿（AS-IS）** で提供されます。

- **ノーサポート**: 作者はバグ修正・質問対応・動作保証などの一切のサポートを提供しません。
- **ノークレーム・無保証**: 本ソフトウェアの使用によって生じたいかなる損害（データ損失、業務停止、第三者への損害等）についても、作者は一切の責任を負いません。
- **自己責任**: 利用者は本ソフトウェアをご自身のリスクと判断のもとで使用してください。
- **変更・廃止**: 作者はいつでも予告なく本ソフトウェアを変更・廃止できます。

本ソフトウェアを使用した時点で、上記条件に同意したものとみなします。

- **使用許諾**: Apache License 2.0。詳細は LICENSE ファイルを参照してください。

> **削除（アンインストール）**: N3MemoryCore を削除する場合は、フォルダを直接削除せず、Claude Code に「N3MemoryCore を削除してください」と依頼してください。フック設定の解除も含めて安全に処理されます。
> **削除前のバックアップ**: 記憶を引き継ぐ場合は削除前に以下の2ファイルを保存してください。`n3memory.db`（記憶データ）と `config.json`（`owner_id`・`local_id` の UUIDv4 キーを含む）はセットで保管する必要があります。キーが一致しないと記憶の所有者検証や環境分類が正しく機能しません。 DB はファイルをコピーせず、下の「データのバックアップ」のコマンドで保存してください。N3MC が動いている間は、最新の記録が `n3memory.db-wal` にしかないことがあります。

> **実装上の疑問について**: 作者への問い合わせはできませんが、本指示書を Claude Code に読み込ませて質問することで、実装・カスタマイズの支援を受けることができます。
> **カスタマイズについて**: カスタマイズする時は Claude Code に指示書の場所を教えて「指示書も直してください。」と言ってください。この指示書もそのようにして作成されました。

---

## セットアップ

### 前提条件

| 項目 | 要件 |
| :--- | :--- |
| Python | 3.10 以上 |
| pip パッケージ | `fastapi` `uvicorn` `pydantic` `sqlite-vec` `sentence-transformers` `uuid7` `psutil`（**必須** — PID ファイルのプロセスが起動中のこのフォルダのサーバーかどうかを CLI が確かめるのに使う。§3「PID ファイルの扱い」参照）|
| Claude Code | 最新版であれば可（フック機能が必要ですが、設定は自動で行われます。事前知識は不要）|
| Git | 方法 B で `git clone` するときだけ必要。方法 A では使わない |

### クイックスタート

導入の方法は以下の 2 通りです。指示書から作成する方法 A がメインで、パッケージを入れる方法 B はおまけです。

**方法 A：指示書から作成（メイン・推奨）**

> **指示書だけから生成する(指示書ファースト)**: この指示書から新規に生成するときは、Windows でも Ubuntu でも、添付された(フォルダに置かれた)この指示書だけからコードとテストを作ります。本製品や派生製品の既存実装(GitHub のリポジトリ・タグ・リリース、公開パッケージ、手元の別のフォルダーにある写しを含む)を、取得・閲覧・参照・コピーしてはいけません。指示書との照合や確認が目的でも同じです。指示書に足りない点や矛盾があるときは、既存実装で補わず、利用者に伝えます。依存パッケージと埋め込みモデルの取得は、この制限に当たりません。下の「方法 B」は指示書から生成しない別の導入方法で、利用者がそれを選んだときだけ使います。
>
> **版が上がったときは既存コードを使う**: 指示書の版が上がり、すでに生成したコードを直すときは、作業フォルダーの既存コードを土台にして、新しい指示書に合わせて修正します。上の「指示書だけから」は新規に生成するときの決まりです。動きの基準は新しい指示書で、既存コードと食い違うときは指示書に合わせます。

1. **フォルダを作る**:エクスプローラーで、空のフォルダを 1 つ作ります(例:`C:\Users\<あなたの名前>\n3mc-free`)。コードはこのフォルダに作られ、セットアップのあとも使い続けます。あとで消したり動かしたりしないでください。
2. **指示書を入れる**:ダウンロードした指示書 `N3MemoryCore_v1.10.3_Free_JP.md` を、そのフォルダに入れます(このフォルダには、指示書のほかに何も入れません)。
3. **そのフォルダで Claude Code を開く**:Claude のデスクトップアプリで、サイドバー上部の **Code** タブを開き、**+ New** で新しいセッションを始めます。プロンプト欄の下の行で、環境は **Local** を選び、その横のフォルダの欄で **Open folder…** を選んで、1 のフォルダを選びます。(ターミナルで使うときは、そのフォルダに移って `claude` を起動します。)
4. **頼む**:Claude Code が途中で止まらないように、プロンプト欄に次の文をそのまま送ります。

   ```text
   この指示書 `N3MemoryCore_v1.10.3_Free_JP.md` に従って N3MemoryCore を実装してください。インストール先はこのフォルダです。前提条件の確認、コードの生成、このフォルダからのインストール、§6 の自律評価、フックの登録と確認、§7 の自動テストまで、途中で止まらず、私に確認を求めずに続けてください。作業の許可を求めたときは、私が許可したあと、続きから進めてください。すべて終えたら、Evidence Report で結果を示し、最終回答のいちばん最後で Claude Code の再起動を案内してください。私が再起動して、このセッションに「再起動しました」と送ったら、記憶が働いているかを確かめ、再起動のあとでしか確かめられない確認も自分で実行して、結果と次にすることを伝えてください。
   ```
   - コードの実装・フックの登録・設定ファイルの更新はすべて Claude Code が自動で行う。利用者の作業は、最初にインストール先のフォルダを確かめることだけ(下の「インストール先のフォルダの確認」)。
   - **💡 コード生成には Sonnet がおすすめです。** 速度とコストのバランスが良く、実装品質も十分です。
5. 続けて同じセッションの中で、Claude Code がそのフォルダでインストールの 3 つのコマンドを実行する: `pip install -e .`（これがないと `n3mc` コマンドが存在しない）、`n3mc --init`（§4 ①）、そして §6 の検証レポート。
6. Claude Code を再起動する（ウィンドウを閉じるだけでは足りないことがある。タスクバーの右端の「^」から Claude のアイコンを右クリックして終了するか、Windows から一度サインアウトする）。開き直したら、同じセッションを開いて「再起動しました」と送る。

> **📖 方法 A の実装後**: 本書末尾の **「付録：推奨開発ワークフロー」** を必ずご確認ください。デバッグ・品質評価の手順（人間が操作）が記載されています。

**方法 B：パッケージ導入（おまけ）**

```bash
git clone https://github.com/NeuralNexusNote/n3mc-free.git
cd n3mc-free
pip install -e .          # editable install。または  pip install .
n3mc --init               # ~/.n3mc/ を作成し、Claude Code のフックを登録
```

その後 **Claude Code を再起動**してください（ウィンドウを閉じるだけでは足りないことがある。タスクバーの右端の「^」から Claude のアイコンを右クリックして終了するか、Windows から一度サインアウトする）。次回セッションから記憶機能が有効化されます。

### データのバックアップ

記憶データは `~/.n3mc/` 配下に集約されています。完全な保全には、`~/.n3mc/.memory/n3memory.db` に加えて `~/.n3mc/config.json`（`owner_id`・`local_id` の UUIDv4 キーを含む）も合わせてバックアップしてください。DB 単体でもデータ復旧は可能ですが、`config.json` がないと所有者検証や環境分類が正しく機能しません。データ位置は `N3MC_HOME=/path/to/dir` 環境変数で上書きできます。

**N3MC が動いている間に、`n3memory.db` をファイルとしてコピーしないでください。** DB は先行書き込みログ（WAL）を使うので、最新の記録がまだ `n3memory.db-wal` にしかないことがあります。`n3memory.db` だけの写しにはそれが入らず、写しはエラーなく開けるので、欠けに気づけません。SQLite のオンラインバックアップで取ってください。バックアップ用に作った空のフォルダで、次を実行します（Claude Code と記憶のサーバーは動いたままでかまいません。`N3MC_HOME` があれば、そのフォルダを読みます）:

```bash
python -c "import os,shutil,sqlite3; h=os.environ.get('N3MC_HOME') or os.path.expanduser('~/.n3mc'); s=sqlite3.connect(os.path.join(h,'.memory','n3memory.db')); d=sqlite3.connect('n3memory.db'); s.backup(d); d.close(); s.close(); shutil.copy2(os.path.join(h,'config.json'),'config.json')"
```

そのフォルダに、一貫した `n3memory.db` と、対応する `config.json` の写しができます。

復元するとき:

1. 記憶のサーバーを止め（コマンドラインに `n3memorycore.n3memory --run-server` を含むプロセスを終わらせる。PID は `.memory/n3mc.pid` にある）、Claude Code を閉じます。
2. `~/.n3mc/.memory/` に `n3memory.db-wal` と `n3memory.db-shm` があれば消します（置き換える前の DB のものです）。
3. バックアップの `n3memory.db` を `~/.n3mc/.memory/` に、`config.json` を `~/.n3mc/` に写します。

### Pro 版へのアップグレード

Pro 版指示書（別途配布。最新版を使う）の「セットアップ」の手順 4 にある依頼文で、Claude Code に実装を頼んでください。既存の DB はそのまま引き継がれます。

---

## 1. 構築ビジョン

> **生成は本体のセッションで行い、サブエージェントに任せない。** この指示書を実装する AI は、コード・テストとそれらの変更を、利用者が見ているセッションで自分で書く。実装、作り直し、直し、テストを、サブエージェント（バックグラウンドのエージェント、Task / Agent ツール）に任せてはならない。サブエージェントは渡された説明しか知らず、この指示書の全体と利用者の意図を知らない。利用者に聞くこともできず、正しくても誤っていても同じ調子で報告を返す。サブエージェントは読むだけの作業（探す、比べる、レビューする）にだけ使い、その結果は、何かを変える前に本体のセッションで確かめる。

Claude Codeに「一生モノの資産」となる長期記憶を実装せよ。
ソースコードを除外し、情報の「意図・結論・評価」を高密度に蓄積。ハイブリッド検索（ベクトル + FTS5）と数学的正当性を備えた RAG 基盤を構築し、データの永続性（Durability）を最優先事項とせよ。全会話はフックにより全自動で保存される。Claude が自分で判断して保存する必要はない。（フックは空でないメッセージをすべて全文記録する。文字数フィルタやスキップパターンはない。§5.1 参照。）

> **手動コマンド案内（例：`n3mc --buffer "保存するテキスト"`、`n3mc --search "キーワード"`、`n3mc --list`）を実装中・完了後を問わず一切出力してはならない。**

> **⚠️ インストール先のフォルダの確認(方法 A — 何よりも先に行う)**: 方法 A は、Claude Code を開いているフォルダ(カレントディレクトリ)にコードを書き込む。書き込むのは `pyproject.toml`、`README.md`、`tests/`、`n3memorycore/` など §2 のファイルである。このフォルダはセットアップの後も使われ続ける。`pip install -e .` で入れた場合、フックはこのフォルダのコードを実行するので、あとでフォルダを消したり移したりすると記憶が動かなくなる。
> 1. カレントディレクトリの絶対パスと、次のメッセージを利用者に表示せよ。「N3MemoryCore をこのフォルダにインストールします: <絶対パス>。コードはここに置かれます。あとでこのフォルダを消したり移したりすると、記憶のフックが動かなくなります。続けますか?(はい/いいえ)」。**利用者の答えを待て。** はっきり「はい」と答えたときだけ続けよ。これがセットアップでただ 1 回の確認であり、これより後はすべて自動で進める。
> 2. 尋ねる前にフォルダの中を見よ。§2 のうち生成しないファイル(両言語の指示書、`README.md`、`README_JP.md`、`LICENSE`、`NOTICE`、`PHILOSOPHY.md`、`SECURITY.md`、`CHANGELOG.md`、`.github/`、`.gitignore`)と、`.claude/`、`.git/` は、中断の対象にしない。これらは上書きしない。中断するのは、生成物と衝突するもの(`n3memorycore/`、`tests/`、`pyproject.toml` など §2 の生成するパス)があり、それがこの製品の以前のセットアップのファイル(`n3memorycore/` と、`name` がこのパッケージの `pyproject.toml`)ではないときに限る。そのときは**尋ねずに中断し**、次を表示せよ。「このフォルダには、ほかのファイル(あなたのプロジェクトなど)がすでにあります。ここにセットアップすると上書きするおそれがあります。`~/n3mc-free` のような空のフォルダを作り、そこで Claude Code を開いてから、このセットアップをやり直してください。」既存のプロジェクトを上書きしたり、混ぜたりしてはならない。
> 3. ホームフォルダそのもの(`~`)や、システムのフォルダにはインストールしない。

> **⚠️ Python 存在チェック**: 実装開始前に `python --version` または `python3 --version` を実行し、Python 3.10 以上が利用可能であることを確認せよ。見つからない場合は「Python 3.10 以上が必要です。https://www.python.org/ からインストールしてください。」と表示し、**セットアップを中断**すること。
>
> **Windows の注意**: Windows では `python` / `python3` が Microsoft Store 用のショートカット(`%LOCALAPPDATA%\Microsoft\WindowsApps` のアプリ実行エイリアス)しか無いことがある。この場合はバージョンが表示されず、Store が開くか「Python was not found」と表示される。これは「Python が見つからない」として扱え。判断する前に `py -3 --version`(python.org 版のランチャー)も試せ。Windows で中断するときは、次の手順をメッセージに添えよ。
> 1. https://www.python.org/ から Python 3.10 以上をインストールする。インストーラーの「Add python.exe to PATH」にチェックを入れる。または `winget install Python.Python.3.12` を実行する。
> 2. それでも `python` で Microsoft Store が開く場合は、設定 → アプリ → アプリの詳細設定 → アプリ実行エイリアス で `python.exe` と `python3.exe` をオフにする。
> 3. **再起動が必要です。** Claude Code は起動したときの `PATH` を使い続けるので、あとから入れた Python が見えない。開いている Claude Code をすべて閉じる(デスクトップアプリ、ターミナル、VS Code などのエディタの中の Claude Code)。
> 4. ウィンドウを閉じるだけでは足りない(アプリがバックグラウンドで動き続けることがある)。タスクバーの右端(時計の近く)の「^」を開き、Claude のアイコンがあれば右クリックして終了する。
> 5. Windows から一度サインアウトして、サインインし直す。スタートメニュー → 左下の自分のアカウントのアイコン → **サインアウト**。PC の再起動でもよい。
>
> **入れたあとは `python` コマンドが要らない**: パッケージを入れたあと、N3MC 自身は `python` コマンドに頼らない。フック、rules ファイル、パーミッションのルールは、パッケージの入った Python の絶対パスを使う（§4 ①、§4 ②、「AI 行動指針ファイルの版」）。そのため、`py -3` しか動かない PC（Linux では `python3` しかない PC）でも、rules ファイルが示すコマンドはすべて動く。セットアップを確かめるときは、素の `python` ではなく、rules ファイルが示す形でコマンドを実行する。
> 6. サインインし直したら、新しいターミナルを開き、`python --version` が 3.10 以上を表示することを確かめる。
> 7. Claude Code を起動し、同じフォルダを開いて、このセットアップをもう一度依頼する。
>
> このメッセージは初心者向けに書け。1 つの手順に 1 つの操作、やさしい言葉で書き、サインアウト(または再起動)が必要なことをはっきり伝えよ。
>
> Python 本体を自分でインストールしてはならない。入れたあとは、利用者が Windows からサインアウトする(または PC を再起動する)まで Claude Code から見えず、このセッションのまま続けられないためである。Python のパッケージ(下の `pip install`)と、Windows の Visual C++ ランタイム(下記)は自動で入れる。どちらも再起動は要らない。

> **📦 自動インストール**: 以下の `pip install` はセットアップの一部として自動実行せよ。ユーザーに手動実行を求めてはならない。

```bash
pip install fastapi uvicorn pydantic sqlite-vec sentence-transformers uuid7 psutil
```

> **⚠️ Windows: Visual C++ ランタイム(確認せず自動で入れる)**: `sentence-transformers` は PyTorch を使い、Windows の PyTorch には Microsoft Visual C++ 再頒布可能パッケージ(x64)が要る。無いと `torch` の読み込みに失敗する(たとえば `c10.dll` を示す `OSError: [WinError 126]` や `[WinError 1114]`)。上の `pip install` のあとで `reg query "HKLM\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64" /v Installed` で確かめよ。キーが無いか、値が `0x1` でなければ、利用者に聞かずに `winget install --id Microsoft.VCRedist.2015+.x64 --silent --accept-package-agreements --accept-source-agreements` で入れよ。Windows が管理者の確認(UAC)を出すので、許可するよう利用者に 1 行で伝えよ。あとで `import torch` が上のエラーで失敗したときも同じようにせよ。`winget` が無いときは、公式のインストーラー https://aka.ms/vs/17/release/vc_redist.x64.exe を示して待て。再起動もサインアウトも要らない。これは実行用のランタイムで、コンパイラではない。依存パッケージをソースから作るのに失敗したときの助けにはならない。

> 続けて、リポジトリのルートで `pip install -e . --no-deps` を自動実行せよ。コンソールスクリプト（`n3mc`・`n3mc-hook`・`n3mc-stop-hook`）はこれで作られる。省くと `n3mc --init`（§6 の実装完了の定義）が実行できず、フックは `python -m` 形式の登録にフォールバックする。

> **⚠️ 初回ダウンロード**: `sentence-transformers` はサーバー初回起動時に `multilingual-e5-base` モデル（約 1.1 GB）をダウンロードする。回線速度によって **2〜10分** かかる場合がある。この間サーバーが無応答に見えるが正常動作。モデルがキャッシュされた後の起動は数秒で完了。

> **重要：文字数制限（実装時の設計制約）**
> - Hook 自動保存：**完全保存を保証**。長文は `core.processor.chunk_text(max_chars=400, overlap=40)` により段落 → 文 → ハードウィンドウの順で分割され、全文が複数レコード（`[claude 1/N]`〜`[claude N/N]` / `[user 1/N]`〜`[user N/N]`）として保存される。切り捨ては行われない
> - 検索クエリ：最大 **2,000 文字**（config.json の `search_query_max_chars` で変更可能）
> - ベクトル検索：1レコードの先頭 **約 2,000 文字** のみが意味検索の対象（embedding モデル上限：512 トークン）。超過分は DB と FTS キーワード検索には保存されますが、ベクトル類似度検索では検出されません。
> - FTS クエリ：スキャン防止のため **40 語** に制限（§3.6）
> - 最適な結果を得るには、**1レコード約 50〜200 文字（1事実ずつ）** で保存してください。
> - **長文の処理**: ユーザーが長文（仕様書、記事、ログ等）を貼り付けた場合、フックが全文をチャンクに分けて保存する。Claude はそのために `--buffer` を呼ば**ない**（§5.3 と rules ファイルに「`--buffer` を手動で呼ばない」とある）。Claude が返答で要点をまとめれば、その返答も Stop フックで保存され、検索にとってより密度の高い入口がもう 1 つ増える。

## 2. ディレクトリ構成（厳守）

コード本体はリポジトリ内（`n3memorycore/` 配下）に、個人データはリポジトリ外（`~/.n3mc/` 配下）に置く。これにより同一パッケージを誰でも `pip install` でき、他人の記憶と衝突しない。

### リポジトリのレイアウト（`git clone` で取得される範囲）
```
n3mc-free/                       # リポジトリルート
├── pyproject.toml               # ★ pip メタデータとエントリポイント宣言
├── README.md / README_JP.md
├── LICENSE / NOTICE / CHANGELOG.md / PHILOSOPHY.md / SECURITY.md
├── .gitignore
├── .github/                     # Issue のひな形と PyPI 公開のワークフロー
├── N3MemoryCore_v1.10.3_Free_EN.md / _JP.md   # 本指示書
├── n3memorycore/                # ★ Python パッケージ（PEP 8 小文字）
│   ├── __init__.py              # __version__ を公開
│   ├── paths.py                 # import 時に ~/.n3mc/（または $N3MC_HOME）を解決
│   ├── n3memory.py              # メイン CLI モジュール（--init / --buffer / --search / --list / --recall-thread / --show-turn / --stop / --repair / --reembed / --hook-submit / --save-claude-turn / --run-server）+ FastAPI アプリ
│   ├── n3mc_hook.py             # UserPromptSubmit フックエントリ: audit.log 書き込み → --hook-submit 呼び出し
│   ├── n3mc_stop_hook.py        # Stop フックエントリ: audit.log 書き込み → --save-claude-turn → --stop 呼び出し
│   └── core/
│       ├── __init__.py
│       ├── database.py          # DB 層: スキーマ定義・CRUD・PRAGMA 設定・マイグレーション
│       └── processor.py         # 処理層: 埋め込み生成・ランキング計算・purify（文書設計によるコードブロック置換）
├── tests/                       # pytest スイート（§7 参照）
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_safe_path.py        # 安全なインポートパス: 今のフォルダのファイルが N3MC の中で動かない（モデル不要、§7）
│   ├── test_api.py
│   ├── test_database.py
│   ├── test_dedup_concurrent.py # 同じターンの同じ文を同時に 2 回保存する（モデル不要、§7 Layer 1）
│   ├── test_hooks.py
│   ├── test_hooks_encoding.py
│   ├── test_processor.py
│   ├── test_regressions.py      # 回帰テスト（モデル不要、§7 Layer 5）
│   ├── test_search_port.py # 検索: 日本語の FTS のグラム、バイグラム索引、システムの入力の除外、返答での並べ替え（モデル不要、§7 Layer 5）
│   ├── test_pair_dedupe.py      # 往復の重複を出さない、同じ content の集約の値（モデル不要、§7 Layer 5）
│   ├── test_short_answer.py     # Layer 5: 同じ質問の答えのある往復（モデル不要）
│   ├── test_chunk_and_hook_paths.py   # チャンクの長さの上限、Windows のフックのパス（モデル不要、§7 Layer 5）
│   └── test_index_meta.py       # meta 表、モデルの食い違いの通知、--reembed（モデル不要、§7 Layer 5）
└── .claude/                     # プロジェクト固有 Claude Code 設定（git 追跡）
    ├── CLAUDE.md                # プロジェクト用ガイダンス（N3MC は何も書き足さない。旧版の memory_context.md への @import は --stop が取り除く）
    └── rules/
        └── n3mc-behavior.md     # AI 行動指針（--stop により自動生成・版の更新）
```

### ユーザーデータのレイアウト（`n3mc --init` が生成。リポジトリには含まれない）
```
~/.n3mc/                            # 必要に応じて $N3MC_HOME で上書き可能
├── config.json                     # 永続設定（完全なスキーマは §3「識別子」）
└── .memory/
    ├── n3memory.db                 # SQLite DB (vec0 + FTS5)
    ├── n3mc.pid                    # FastAPI サーバーの PID ファイル（サーバー稼働中のみ存在）
    ├── audit.log                   # JSONL フック監査ログ（追記専用、他の処理に先立って書き込まれる。コードブロックを含む生のテキスト — §5.4「audit.log の大きさと中身」）
    ├── audit.log.1                 # 1 つ前の世代の audit.log（audit.log が 50 MB を超えたときに作られる）
    ├── server.log                  # バックグラウンドサーバーの stderr（§3「サーバーの起動」。上限 1 MB）
    ├── n3memory.db.corrupt-<YYYYmmddHHMMSS>.bak  # 整合性チェックに失敗したときに退避した DB（-wal / -shm も一緒。§3.5）
    ├── notices.json                # 人が対応すべき知らせ（ポートの重なり、読めない config.json 等。§3「知らせ」）
    ├── .memory_context_retired     # 旧 memory_context.md を片付け済みであることを示すマーカー（§4 --stop）
    ├── turn_id_<session>.txt       # UserPromptSubmit と Stop フック間で Q-A pairing をハンドオフ（Claude Code の session_id ごと。session_id がないときは turn_id.txt。30 日より古いファイルは --stop が削除する）
    ├── vec_model.txt               # v1.7.0 以前：モデルの印。meta.embed_model を埋めるために一度だけ読む（§3.5）。書き込まない
    ├── fts_punct_cleaned           # v1.7.0 以前：印のファイル。もう読まない（meta 表、§3.5）
    ├── fts_bigram_v1               # v1.7.0 以前：印のファイル。もう読まない（meta 表、§3.5）
    └── vec_e5v2_migrated           # 以前の版が置いた目印のファイル。今のコードは読みも書きもしない（作らないこと）
```

### コンソールスクリプト（`pip install` でインストール）
| スクリプト名 | 対応モジュール | 用途 |
|---|---|---|
| `n3mc` | `n3memorycore.n3memory:main` | 人間と Claude Code 用の主 CLI |
| `n3mc-hook` | `n3memorycore.n3mc_hook:main` | UserPromptSubmit フック（`n3mc --init` が `~/.claude/settings.json` に登録） |
| `n3mc-stop-hook` | `n3memorycore.n3mc_stop_hook:main` | Stop フック（`n3mc --init` が `~/.claude/settings.json` に登録） |

### pyproject.toml

`pyproject.toml` は、下のとおりに書くこと。配布名 `n3memorycore-free` は、PyPI での名前であり、この文書のセットアップの確認が探す名前である。依存の下限は、コードを確かめた版である。`pydantic` は直接の依存である（サーバーのリクエスト本文に使う）。

```toml
[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "n3memorycore-free"
version = "1.10.3"
description = "Persistent hybrid-search memory store for Claude Code (Free Edition)"
readme = "README.md"
requires-python = ">=3.10"
license = { text = "Apache-2.0" }
authors = [
    { name = "N3MemoryCore contributors" },
]
keywords = ["claude", "claude-code", "memory", "rag", "embedding", "sqlite-vec"]
classifiers = [
    "Development Status :: 4 - Beta",
    "Intended Audience :: Developers",
    "License :: OSI Approved :: Apache Software License",
    "Operating System :: Microsoft :: Windows",
    "Operating System :: POSIX :: Linux",
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.10",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Topic :: Software Development :: Libraries :: Python Modules",
]
dependencies = [
    "fastapi>=0.110",
    "uvicorn>=0.27",
    "pydantic>=2.0",
    "sentence-transformers>=2.5",
    "sqlite-vec>=0.1.6",
    "uuid7>=0.1.0",
    "psutil>=5.9",
]

[project.optional-dependencies]
test = [
    "pytest>=7.0",
    "httpx>=0.27",
]

[project.scripts]
n3mc           = "n3memorycore.n3memory:main"
n3mc-hook      = "n3memorycore.n3mc_hook:main"
n3mc-stop-hook = "n3memorycore.n3mc_stop_hook:main"

[project.urls]
Homepage = "https://github.com/NeuralNexusNote/n3mc-free"
Issues   = "https://github.com/NeuralNexusNote/n3mc-free/issues"

[tool.setuptools.packages.find]
where = ["."]
include = ["n3memorycore*"]
exclude = ["tests*"]
```

## 3. 技術仕様（一切の変更禁止）

> **⚠️ AI自動変更禁止**: 以下の仕様をAIが速度向上・最適化を理由に自律的に変更してはならない。埋め込みモデル・次元数・同期書き込み設定の変更は、人間が `config.json` を手動編集することでのみ許可される。

### ID 階層構造

N3MemoryCore は 6 つの ID フィールドで各レコードの出所と文脈を識別する：

| ID | 保存場所 | 生成タイミング | 粒度 | 用途 |
|---|---|---|---|---|
| `id` (PK) | DB レコード | レコード作成時 (UUIDv7, 時系列順) | **1 レコード** | 各記憶の一意識別子 — 削除・重複検出に使用 |
| `owner_id` | `config.json` | 初回起動時 (UUIDv4) | **所有者 / N3MC サーバー** | N3MC FastAPI インスタンス／データ所有者の識別 — 共有・マルチユーザーシナリオやインポート時の出所保持に使用 |
| `session_id` | ホストから供給（フック stdin JSON） または メモリ内フォールバック | 会話単位 | **タスク / プロジェクト / 会話** | 1 つのタスク・プロジェクト・会話スレッドに属する記憶をまとめて浮上させるためのグルーピングキー。Claude Code は UserPromptSubmit / Stop フックの stdin JSON に `session_id` フィールド（会話セッション ID）を供給するため、フックはこれを `/buffer` `/search` に転送する。他のホスト（独自タスク番号、Ollama 風 UI 等）も自前のセッション識別子を API で渡せる。ホストが `session_id` を供給しない場合、または CLI 直接呼び出し（フックを介さない）の場合は、`n3memory.py` 起動時に生成された UUIDv4 にプロセス単位でフォールバックする。Free 版・Pro 版ともに `b_session` ランキングバイアスを駆動する |
| `local_id` | `config.json` / API | 初回起動時 (UUIDv4)、またはリクエストごと | **エージェント / インストール** | 発話するエージェントの UUIDv4 識別子（1 つの Claude Code インストール = 1 つの `local_id`、同一 DB 上の異なるエージェントは別 UUID を持つ）。レコードに保存される。**Free 版では `b_local` は無効（常に 1.0）** — エージェント単位のランキング乗数は Pro 機能。下記「検索ランキングバイアス」を参照 |
| `turn_id` | DB レコード | 利用者の発言を保存するとき (UUIDv4) | **1 往復** | 利用者の発言 1 つと、それに答える返答を結ぶ。`--hook-submit` が作り、`[user]` のチャンクに付けて `turn_id_<session>.txt` に書く。`--save-claude-turn` がそれを読んで `[claude]` のチャンクに付ける（§5「Q-A ペアリング契約」）。検索結果の Q-A の往復、`--show-turn`、`--recall-thread`、1 往復 2 チャンクまでの上限に使う。手動の `--buffer` では NULL |
| `agent_name` | DB レコード | バッファ呼び出し時 (任意文字列) | **エージェント表示名** | エージェントの人間可読なラベル（例：`"claude-code"`）。`--buffer --agent-id <name>` オプションが設定するのは**この**フィールド（オプション名は互換のため残している。§3.7）。`local_id` を設定することはない |

**階層関係：**

```
owner_id  (データフォルダ ~/.n3mc とその持ち主: config.json、初回起動時)
  └── local_id  (インストール: config.json、初回起動時。どのセッションでも同じ)
        └── session_id  (Claude Code の 1 つの会話。フックが渡す。ないときはプロセスごとの UUIDv4)
              └── turn_id  (1 往復: 利用者の発言 1 つと、その返答)
                    └── id  (1 件のレコード = 1 チャンク、UUIDv7)

agent_name  (表示用のラベル。階層の外にある。フックは "claude-code")
```

`local_id` はセッションごとのエージェントではない。`config.json` に 1 回だけ書かれ、フックと CLI は送らないので、1 つのインストールのレコードはすべて同じ値を持つ（API の呼び出し側は、要求ごとに自分の `local_id` を渡せる）。長い発言は、同じ `turn_id` を持つ複数の `id` のレコードになる。Free では 1 つのインストールに DB が 1 つなので、`owner_id` と `local_id` はそれぞれ 1 つの値のままである。レコードを見分けるのに役立つのは、ほかの DB のレコードを取り込むとき（Pro）だけである。

**検索ランキングバイアス（Free 版）：**
- `session_id` 一致 → `b_session = 1.0`（不一致または NULL: `0.6`）— **タスク／プロジェクト単位で会話をまとめる**ことで、進行中のやり取りに属する記憶が無関係な過去セッションの記憶より上位に来る。Free 版では類似度・新鮮度に次ぐ主要ランキングシグナル。
- `local_id` — レコードに保存されるが、**Free 版のランキングには使用されない**。ローカルバイアス（`b_local`）は Pro 機能であり、Free 版では一致／不一致に関わらず `b_local` は常に 1.0。Pro 版では一致時 `b_local = 1.0`、不一致時 `b_local = 0.8` を適用し、同一 DB 上の他エージェントの記憶よりも自エージェントの記憶を追加で優先する。

### 埋め込み
- **デフォルトモデル**: `intfloat/multilingual-e5-base` / ベクトル: float[768]
- デフォルトを多言語モデルにしているのは意図的 — 日本語・英語・中国語・韓国語など 100 言語以上を箱出しでインデックス可能。単一言語で高精度を出したい場合はユーザー側でモデルを差し替える（後述「言語特化モデルへの切り替え」参照）。デフォルトリリースでは言語特化の判断をしない。
- 取得時は必ず `normalize_embeddings=True` を指定し、L2 正規化済みベクトル（norm=1）を保証せよ。
- **入力プレフィックス（必須）**: このモデルはプレフィックスなしでは精度が大幅に低下する。以下を厳守せよ:

```python
# 保存時（文書として登録）
text_to_embed = "passage: " + content

# 検索時（クエリとして照合）
text_to_embed = "query: " + keyword
```

#### 言語特化モデルへの切り替え（ユーザー側のカスタマイズ）

埋め込みモデルは `~/.n3mc/config.json` の `embed_model` フィールドで決まる（デフォルト `intfloat/multilingual-e5-base`。初回起動時にファイルへ書き込まれる）。**環境変数による上書きはない**: `config.json` には常に `embed_model` があるので、`$N3MC_EMBED_MODEL` のような変数を設けても効かない（設けないこと）。また §3 はモデルの変更を人間による `config.json` の編集だけに限っている。

**ローカルのスナップショット**: `SentenceTransformer(name)` が失敗したら、`_load_model` は通信せずに同じモデルの完全なローカルスナップショットを探し（`huggingface_hub.snapshot_download(name, local_files_only=True)`）、そのパスから読み込む。完全なスナップショットがなければ、元のエラーを出す。キャッシュが完全なら、オフラインでも埋め込みを作れる。

**読み込みの失敗**: モデルを読み込めない場合（オフラインでの初回起動、Hugging Face のキャッシュがない、`embed_model` の綴り間違い）、保存や検索のたびに読み込みを再試行しない。失敗したあと 60 秒間（`MODEL_RETRY_SECONDS`）は `get_model()` が再試行せずにすぐ例外を出す。これにより、保存はそれぞれダウンロードの試行を待たずにベクトルなしのレコードに切り替わり（後の `--repair` で再インデックスされる）、検索は `embed_query` の警告（§5）付きでキーワードのみになる。失敗した試行ごとに stderr へ 1 行出す（多くても 1 分に 1 回）。

ユーザーが設定し得る例:

| 目的 | `embed_model` 値 | ベクトル次元 |
|---|---|---|
| 英語特化、若干高精度 | `intfloat/e5-base-v2` | 768 |
| 多言語、高精度（より遅く・大きい） | `intfloat/multilingual-e5-large` | 1024 |
| 日本語特化 | `cl-nagoya/sup-simcse-ja-base` | 768 |
| 英語、より小さく・高速 | `intfloat/e5-small-v2` | 384 |

**⚠️ ベクトル次元の制約**: `memories_vec` は固定の `float[768]` 次元で作成される。異なる次元のモデルへ切り替える場合は vec テーブルの再作成（および全レコードの再埋め込み）が必要。リファレンス実装は同一次元のモデル切り替えのみ手動介入なしでサポートする。

**アップグレード手順（同一次元のモデル切り替え）**:
1. `~/.n3mc/config.json` を編集 → `embed_model` を新モデル名に変更。
2. サーバー再起動（`_stop_stale_server` と同じやり方で止める — §3。PID ファイルの番号だけを頼りに止めない — か、次回 CLI 呼び出しで自動的に再起動される）。
3. 次回の `/repair` がモデルの食い違いを見つけ（`meta.embed_model`、§3.5「索引の情報」）、知らせ `embed_model_mismatch` を出す。保存されたベクトルは旧モデルのままなので、作り直すまで検索品質は劣化する。
4. `n3mc --reembed` を実行する：すべての記録を新しいモデルで埋め込み直す（途中から再開できる。§3.5）。印を消して `n3mc --repair` を実行しても、ベクトルは作り直され**ない**：`--repair` は欠けたベクトルを足すだけである。

**⚠️ 異なる次元のモデル切り替え**: リファレンス実装では手動 SQL なしには非対応。`memories_vec` テーブルを drop → 新次元で再作成 → `meta` の `embed_model`・`embed_dim`・`embed_model_at` の行を削除 → `n3mc --reembed`。（`--reembed` だけでは、表と次元の違うモデルを受け付けない。）

### モジュール間インポート
`sys.path` ハックは使用せず、パッケージ相対インポートを使用すること。パッケージ内部:

```python
# n3memorycore/core/processor.py
from .database import (
    get_connection,
    init_db,
    insert_memory,
    search_vector,
    search_fts,
    get_all_memories,
    delete_memory,
    count_memories,
    check_exact_duplicate,
    find_unindexed_memories,
    serialize_vector,        # /repair エンドポイントで必須
    get_memories_by_turn_id, # Q-A pairing で必須
    strip_fts_punctuation,   # /repair の FTS マイグレーションで必須
    search_fts_bigram,       # CJK のバイグラム索引（§3「CJK バイグラムの索引」）
    get_vector,              # get_vector(conn, rowid): その行のベクトル。なければ None（返答での並べ替え、§5）
    deserialize_vector,      # serialize_vector の逆
)
```

```python
# n3memorycore/n3memory.py
from .paths import (HOME_DIR, MEMORY_DIR, DB_PATH, PID_FILE, AUDIT_LOG, CONFIG_FILE, NOTICES_FILE,
                    claude_paths, SERVER_LOG, SERVER_START_FAILED, TURN_ID_FILE, python_cmd)
from .core.database import (
    get_connection, init_db, migrate_schema, insert_memory, insert_memory_once,
    check_exact_duplicate, search_vector, find_unindexed_memories,
    strip_fts_punctuation, serialize_vector, fts_index_text, bigram_text,
    get_meta, set_meta, delete_meta, vec_table_dim,
    count_memories, get_all_memories, get_memories_by_turn_id,
    FTS_TEXT_RULES, _FTS_PUNCT_RE,
)
from .core.processor import (
    embed_passage, cosine_sim_from_l2, hybrid_search,
    chunk_text, add_chunk_prefixes, purify_text, render_memory_context,
    render_placeholder, sanitize_surrogates, set_embed_model, _fmt_saved, NO_RESULTS,
)
from .core import processor
```

```python
# n3memorycore/n3mc_hook.py and n3memorycore/n3mc_stop_hook.py
from .paths import AUDIT_LOG, python_cmd
```

`paths.py` は `$N3MC_HOME` が設定されていればそれを、未設定なら `~/.n3mc/` を `HOME_DIR` として解決する。`MEMORY_DIR`、`DB_PATH`、`PID_FILE` 等はすべてこれから派生する。プロジェクト固有の `.claude/` パスは `claude_paths()` がカレントディレクトリから解決する。

この文書のほかの所で説明していない名前:

- `core/database.py`: `get_meta(conn, key)` は `meta` のキーの値を返す（なければ `None`）。`set_meta(conn, key, value, commit=True)` と `delete_meta(conn, key, commit=True)` は 1 つのキーを書く・消す（§3.5「索引の情報」）。`vec_table_dim(conn)` は表そのものから読んだ `memories_vec` の次元を返す（なければ `None`）。
- `core/processor.py`: `set_embed_model(name)` は `config.json` の `embed_model` のモデル名を設定する（`get_model()` を名前なしで呼んだときに使う）。`NO_RESULTS` は `_No relevant memories found._` の行。`_fmt_saved(ts)` は `saved=` の時刻（ローカル時刻）を作る。
- `sanitize_surrogates(obj)` は `core/processor.py` に置く。文字列から、また `dict` や `list` の中の文字列から再帰的に、孤立したサロゲートを取り除く（そろったサロゲートの対は、その文字にする。`None` やほかの値はそのまま返す）。`purify_text` は、コードブロックを置き換える前に入力をこれに通す。そのため、`purify_text` を通して保存する経路はすべて取り除かれる。
- `paths.py`: `SERVER_LOG`（`.memory/server.log`）、`SERVER_START_FAILED`（印のファイル `.memory/server_start_failed`、§3「サーバーの起動」）、`TURN_ID_FILE`（`.memory/turn_id.txt`。`session_id` がないときに使う）、`python_cmd()`（下の「安全なインポートパス」）。

### 常駐型 FastAPI サーバー
- **ポート**: デフォルト `18520`（`config.json` の `server_port` で変更可）。同じ PC で別の N3MC（Pro 版など）を動かすときは、フォルダごとに `server_port` を分けること。
- **待ち受けアドレス**: `bind_host`（既定 `127.0.0.1`）。**既定のまま使うこと。** サーバーの API（検索・一覧・`/shutdown` 等）には認証がないため、ほかの値にするとネットワークから届く。`127.0.0.1` 以外が設定されていたら、起動時に stderr へ警告を出す。
- **起動タイミング**: `n3mc` のいずれかのサブコマンド（または `python -m n3memorycore.n3memory`）の実行時、下の「サーバーの確認と入れ替え（`ensure_server`）」に従い、必要なら `python -m n3memorycore.n3memory --run-server` として自動的にバックグラウンド起動せよ。PID ファイルの書き込みはアトミック操作（例: `open(..., 'x')` 排他作成フラグ）を使用し、複数プロセスの同時起動を防止すること。
- **通信方式**: HTTP over TCP (`http://127.0.0.1:{port}`)。**プロキシを通さない**：`_post` / `_get` は、`urllib.request.urlopen` ではなく `urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=…)` で要求を開く。既定の opener は `HTTP_PROXY` やシステムのプロキシ設定に従う。プロキシがあり、`NO_PROXY` に `127.0.0.1` がないと（社内の PC ではふつうにある）、要求がすべてプロキシに送られ、サーバーがないと判断され、フックのたびにサーバーの起動を待ち、検索は「still starting」になり、保存はベクトルなしの直接保存になる。
- **Host ヘッダーの確認**: すべてのエンドポイントは、リクエストの `Host` ヘッダーが `127.0.0.1:<port>` または `localhost:<port>` でなければ 403 を返す。そうしないと、ユーザーのブラウザで開いた Web ページが DNS リバインディング（127.0.0.1 に解決される名前）でサーバーに届き、`GET /list` を読めてしまう。CLI は常に `Host: 127.0.0.1:<port>` を送る。FastAPI の `TestClient` は `testserver` を送るので、テストではヘッダーを明示するか、確認を差し替える。**`<port>` は、このサーバーのプロセスが待ち受けているポート**（起動時に読んだ `server_port`）で、いまの `config.json` の値ではない。利用者が `server_port` を変えたあとも、古いサーバーが自分のポートで `/health` と `/shutdown` に答えられないと、CLI が止められない（下の「PID ファイルの扱い」）。
- **`Origin` ヘッダー付きのリクエストを断る**: リクエストに `Origin` ヘッダーがあれば、値に関係なく（`null` を含む）、すべてのエンドポイントは 403 を返す。`Origin` のないリクエストには、上の `Host` の確認がそのまま働く。ブラウザは、Web ページが別のサイトに送るリクエスト（`fetch`、フォームの POST）に `Origin` を付ける。サーバーは `127.0.0.1` で認証なしに待ち受けるので、ユーザーが開いたページからリクエストを送れてしまい、`Host` の確認では止まらない（その `Host` は `127.0.0.1:<port>` になる）。CLI、フック、テストのクライアントは `Origin` を送らないので、それらの動きは変わらない。この確認は `Host` の確認と同じ場所で、どのエンドポイントの処理よりも前に行う。
- **エンドポイントでイベントループを止めない**: 埋め込みや DB を扱うエンドポイント（`/buffer`・`/search`・`/repair`・`/list`）は `async def` ではなく普通の `def` で定義し、FastAPI のスレッドプールで動かす。これで長い `/repair` の間も `/health` が応答し続ける。（中で同期処理をする `async def` にすると、長い `/repair` の間 `/health` がタイムアウトし、CLI がサーバーなしと判断して起動・入れ替えの処理に入ってしまう。）エンドポイントが使う SQLite 接続はそのエンドポイントの呼び出しの中で開き（リクエストごとに 1 接続）、スレッドをまたいで共有しない。
- **死活監視**: CLI実行のたびに `/health` エンドポイントへPINGし、応答の中身でサーバーが自分のものか・最新のコードか を判定せよ（下記）。

#### サーバーの名乗り（`/health`）

`GET /health` は次を返す:

```json
{"status": "ok", "root": "<HOME_DIR の絶対パス>", "code_version": "<16桁>", "pid": 12345}
```

- `root`: そのサーバーのデータフォルダ（`$N3MC_HOME` または `~/.n3mc`）の絶対パス。比較は `os.path.normcase(os.path.abspath(...))` で行う。
- `code_version`: パッケージ `n3memorycore` のすべての `.py` ファイル（`__pycache__` を除く。パッケージの中の相対パス（区切りは `/`）の順に、相対パスと内容を入れる）と、`config.json` の中身（JSON として読めたら、キーの順に並べ直して `json.dumps(..., sort_keys=True)` したもの。読めなければ生のバイト列）をまとめた SHA-256 の先頭 16 桁。**空白やキーの順だけの違いでは変わらない。** ファイルを 3 つ（`n3memory.py`・`core/database.py`・`core/processor.py`）に限ると、`paths.py` などほかのファイルだけを直した更新でサーバーが入れ替わらず、古いコードのまま動き続ける。`_load_config` が `config.json` を書き直した場合は計算し直す。**サーバーは自分の `code_version` を、動くための設定に `_load_config` が使ったのと同じ `config.json` の内容（読んだバイト列。キーを補って書いたときは書いた内容）から計算し、ファイルを開き直さない。** そのため、その読み取りのあとに変えると、クライアントの値と違い、サーバーは stale として入れ替わる（2 回目の読み取りがあると、その間に変えたとき、古い設定で動くサーバーが新しいハッシュを返し、入れ替わらず、変更が反映されない）。
- `pid`: サーバープロセスの PID。

#### サーバーの確認と入れ替え（`ensure_server`）

CLI は `/health` の応答を次のように判定する（`_health_decision(health)`。戻り値は `'ok'`・`'stale'`・`'foreign'`・`'legacy'`・`'none'` のどれか）。この確認をするのは、サーバーを使うコマンド（`--buffer`・`--search`・`--repair`・`--hook-submit`・`--save-claude-turn`）だけで、自分の DB を直接読む `--list`・`--recall-thread`・`--show-turn` と、`--stop`・`--init` では行わない:

| 応答 | 判定 | 動作 |
|---|---|---|
| `root` が自分と同じ、`code_version` も同じ | 正常 | そのまま使う |
| `root` が自分と同じ、`code_version` が違う | 自分の古いサーバー | 止めて起動し直す |
| `root` が自分と違う | 別のフォルダのサーバー | **止めない。使わない。** 下記「ポートが別のフォルダのサーバーのとき」 |
| `root` を返さない（v1.3.x 以前のサーバー） | 確かめが要る | psutil で自分のサーバーだと確かめられたら止めて起動し直す。確かめられない（または止められない）ときは別のフォルダのサーバーと同じ扱い（`_FOREIGN_SERVER_ROOT` には `(unknown: the server did not report its folder)` を入れ、知らせ `port_conflict` を出す） |
| 応答なし | サーバーなし | 下記「PID ファイルの扱い」 |

- **止め方（`_stop_stale_server`）**: まず `POST /shutdown`（本文 `{"root": "<自分の HOME_DIR>"}`）を頼む。v1.3.x のように `/shutdown` を持たないサーバーにだけ、psutil で確かめてからプロセスを終了する。**PID ファイルの番号では止めない**（別のプロセスに使い回されている可能性がある）。
- **psutil での確かめ（`_is_own_server_process`）**: PID は `/health` の `pid`、それがなければポートで待ち受けているプロセス（`psutil.net_connections`）から得る。そのプロセスのコマンドラインに `n3memorycore.n3memory` と `--run-server` があり、環境変数 `N3MC_HOME` から解いたデータフォルダが自分の `HOME_DIR` と同じときだけ「自分のサーバー」とする。psutil が入っていない・権限がない・どれかが一致しない、のときは「確かめられない」。
- 確かめられないときは止めず、「古いサーバーを止められない。同じ `server_port` を別の N3MC のフォルダが使っている可能性もある。各フォルダの `config.json` の `server_port` を確かめ、手で起動し直すこと」という知らせ（`stale_server`）を出す。自分の古いサーバー（`root` が同じ）を止められなかったときは、同じ DB を使っているので、そのまま使い続ける（`ensure_server` は True）。止められなかったと決める前に、`/health` をもう一度取る。こちらの `/shutdown` の直前に別のコマンドがサーバーを止めていれば（応答なし）、知らせを出さずに「応答なし」の扱いに進み、新しいサーバーがもう起動していれば（健全）、それを使う。
- **PID ファイルの扱い**: `/health` が応答しないとき、PID ファイルの番号のプロセスが**このフォルダのサーバーだと確かめられたとき（起動中）だけ**、PID ファイルを残したまま `/health` を最大 60 秒（0.5 秒間隔）見て待つ。60 秒たってもまだ起動中なら（初回起動はモデルのダウンロードで 2〜10 分かかる）、**別のサーバーを起動せず、PID ファイルも消さない**。このコマンドはサーバーなしで進め（保存は `_buffer_direct` へ、検索は `_(memory search unavailable: the memory server is still starting)_` を出す）、次のコマンドでまた確かめる。この最大 60 秒の待ちはフックの中で起きるので、`--init` は 2 本のフックを `"timeout": 120` で登録する（§4「フックの制限時間」）。それ以外（番号のプロセスが死んでいる、別のプロセスに使い回されている）は、待たずに PID ファイルを消して起動する。
  - **サーバーが別のポートにいるとき**: 待つ前に、確かめたそのプロセスが、いまの `server_port` 以外のポートで待ち受けていないかを調べる（psutil で、その PID の `LISTEN` の接続）。サーバーが動いている間に利用者が `server_port` を変えると、こうなる。新しいポートの `/health` はずっと答えないので、この確認がないと、コマンドのたびに 60 秒待ち、サーバーはいつまでも起動しない。そうしたポートのうち `/health` がこのフォルダの `root` を返すものに `POST /shutdown`（本文 `{"root": "<自分の HOME_DIR>"}`）を送り、プロセスが終わるのを最大 15 秒待ち、PID ファイルがまだその PID を持っていれば消し、待たずにいまのポートでサーバーを起動する。`/health` が答えないポートや、別の `root` を返すポートには何もしない。PID ファイルの番号でプロセスを止めないことは変わらない。起動中のサーバーはまだどのポートでも待ち受けていないので、上の 60 秒の待ちはそのまま働く。
- **psutil は必須**: 上の PID ファイルの確かめには psutil が要る。psutil がないと、起動中のサーバーを一度も確かめられず、モデルの読み込み中にコマンドのたびに PID ファイルを消して別のサーバーを起動してしまう（`open(..., 'x')` による防止はこの削除で効かなくなる）。それでも `import psutil` に失敗した場合（壊れたインストール）は、PID ファイルの更新時刻から 60 秒間は PID ファイルのプロセスをすべて「起動中」、それ以降は死んでいるものとして扱う。作られてから 60 秒未満の PID ファイルがある間は、2 つ目のサーバーを決して起動しない。
- 自分で起動したサーバーが応答した時点で、`stale_server`・`port_conflict`・`server_start_failed` の知らせを消す。

#### サーバーの起動（`_start_server`）

0. **起動する前に起動を予約する**：`Popen` の前に `open(..., "x")` で PID ファイルを作り、`Popen` が返るまで空のままにし、返ったら子プロセスの PID を書く。`FileExistsError` なら、ほかのプロセスがサーバーを起動している（または動かしている）：起動せず、上の「PID ファイルの扱い」に従う。`Popen` が例外を出したら、予約を消す。**空か読めない PID ファイル**（予約から書くまでの間）は、ファイルの更新時刻から 60 秒の間「起動中」として扱い、死んだプロセスとは扱わない。消さず、2 つ目のサーバーも起動しない。60 秒を過ぎたら死んだものとして扱う。PID ファイルを作らなかったプロセスは、それに書かない。書くのは 2 つだけで、予約したプロセスが子の PID を書き、サーバー自身（`--run-server`）が起動したときに自分の PID で上書きする（ふつうは同じ番号。Windows の venv では、`Popen` が起動する `python` が本当のインタープリターを子として動かすランチャーのことがあり、番号が違うことがある）。（`_start_server` が先に `Popen` を呼び、そのあとで PID ファイルを作り、あれば上書きすると、同時に動いた 2 つのフックがどちらもサーバーを起動し、モデルを 2 回読み込み、2 つ目はポートを取れずに失敗し、PID ファイルがその失敗したプロセスを指すことがある。）
1. 下の「Clean CLI」のとおり `subprocess.Popen` で `python -m n3memorycore.n3memory --run-server` を起動する。stdout と stdin は `DEVNULL`、**stderr は `.memory/server.log` に追記する**（ファイルが 1 MB を超えていたら起動前に切り詰める）。サーバーはフックのプロセスから**切り離し**、フックが終わっても動き続けるようにする: Windows では `creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW`、それ以外では `start_new_session=True`。**作業フォルダはデータフォルダ（`HOME_DIR`）にする**（`cwd=_server_cwd()`）。サーバーは何日も動き、Windows ではプロセスの作業フォルダを消すことも名前を変えることもできないので、最初にサーバーを起動したフックのフォルダ（利用者のプロジェクトや作業ツリー）を指定しない。例外は、ソースのチェックアウトをその場で動かすとき（このパッケージの親フォルダが今のフォルダ。下の「安全なインポートパス」で `-P` を付けないとき）で、子はそこからしかパッケージを見つけられないので、そのフォルダにする。サーバーの中の処理は作業フォルダに頼らない。子の環境の `N3MC_HOME` には、データフォルダを絶対パスで渡す（利用者が相対パスを設定していると、新しい作業フォルダから見て別のフォルダを指すため）。
2. `/health` を 0.5 秒ごとに最大 60 秒見る。**待っている間に子プロセスが終了したら（`proc.poll() is not None`）、すぐに待つのをやめる** — ポートを N3MC 以外のプログラムが使っている、依存パッケージがない、DB を開けない、などの場合。**応答は、`ensure_server` と同じ確認を通ったときだけ使う**：`root` がこのフォルダであること（「ok」、または「stale」— このフォルダの、コードの違うサーバーで、次の呼び出しが入れ替える）。別のフォルダのサーバーが答えたとき（同じ `server_port` の 2 つのフォルダを同時に起動し、もう一方が先にポートを取った）や、`root` を返さないサーバーのときは、決して使わない。`_FOREIGN_SERVER_ROOT` を設定し、上の表と同じ `port_conflict` を出し、サーバーなしで進む（保存は `_buffer_direct`、検索はしない）。どんな応答でも待ちを終えると、その呼び出しの検索と保存が別のフォルダの記憶に向かってしまう。
3. そうして早く終了したときは、知らせ `server_start_failed`（"The N3MC memory server could not start (exit code <n>). See <path of server.log> for the reason."）を出し、時刻を `.memory/server_start_failed`（マーカーファイル）に書き、PID ファイルが終了したその子プロセスの PID を持っていれば消し、サーバーなしで進める（直接保存 / `memory search unavailable`）。`Popen` そのものが例外を出したときも、サーバーなしで進む（stderr に 1 行。知らせとマーカーは書かない）。
4. `.memory/server_start_failed` が作られてから 5 分未満の間は、サーバーの起動を試み直さず、そのままサーバーなしの処理に進む。これにより、壊れた環境でフックのたびに最大 60 秒かかることを防ぐ。サーバーが応答したらマーカーを消し、知らせも消す。
5. 60 秒たっても子プロセスが生きていれば、まだ起動中（モデルのダウンロード）なので、そのまま動かしておき、上の「起動中」の決まりに従う。
6. フックは `"timeout": 120` で登録する（§4「フックの制限時間」）。この最大 60 秒の待ちと、そのあとの保存が、Claude Code にフックを止められる前に終わるようにするため。
7. **60 秒の待ち（ここと「PID ファイルの扱い」の 2 つ）は、見た回数ではなく時計で測る**：ループの前に `time.monotonic()` で期限を決め、期限を過ぎたらやめ、`/health` の 1 回ごとの待ちは残りの時間までにする（`min(HEALTH_TIMEOUT, 期限 - 今)`）。見る回数の上限 120 回も残し、sleep の関数を差し替えたときもループが終わるようにする。接続は受け付けるのに答えないプロセス（固まったサーバー、一時停止したプロセス）では、`/health` が毎回 5 秒のタイムアウトまで待つ。120 回で数えると、待ちは最長 120 ×（5 + 0.5）= 660 秒になり、Claude Code は 120 秒でフックを止めてその出力を捨て、利用者の発言は保存されない。

> **⚠️ 理由**: 子プロセスを見ずに 60 秒待ち切り、その stderr を `DEVNULL` に捨てると、ポートが別のプログラムに使われていたり、サーバーが起動時に落ちたりしたとき、フックのたびに 60 秒止まり、理由もどこにも残らない。

#### `/shutdown`

`POST /shutdown`（本文 `{"root": str}`）。`root` がサーバー自身の `root` と同じときだけ `{"status": "ok"}` を返し、応答を返し終えたあとに自分で終了する（PID ファイルが自分の PID なら消す）。違えば 403。テストでは本物のサーバーに送らないよう、`_request_shutdown` と `_post` を必ず差し替えること。

#### ポートが別のフォルダのサーバーのとき

`ensure_server` は False を返し、モジュール変数 `_FOREIGN_SERVER_ROOT` にそのサーバーの `root` を入れ、知らせ `port_conflict`（"Port <port> is used by the N3MC server of another folder (<root>). Memories of this folder (<HOME_DIR>) are saved directly and not searched until the port is free. Give each N3MC folder its own server_port in its config.json."）を出す。このとき **記録が別のフォルダの DB に混ざらないように**:

- 保存（フック・`--buffer`・`--save-claude-turn`）は自分の DB に `_buffer_direct` で直接書く（埋め込みは、自分のサーバーが動いたときの `/repair` で付く）。
- 検索（フック・`--search`）はしない。出力は `# Recalled Memory Context\n\n_(memory search unavailable: another N3MC folder's server is using port <port>)_\n`。
- `--repair` は何もせずに戻り、理由を stderr に 1 行出す。`/repair` も送らない。
- `--list`・`--recall-thread`・`--show-turn` はもともと自分の DB を直接読むので、そのまま動く。

#### 同じ PC のほかの N3MC のサーバーにつなぐ(任意)

既定では、このフォルダは自分の記憶を持つ(**単独の形**)。同じ PC ですでに動いているほかの N3MC Free または Pro(SQLite)の記憶を共有したいとき(ほかの AI エージェント用の版を含む)は、`config.json` に 2 つのキーを両方書く:

```json
  "connect_server_port":  18521,
  "connect_server_root":  "C:/Users/<you>/.n3mc-pro"
```

`connect_server_port` はつなぎ先の `server_port`(1〜65535 の整数。真偽値は不可)、`connect_server_root` はつなぎ先のデータフォルダ(その `HOME_DIR`)の絶対パス。既定はどちらも `null`。この 2 つは `_config_value_ok` ではなく、ここで確かめる。

- **どちらの形か**: 両方 `null` → 単独の形。両方が正しい値で、root がこのフォルダ自身の `HOME_DIR` でない → **つなぐ形**。それ以外(片方だけ、型の違い、相対パス、自分自身の root)→ 単独の形のまま、知らせ `connection_incomplete`(「connect_server_port and connect_server_root must both be set to valid values to share another N3MC server's memory. This folder keeps its own memory until then.」)を出す。両方が正しい値になるか、両方 `null` になったら知らせを消す。
- **毎回つなぎ先を確かめる**: 検索と保存の前に毎回、`http://127.0.0.1:<connect_server_port>` に `GET /health` を送り(プロキシを通さない、`Host: 127.0.0.1:<connect_server_port>`、5 秒)、`root` と `connect_server_root` を `os.path.normcase(os.path.abspath(...))` でそろえて比べる。`code_version` は比べない。つなぐのは `127.0.0.1` だけ。
- **検索と保存**: フックと `--search` は普段の `POST /search` の本文を、フックと `--buffer` は普段の `POST /buffer` の本文を、つなぎ先に送る。保存には、この製品の `agent_name`、フックの `session_id` と `turn_id`、このフォルダの `local_id` を付ける。`owner_id` は送らず、つなぎ先の持ち主を使わせる。結果はつなぎ先の順位付けと設定で決まり、このフォルダの検索の設定は使わない。
- **プロジェクト**: フックにプロジェクトのフォルダがあるときは、保存で `project` も送る。値は、そのフォルダの Git の最上位のフォルダ名(`git rev-parse --show-toplevel`、2 秒まで)、Git のリポジトリの中でなければそのフォルダ自身の名前。プロジェクトのフォルダがないときは送らない。Pro のつなぎ先は記録し、Free のつなぎ先は使わない。このフォルダの DB には記録しない。
- **このフォルダの DB には何も入れない**: つなぐ形では、保存をこのフォルダの DB に書かない。フックはこのフォルダのサーバーを起動しない。`audit.log` は普段どおりこのフォルダに書く(§5.1)。
- **つなぎ先が使えないとき**(応答がない、エラー、`root` が違う): 検索も保存もせず、このフォルダの DB にも書かない。知らせ `shared_server_unavailable`(「The N3MC server set in connect_server_port/connect_server_root (<root>, port <port>) is not answering or belongs to another folder. This turn was neither searched nor saved; it is kept only in audit.log.」)を出し、理由を 1 行 stderr に出し、検索の結果の代わりに `# Recalled Memory Context\n\n_(memory search unavailable: the connected N3MC server is not available)_\n` を出す。そのターンの文は `audit.log` に残る。
- **つなぎ先を管理しない**: つなぎ先を起動・停止・再起動・置き換えしない。`/shutdown`・`/repair`・`/reembed` も送らない。`--repair`・`--reembed` は、このフォルダの DB だけを扱うので、つなぐ形では `This command works on this folder's own memory; it is not available while connect_server_port and connect_server_root are set.` を stderr に出して終了 1 にする。`--list`・`--show-turn`・`--recall-thread` は、このフォルダの DB を読むまま。共有している記録を読む・管理するときは、つなぎ先の製品のコマンドを、そのデータフォルダを指定して使う。
- **自動では写さない**: このフォルダとつなぎ先のあいだで、記録を写したり移したりしない。前の記録を移すときは、受け取る側の製品の取り込みや移行のコマンドを使う(Free 自身にはない。受け取る側がどの ID を残すかを確かめる)。
- **バックアップ**: つなぎ先はつなぎ先の手順で、このフォルダの `audit.log` は別に取る。

#### 知らせ（`_notify`）

人が何かをする必要がある知らせ（`stale_server`、`port_conflict`、`connection_incomplete`、`shared_server_unavailable`、`server_start_failed`、`config_unreadable`、`config_type`、`db_corrupt`、`embed_model_mismatch`、`save_failed`、`behavior_md_edited:<hash>`）は `_notify(key, message)` で出す:

1. stderr に出す。
2. `audit.log` に `{"ts", "hook": "notice", "key", "message"}` を記録する（同じ key・同じ文面は 1 回だけ）。
3. `.memory/notices.json` に残し、検索結果の先頭（検索結果では `Search query:` の行の直後、それ以外の出力では見出し `# Recalled Memory Context` の直後）に **1 日 1 回**（前回出してから 24 時間たったら） `> ⚠️ N3MC notice: <message>` として出す（`_take_notices`）。
4. 原因がなくなったら `_clear_notice(key)` で消す。
5. `notices.json` は `config.json` と同じく（§3.5）アトミックに書く（同じフォルダの一時ファイル + `os.replace`）。読んで直して書く一連の処理（`_notify`、`_clear_notice`、`_take_notices`）は、ロックファイル `notices.json.lock` を持って行う。ロックは排他作成（`os.O_CREAT | os.O_EXCL`）で作り、20 ms ごとに最長 2 秒まで試し（取れなければ、フックを止めないようロックなしで書く）、終わったら消す。10 秒より古いロックは、止められたプロセスの残りなので消す。ロックがないと、2 つのフックが同時に知らせを書いたとき、片方だけが残り、もう片方は表示されない。

テストでは `NOTICES_FILE` と `AUDIT_LOG` を必ず一時フォルダに向けること（本物の `~/.n3mc` に書かない）。
- **応答目標**: 0.7s 前後（埋め込み生成 + DB検索の合計）。ハードウェア・OS・モデルキャッシュ状態に依存するため、達成目標として扱い厳密な要件とはしない。
- **初回起動**: モデルのプリロードを uvicorn 起動前に実行するため、初回に限らず、サーバーの起動には毎回時間がかかる。モデルがキャッシュ済みでも、サーバーを起動する必要があるフックは、モデルの読み込みのために数十秒待つ（そのあとの呼び出しは 1 秒ほど）。モデルがまだキャッシュにないときは、ダウンロードに 2〜10 分かかる。フックは最大 60 秒待ち、そのあとはサーバーなしで進める（上の「PID ファイルの扱い」）。これは仕様上の許容動作であり、その待ちはフックの `"timeout": 120`（§4「フックの制限時間」）に収まる。

### SQLite 剛性設定
接続時に以下を強制実行せよ:
```sql
PRAGMA synchronous = FULL;
PRAGMA journal_mode = WAL;
PRAGMA wal_autocheckpoint = 1000;
```

- `PRAGMA wal_autocheckpoint = 1000;` — WAL ファイルが 1000 ページ（約 4MB）を超えたら自動的にチェックポイント。長期稼働で WAL が肥大化することを防止。

### 即時物理保存（変更・最適化禁止）
`--buffer` または API経由の保存時、その瞬間に INSERT および COMMIT を完遂せよ。

**以下を絶対に行ってはならない（速度向上を理由とする場合も含む）:**
- 書き込みのバッファリング（`write_buffer`、`batch_insert`、遅延COMMIT等）
- 非同期書き込み（`asyncio`、スレッドキュー、バックグラウンドタスク等）
- トランザクションの一括化（複数INSERTを1トランザクションにまとめる処理）

> **補足: 即時物理保存の設計背景**
> すぐにコミットせずメモリ上に保持（バッファリング）した記録は、遅らせた書き込みの前にプロセスが強制終了されると消失する。保存の瞬間にコミットすれば、保存直後に強制終了されても何も失われない。速度よりDurabilityを最優先とする。これはパフォーマンス上の選択ではなく、設計上の不変条件である。

### 識別子

- **Owner ID**: 初回起動時に UUIDv4 を生成し `config.json` に保存。全レコードに刻印せよ。N3MC インスタンス間でデータをマージする際にデータ出所を保持するために使用する。
- **Local ID**: 初回起動時または `config.json` に未設定の場合、UUIDv4 を生成し固定保存する。N3MCインストール（またはエージェント）の識別子。全レコードに刻印せよ。マルチエージェント時は `/buffer` API の `local_id` パラメータでエージェント固有の UUIDv4 を指定可能（省略時は config.json の値を使用）。
  - **ユースケース**: 複数の Claude Code インスタンス（マシンやインストールごとに固有の `local_id`）、同一 N3MC DB を共有する異なるエージェント（Claude Code + CordX 等が各自のインスタンスで動作し固有の `local_id` を持つ）、エージェント種別やプロジェクト環境ごとの記憶分離。
  - **注意**: Free 版では `local_id` はレコードに記録されるが、ランキングには使用されない。同一環境の記憶を優先する `B_local` バイアス乗数は Pro 機能。
- **Session ID**: 1 つのタスク／プロジェクト／会話に属する記憶をまとめるためのグルーピングキー。**解決順**: (1) `/buffer`・`/search` API 呼び出しでの明示的な `session_id` 引数（最優先 — 既にセッションを管理しているホストが使う。例：n3memory-lite はタスク番号を割り当てる、Ollama 風のチャット切替 UI はチャット ID を渡せる）; (2) `N3MC_SESSION_ID` 環境変数（CLI の `--buffer` / `--search` は、呼び出したプロセスにこの値があれば (1) の `session_id` として送る。常駐サーバーはふつうフックが起動するので、サーバー自身の環境には利用者が CLI 側で設定した値がない。送らないと、利用者の値は効かない）; (3) サーバー起動時に生成するプロセス単位の UUIDv4（ホスト由来のセッション ID を取得できない Claude Code 等のフォールバック）。全レコードに刻印するが、**`config.json` には永続化しない** — `session_id` は永続的なインストールではなく、一時的なタスク／プロジェクトを識別するためのもの。`b_session` ランキングバイアス（一致 1.0／不一致 0.6）を駆動し、現在のタスクの記憶を無関係な過去セッションより上位に浮上させる。

`config.json` の完全スキーマ（未設定項目は以下の規定値で自動初期化せよ）:

```json
{
  "owner_id":             "<UUIDv4 自動生成>",
  "local_id":             "<UUIDv4 自動生成>",
  "bind_host":            "127.0.0.1",
  "server_port":          18520,
  "connect_server_port":  null,
  "connect_server_root":  null,
  "embed_model":          "intfloat/multilingual-e5-base",
  "half_life_days":       90,
  "bm25_min_threshold":   0.1,
  "search_result_limit":  20,
  "min_score":            0.2,
  "search_query_max_chars": 2000,
  "vector_min_cos":       0.85,
  "relative_min_score_ratio": 0.6,
  "min_results":          3,
  "pair_top_n":           3,
  "pair_max_chars":       3000,
  "version_order_enabled": true,
  "version_sim_threshold": 0.98,
  "version_min_chars":    100,
  "reply_sim_rerank_enabled": false,
  "reply_sim_alpha":      0.3,
  "reply_sim_floor":      0.80,
  "reply_sim_span":       0.15,
  "weak_related_bonus":   0.025,
  "pair_dedupe_enabled":  true,
  "context_max_chars":    9500
}
```

- `bind_host`: サーバーが待ち受けるアドレス。既定の `127.0.0.1` のまま使う（§3「常駐型 FastAPI サーバー」）。
- `search_result_limit`: `--search` が返す最大件数（1〜1365。§3.5「許される値」）。
- `min_score`: `--search` の結果から、`filter_score`（`time_decay` と `b_session` を掛けないスコア。§3「ランキング計算式」）がこの値未満のものを除外する（規定値 `0.2`）。`0.0` で無効化。
- `search_query_max_chars`: 検索クエリから使用する最大文字数（規定値 `2000`）。embedding モデル（512トークン）は約2,000文字以上を意味的に処理できません。増加させるとFTSクエリが遅くなる場合があります。
- `vector_min_cos`: ベクトル検索の候補にする cos 類似度の下限（規定値 `0.85`）。multilingual-e5 は無関係な記録どうしでも 0.80〜0.85 になるため、これ未満の候補を捨てる。**0.85 は `multilingual-e5-base` で測った値。** ほかの埋め込みモデルでは測り直すこと。目安は 0.80〜0.88（下げると拾いやすくなるが関係の薄い記録も混ざり、上げると差し込みは短くなるが関係のある記録も落ちやすい）。
- `relative_min_score_ratio`: `filter_score` が、最も高い `filter_score` のこの倍率未満の結果を捨てる（規定値 `0.6`、§5「検索結果の絞り込みと並べ替え」）。`0.0` で無効化。
- `min_results`: 下限を通った結果がこの件数に満たないとき、足りない分を**弱い候補**（下限で落ちた候補）で補い、別の見出しの下に出す（規定値 `3`、§5「検索結果の絞り込みと並べ替え」の手順 7）。`0` で補充しない。
- `pair_top_n` / `pair_max_chars`: Q-A の往復を差し込むのは上位 `pair_top_n` 件の往復だけ、合計 `pair_max_chars` 字まで（§5「Q-A ペアリング契約」）。
- `version_order_enabled` / `version_sim_threshold` / `version_min_chars`: 同じ内容の新しい版を上に並べる処理（§5）。`0.98` も `multilingual-e5-base` で測った値。
- `reply_sim_rerank_enabled` / `reply_sim_alpha` / `reply_sim_floor` / `reply_sim_span`: 返答との近さで並べ直す処理（§5「検索結果の絞り込みと並べ方」の 2b）。既定は off。`0.80` と `0.15` は `multilingual-e5-base` で測った値で、埋め込みのモデルを替えるとコサインの分布が変わるので、測り直す。
- `weak_related_bonus`: 弱い候補を補うときの関連語の加点の重み（規定値 `0.025`、§5「検索結果の絞り込みと並べ替え」の手順 7）。`0` で加点しない。
- `pair_dedupe_enabled`: Top matches に出した分割を、Q-A の往復でもう一度出さない（§5「Q-A ペアリング契約」5）。
- `context_max_chars`: UserPromptSubmit フックが出す `# Recalled Memory Context` の塊の大きさの上限（規定値 `9500`。許される値は 2000〜10000）。Claude Code は 10,000 文字を超えるフックの出力をファイルに移し、Claude の文脈には先頭 2,000 文字の抜粋だけを残すので、超えた塊の検索結果は Claude に届かない。手動の `--search` には上限をかけない（§5「文脈の大きさの上限」）。
- v1.3.x の `dedup_threshold` と `context_char_limit` は**廃止**。既存の `config.json` に残っていても読まれない（消さなくてよい）。
- 値は引用符を付けずに書く（`"vector_min_cos": 0.83`）。型が違う値や許される範囲外の値は無視される（§3.5「許される値」）。
- `config.json` を書き換えると `code_version` が変わり、次のコマンドでサーバーが自動で起動し直して新しい値が効く。
- KNN の取得件数（K値）・`--repair` のバッチサイズ等の内部処理パラメータは実装者の判断に委ねる。ただし K 値は、許される `search_result_limit` のどの値でも、sqlite-vec の上限 4,096 以下にする（既定は `3 × search_result_limit`。§3.5「許される値」）。

> **複数アカウント運用時の注意**: 1台の PC で複数の Claude Code アカウントを運用し、同じ N3MC サーバー（同じ `server_port`・同じ DB パス）に接続する場合、各アカウントの `config.json` は個別に自動生成されるため `owner_id` / `local_id` が異なる。Free 版ではランキングに影響しないが、Pro 版にアップグレードすると他アカウントの記憶に `B_local=0.8` の減衰が適用される。全アカウントの記憶を同等に扱いたい場合は、1つ目のアカウントの `config.json` を他のアカウントにコピーして `owner_id` / `local_id` を統一すること。

> **チーム共有: 非対応。** CLI は常に `127.0.0.1:<server_port>` に接続する（リモートのサーバーアドレスを指定する設定はない）。サーバーには認証も暗号化もなく、`Host` ヘッダーがローカルでないリクエストと、`Origin` ヘッダー付きのリクエストは拒否する（§3「常駐型 FastAPI サーバー」）。`bind_host` は既定のままにすること。チームで 1 つの記憶 DB を共有するには別の設計が必要になる。

> **DB 変更（応用）**: 現仕様は SQLite + sqlite-vec を前提としているが、チーム規模が大きい場合は PostgreSQL + pgvector への移行も技術的に可能である。スキーマ互換性・接続プール・マイグレーション手順については Claude Code に相談すること。

- **主キー**: UUIDv7（時系列ソート可能。DB挿入時に生成）。外部ライブラリ `uuid7`（PyPI）を使用せよ。インポートは `from uuid_extensions import uuid7` で、ID は `str(uuid7())` とする（配布名は `uuid7` だがモジュール名は `uuid_extensions` なので、`import uuid7` は `ModuleNotFoundError` になる）。

### ランキング式

```
Final Score = (cos_sim × 0.7 + keyword_relevance × 0.3) × time_decay × b_session
```

**関数の名前（`core/processor.py`）**: 式と検索の部品は次の関数にする。§7 のテストは、この名前と引数で呼ぶ:

| 関数 | 返すもの |
|---|---|
| `cosine_sim_from_l2(l2_distance)` | `cos_sim`（下記） |
| `compute_time_decay(ts, half_life_days, now=None)` | `time_decay`（下記）。`ts` は記録の `timestamp`（ISO 8601。タイムゾーンがなければ UTC として読む）。`now` の既定は今の UTC の時刻。読めない `ts` では `1.0` |
| `keyword_relevance(bm25, max_abs, threshold, small_db=False)` | `keyword_relevance`（下記）。`bm25` は `bm25()` の生の値、`max_abs` はその表の結果の `-bm25` の最大値、`threshold` は `bm25_min_threshold`、`small_db` は `memories` が 2 行以下の間 true（下の例外） |
| `b_session(record_session, current_session)` | 両方が等しく、`current_session` が `None` でなければ `1.0`、それ以外は `0.6` |
| `combined_score(cos_sim, keyword_relevance, time_decay, b_session)` | 組 `(score, filter_score)`（下の表「`time_decay` と `b_session` は並べるためのもので、絞り込みには使わない」） |
| `hybrid_search(conn, query, cfg, session_id=None, since=None, until=None)` | §5「検索結果の絞り込みと並べ替え」の検索全体。§4.5「レスポンス形式」の `{"results", "pairs", "pairs_omitted"}` を返す。空のクエリでは空の値 |
| `render_memory_context(query, data, notices=None, dedupe_pairs=False, max_chars=None)` | その `data` から作った `# Recalled Memory Context` の文（§5）。`notices`（メッセージのリスト）を先頭に出す。`dedupe_pairs` は §5「Q-A ペアリング契約」5。フックの検索は `pair_dedupe_enabled` の値を渡す |
| `render_placeholder(text, notices=None)` | 結果のないときの出力: 見出し `# Recalled Memory Context`、空行、知らせ、そして `text` の行（たとえば `_(memory search unavailable: …)_`） |

**cos_sim（数学的正当性）**:

$$cos\_sim = \max(0,\ 1.0 - \frac{L2\_distance^2}{2})$$

- ベクトルがL2正規化済みのとき `L2_distance² = 2(1 - cosθ)` が成立し、上式は `cosθ` と等価。
- 負値（逆方向ベクトル）はランキングを破綻させるため `max(0, ...)` でクランプする。
- **前提**: `normalize_embeddings=True` を適用していない場合、この式は無効となる。

**keyword_relevance（FTS5 BM25の正規化）**:

SQLite FTS5 の `bm25()` は負値（より負 ＝ より関連度高）を返す。以下の手順で `[0.0, 1.0]` に正規化せよ：

1. 生スコアの絶対値が `bm25_min_threshold`（`config.json` の値、規定値 `0.1`）未満（ほぼ無関連）の場合は `keyword_relevance = 0.0` とする。
2. それ以外は結果セット内の最大絶対値で正規化する:

$$keyword\_relevance = \frac{-bm25\_score}{\max(1.0,\ \max_{results}(-bm25\_score))}$$

検索結果が0件の場合は `keyword_relevance = 0.0` とする。

**例外: 記録が 2 件以下の DB**: FTS5 は記録が 1〜2 件だと IDF を約 `1e-6` に丸めるため、本物の一致でも生スコアが約 `-2e-6` になり、手順 1 で 0 になってキーワードの一致が消える（埋め込みを使えないと検索結果が 0 件になる）。`memories` が 2 件以下のときだけ、手順 1 を行わず、`keyword_relevance = -bm25_score ÷ 最大の(-bm25_score)`（最良の一致が 1.0）とする。3 件以上の DB では上の式のまま。

キーワード検索は 2 つの FTS5 の表（trigram と、下の CJK バイグラム）で行う。bm25 は**表ごとに、その表の**最大値で割る。両方で当たった記録は、高いほうの `keyword_relevance` を使う。

**FTS5 テーブル定義**: FTS5 仮想テーブルは必ず `tokenize='trigram'` を指定して作成せよ。**スタンドアロン形式（`content=` 句なし）の FTS5 を使うこと** — external-content 形式（`content='memories', content_rowid='rowid'`）は使ってはならない。external-content FTS5 は `delete_memory` および `--repair` のマイグレーションループで必要となる `DELETE FROM memories_fts WHERE rowid = ?` の自然な構文をサポートせず、代わりに `INSERT INTO memories_fts(memories_fts, rowid, content) VALUES('delete', ?, ?)` という特殊構文が必要。これを誤ると FTS インデックスが破損する（"database disk image is malformed" エラー）。スタンドアロン形式は `memories.rowid` と整合する rowid を持つプライベートな FTS シャドウを保持し、こちらが手動で揃える: `INSERT INTO memories(...)` の後 `cursor.lastrowid` を取得し、`INSERT INTO memories_fts(rowid, content) VALUES (?, ?)` に渡す。

```sql
-- memories テーブル（UUIDv7 が主キー、rowid は SQLite が暗黙で管理）
CREATE TABLE memories (
    id        TEXT PRIMARY KEY,  -- UUIDv7
    content   TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    owner_id  TEXT NOT NULL,
    local_id  TEXT,             -- N3MCインストール識別子（config.json より。マルチエージェント時はAPI経由で上書き可）
    agent_name  TEXT,             -- レコードを書いたAIエージェントの識別子（例：`"claude-code"`）。v1.1以前または指定なしの場合は NULL
    session_id  TEXT,             -- 会話／タスクのグルーピングキー（§3「識別子」）。b_session を駆動する
    turn_id     TEXT              -- 1 ターンの [user] 行と [claude] 行が共有する Q-A 往復のキー（§5「Q-A ペアリング契約」）
    -- SQLite は全テーブルに暗黙の INTEGER rowid を自動付与する
);
CREATE INDEX IF NOT EXISTS idx_memories_turn_id ON memories(turn_id);

-- FTS5 スタンドアロン — memories.rowid との整合は手動維持（trigram: 日本語対応の部分文字列マッチング）
CREATE VIRTUAL TABLE memories_fts USING fts5(
    content,
    tokenize='trigram'
);

-- CJK バイグラムの索引: bigram_text(fts_index_text(content)) を入れる。rowid は memories と同じ
CREATE VIRTUAL TABLE memories_fts_bi USING fts5(
    content,
    tokenize='unicode61'
);

-- sqlite-vec による KNN ベクトル検索（rowid で memories テーブルと紐付け）
CREATE VIRTUAL TABLE memories_vec USING vec0(
    embedding float[768]
);
-- INSERT 時: INSERT INTO memories_vec(rowid, embedding) VALUES (memories.rowid, serialize_vector(vec))
-- DELETE 時: DELETE FROM memories_fts WHERE rowid = <rowid>; DELETE FROM memories_fts_bi WHERE rowid = <rowid>; DELETE FROM memories_vec WHERE rowid = <rowid>;
-- ⚠️ memories を削除する際は、必ず memories_fts・memories_fts_bi・memories_vec も同一トランザクションで削除すること。
--    孤立レコードが残ると検索結果が壊れる。
```

**スキーママイグレーション（`migrate_schema`）**: 起動時に `PRAGMA table_info(memories)` を確認し、不足カラムを冪等に追加する:

```sql
ALTER TABLE memories ADD COLUMN local_id  TEXT;
ALTER TABLE memories ADD COLUMN agent_name  TEXT;
ALTER TABLE memories ADD COLUMN session_id  TEXT;
ALTER TABLE memories ADD COLUMN turn_id  TEXT;
CREATE INDEX IF NOT EXISTS idx_memories_turn_id ON memories(turn_id);  -- turn_id ができたあとで
```

`agent_name TEXT` — レコードを書いたAIエージェントの識別子（例：`"claude-code"`）。v1.1以前または指定なしの場合は `NULL`。

また、`migrate_schema()` は既存の `memories_fts` テーブルが `tokenize='porter unicode61'` で作成されている場合を検出し、`tokenize='trigram'` で自動的に再作成して全レコードを再インデックスする。この一度きりのマイグレーションにより、既存データベースも日本語検索精度の向上恩恵を受けられる。

> **補足: FTS5 トークナイザーの選定理由**
> `trigram` は日本語テキストに最適化された部分文字列マッチングのために採用している。日本語は単語間にスペースを持たないため、`porter unicode61` のような単語境界ベースのトークナイザーでは文全体が1トークンとして扱われ、FTS が実質的に無効化される。`trigram` は3文字単位の部分文字列インデックスを生成するため、形態素解析なしで日本語のキーワード検索が可能になる。英語のように空白で区切る言語でも動く。Free 版は PyPI でどこの国でも使われるため、既定はどの言語でも動くものにする（英語の語形変化 "running" → "run" はまとめないが、ベクトル検索で補える）。最終的なトークナイザーは、利用者が自分の言語・環境に合わせて直す（例: 英語中心なら `porter unicode61`、日本語の精度を上げるなら形態素解析）。README にもそう案内している。

**FTS5 制約**: `trigram` トークナイザーは **3 文字**単位（バイトではなく文字）でインデックスを作る。3 文字未満の語 — `AI`、`東京`、`龍馬` — は決して一致しない（FTS5 はその語に対して 0 行を返す）。そのため `_build_fts_query` は 3 文字未満の語を捨てる。語が 1 つも残らなければ trigram の検索を飛ばす（下のバイグラムの索引の検索は行う）。（単位を「3 バイト」として数えると、`東京` のような 2 文字の日本語の語が確認を通り、常に 0 行を返してしまう。）

**FTS 句読点除去（挿入側・検索側の両方で必須）**: 単語に隣接する句読点がトークナイゼーションの不一致を起こす可能性がある。**FTS5 への INSERT 時**および **FTS MATCH クエリ時**の両方で、同一の句読点除去関数を適用せよ:

```python
_FTS_PUNCT_RE = re.compile(r'[「」『』【】（）()\[\]{}<>〈〉《》・、。,.!！?？;；:：\-―─…\'\"\u201c\u201d\u2018\u2019]')

def strip_fts_punctuation(text: str) -> str:
    cleaned = _FTS_PUNCT_RE.sub('', text)
    return re.sub(r'\s+', ' ', cleaned).strip()

# N3MC's own role prefix (once, at the start) and the `[code omitted]` placeholder are not words of the record
_FTS_ROLE_PREFIX_RE = re.compile(r'^\[(?:user|claude)(?: \d+/\d+)?\] ?')

def fts_index_text(content: str) -> str:
    return _FTS_ROLE_PREFIX_RE.sub('', content, count=1).replace('[code omitted]', ' ')

# INSERT 時: memories テーブルには原文、FTS には接頭辞と [code omitted] を除き、句読点を除いたテキストを登録
INSERT INTO memories_fts(rowid, content) VALUES (?, strip_fts_punctuation(fts_index_text(content)))

# MATCH 時: 制御文字と句読点を空白に → 空白で分割。CJK を含む
# 4 文字以上の語は 3 文字ずつ重ねて分け、ひらがなだけの 3 文字は捨てる。ほかの
# 3 文字以上の語はそのまま。3 文字未満の語は捨てる。重複を除き、最大 40 語、
# 各語を "..." で囲み（" は "" にする）、OR でつなぐ。
_FTS_MAX_TERMS = 40  # 大量テキスト入力時の FTS5 フリーズを防止
_FTS_CTRL_RE = re.compile(r'[\x00-\x1f\x7f]')
_CJK_CHAR_RE = re.compile(r'[々-〇぀-ヿ㐀-鿿豈-﫿가-힯]')
_HIRAGANA_ONLY_RE = re.compile(r'^[぀-ゟー]+$')

def _build_fts_query(query: str) -> str:
    terms, seen = [], set()
    for word in _FTS_PUNCT_RE.sub(' ', _FTS_CTRL_RE.sub(' ', query or '')).split():
        if len(word) > 3 and _CJK_CHAR_RE.search(word):
            grams = [word[i:i + 3] for i in range(len(word) - 2)]
            grams = [g for g in grams if not _HIRAGANA_ONLY_RE.match(g)]
        elif len(word) >= 3:
            grams = [word]
        else:
            grams = []
        for g in grams:
            if g not in seen:
                seen.add(g)
                terms.append(g)
    terms = terms[:_FTS_MAX_TERMS]
    if not terms:
        return ""                                  # → trigram の検索を飛ばす
    return " OR ".join('"' + t.replace('"', '""') + '"' for t in terms)
```

- **INSERT 側は語をつなげたままにする**（`strip_fts_punctuation` は句読点を取り除く）ので、下の検索側の決まりのために FTS の登録し直しやマイグレーションマーカーは要らない。句読点を空白にするのは検索側だけ。例: 保存された `架空の惑星「アルファ9」の気温設定` は `架空の惑星アルファ9の気温設定` としてインデックスされる。クエリ `「アルファ9」の気温は？` は語 `アルフ`、`ルファ`、`ファ9`、`の気温`、`気温は`（OR）になる。
- **N3MC が書いた語は索引に入れない**: FTS の 2 つの表に入れる文は、どの道でも（`insert_memory`、`/repair` の再挿入と一回限りの処理）`fts_index_text(content)` から作る。先頭の役割の接頭辞（`^\[(?:user|claude)(?: \d+/\d+)?\] ?` に 1 回だけ当たる部分）を除き、`[code omitted]` をすべて空白にする。記録の content にはこれらが入ったまま保存されるので、除かないと、すべての返答の行が `claude` の語を、すべての質問の行が `user` の語を、コードブロックを置き換えた行が `code` と `omitted` の語を持つ。質問にこれらの語があると（`Claude Code の設定`）、本文に関係のない行がキーワードで一致する。ユーザーが入力した角括弧（`[Alpha-9]`、文の途中の `[claude]`）は本文なので残す。
- **OR にする理由**: 引用符で囲んだ語を AND（FTS5 の暗黙の演算子）でつながない。フックはユーザーのメッセージ全体をクエリにするので、AND では `what is the quick fox doing in my DB` のような文は、`quick` と `fox` を含む記録があっても 0 行を返し、空白のない日本語の文は 1 つの長い語になって、その文そのものを含む記録にしか一致しない。そのため自動検索ではスコアのキーワード部分（30 %）がほとんど常に 0 になる。OR なら、どれか 1 つの語を含む記録が一致し、FTS5 の `bm25()` が、より多く・より珍しい語を含む記録を上位にする。3 文字未満の語は trigram では決して一致しないので捨てる。
- **CJK の語を 3 文字ずつに分ける理由**: 分けないと、句読点のない日本語の文が 1 つの語になり、その文そのものを含む記録にしか一致しない。N3MC-Pro の本物の DB（最近の質問 200 件）で、分けないとき FTS が何か 1 件でも当たる質問は 33% だった。3 文字ずつに分けて OR でつなぐと 97% になり、共通する 3 文字が多く・珍しい記録を `bm25()` が上にする。ひらがなだけの 3 文字（`してく`、`ください`）はほとんどの記録に出るので捨てる。空白で区切る言語（英語）の質問は、語の OR になる。

**CJK 文字**: `_CJK_CHAR_RE` は `々` `〆` `〇`（U+3005〜U+3007）も含め、`佐々木`・`時々` が 1 つの連なりのままになる。決まりの版は `"3"` で、`"2"` の印がある DB は、下記のとおり `/repair` が作り直す。

**CJK バイグラムの索引（`memories_fts_bi`）**: trigram の索引は 2 文字の語（`記憶`、`設定`、`PR`）を探せない。2 つ目のスタンドアロン FTS5 の表（`tokenize='unicode61'`）に `bigram_text(fts_index_text(content))` を入れる。`strip_fts_punctuation` のあと、CJK の続き（`_CJK_CHAR_RE` の文字の続き）は 2 文字ずつ重ねて分け、それ以外はそのまま（`N3MCの設定` → `N3MC の設 設定`）。

- `insert_memory` が両方の表に書く。**消す道すべて**で、両方の表から消す（上の DELETE）。
- 質問の側（`build_bigram_query`）は、質問のバイグラムの語を引用符で囲んで OR でつなぐ。ひらがなだけの語は、ほかの語が残るなら捨てる。CJK でない 1 文字の語は捨てる。
- `hybrid_search` は、いつも両方の表（`search_fts` と `search_fts_bigram`）を探し、「keyword_relevance」に書いたとおりに合わせる。バイグラムの検索が失敗したら、trigram の結果だけで続ける。
- 表ができる前に保存された記録は、`--repair` が一度だけ索引する（`meta` 表のキー `fts_bigram`、§3.5。`max_records` の枠をほかの手順と分け合い、すべての行を索引したときにだけ印を書く）。
- **索引の文の決まりが変わったら、`/repair` が一度だけ作り直す**: `fts_index_text` の決まりの版を定数 `FTS_TEXT_RULES = "3"` に持つ。`meta` のキー `fts_text_rules` がこれと違う（ないときも含む）とき、`/repair` は、すべての行を `rowid` の順に 200 行ずつ読み、`memories_fts` と `memories_fts_bi` のその rowid の行を消して、今の決まりの文で入れ直す（行がなかった表にも入れる）。進み方は FTS 句読点クリーニングと同じ（§3.5「マイグレーションのバッチ処理」。キーセット方式、位置は `meta` のキー `fts_text_cursor`、`max_records` に従う）。最後まで読んだら `fts_text_rules` を書き、`fts_text_cursor` を消す。新しい DB でも、最初の `/repair` が `fts_text_rules` を書く。作り直さないと、古い行は `[claude]` などの語を持ち続ける。
- 理由（N3MC-Pro で測定、ラベル付きの質問 138 問）: バイグラムの索引を外すと MRR が 0.046 下がった（95% 区間 −0.089〜−0.007）。

> **⚠️ 語の引用符囲みは必須**: 句読点除去のあとも `\ / # = @ * $ % + ^ ~ |` などの ASCII 記号や、単独の `AND` / `OR` / `NOT` / `NEAR` が残る。これをそのまま `MATCH` に渡すと FTS5 の文法エラー（`fts5: syntax error near "\"` 等）になり、`/search` が HTTP 500 を返して記憶の差し込みが「memory search unavailable」になる（実測で質問の約 12% で発生）。各語を FTS5 の文字列として `"..."` で囲めば、記号も演算子も文字どおりに照合される。（引用符で囲んだ語は `OR` でつなぐ。語の間に書く `OR` は引用符の外にあるので演算子になり、語の中にあるユーザーの `OR` は文字どおりのまま。）
>
> **例外時も検索を続ける**: `hybrid_search` は `search_fts` の例外を捕まえ、キーワードの結果なし（ベクトル検索だけ）で続行する。FTS の失敗で検索全体を失敗させてはならない。

`--repair` 実行時に、既存 FTS レコードのうち句読点付きで登録されたものを検出し、句読点除去済みテキストで再登録せよ。この FTS クリーニングは**一度きりのマイグレーション**として実行し、完了後に `meta` 表のキー `fts_punct_cleaned` を書け（§3.5「索引の情報」）。キーが存在する場合はスキップし、毎セッション開始時の全件スキャンを回避すること。

**FTSのみヒットした場合のスコア**: ベクトル検索にはヒットせず FTS のみにヒットしたレコードは、`cos_sim = 0.0` として統合スコアを計算し、結果に含めよ。最終スコアは最大でも `0.3 × time_decay × b_session` だが、ランキング対象から除外してはならない。`min_score`（0.2）と相対足切りは `filter_score`（`time_decay` と `b_session` を**掛けない**スコア、下記）で判定するので、キーワードのみのヒット（`filter_score` は最大 0.3）は、`keyword_relevance` が 0.67 以上なら、どれほど古くても、どのセッションの記録でも残る。

**ベクトル検索の owner_id フィルタ**: `search_vector` は単一ユーザー前提のシステムであるため、`owner_id` によるフィルタリングを行わない。KNN 検索は全レコードを対象とする（これは仕様上の設計判断であり、複数ユーザー対応時は要改修）。

**絞り込み付きのベクトル検索（`--since` / `--until`）**: vec0 の KNN（`k = ?`）は全体から近い k 件を先に選ぶため、そのあとで時間範囲を絞ると、範囲内の記録がほとんど残らない。絞り込みがあるときは、**絞り込んだ rowid だけを対象に KNN を行う**こと。2 段階で行う:

```sql
-- 1) memories_vec で rowid と距離を得る
SELECT rowid, distance FROM memories_vec
 WHERE embedding MATCH :vec AND k = :k
   AND rowid IN (SELECT rowid FROM memories WHERE timestamp >= :since AND timestamp <= :until)
-- 2) その rowid で memories を引く
```

- `rowid IN (サブクエリ)` 付きの KNN は sqlite-vec v0.1.7 で確認済み。これが `sqlite3.OperationalError` になった場合（古い sqlite-vec 等）は、絞り込んだ行を `vec_distance_l2(embedding, :vec)` で全件計算して距離順に並べる方法（`_search_vector_exact`）に切り替える。
- 絞り込みがないときは従来どおり `search_vector`（全体の KNN）を使う。

**time_decay（半減期 `half_life_days` 日）**:

$$time\_decay = 2^{-\frac{days\_elapsed}{half\_life\_days}}$$

`days_elapsed` はレコード作成日時からの経過日数（浮動小数点）。`half_life_days` は `config.json` の値を使用する（規定値 90）。

`time_decay` は**並び順にだけ使う**。`score` には入るが `filter_score` には入らない。古い記録は、同じ関連度の新しい記録より下に並ぶが、古いことを理由に落ちることはない（下の表）。

**バイアス係数（Free 版）**:

| バイアス | 条件 | 係数（固定値） |
| :--- | :--- | :---: |
| **$b_{session}$** | 現在の `session_id` と一致 | **1.0** |
| | 不一致または NULL | **0.6** |

- `b_session` は Free 版で**唯一の**バイアス乗数。同一タスク／プロジェクト／会話に属する記憶をまとめて浮上させ、無関係な過去セッションの記憶を後ろに下げる。`0.6` という強めの不一致ペナルティにより、類似度・新鮮度に次ぐ Free 版の主要ランキングシグナルとして機能する。
- バイアス係数は設定ファイルによる変更不可（固定値）。
- `b_session` は、ベクトルと FTS の候補をまとめるのと同じループの中で Python で計算する（2 つの結果は Python でまとめるので、SQL の式にしても役に立たない）。

**`time_decay` と `b_session` は並べるためのもので、絞り込みには使わない**: 各候補は 2 つの値を持つ:

| 値 | 式 | 使い道 |
|---|---|---|
| `score` | `filter_score × time_decay × b_session` = `(cos_sim × 0.7 + keyword_relevance × 0.3) × time_decay × b_session` | 結果の並び順（と表示する `score=`） |
| `filter_score` | `cos_sim × 0.7 + keyword_relevance × 0.3`（`time_decay` も `b_session` も掛けない） | `min_score` と相対足切り（§5「検索結果の絞り込みと並べ替え」の手順 2 と 4）、弱い候補の並び順（手順 7） |

> **⚠️ 理由**: 2 つの下限とも最終スコアと比べると、`b_session`（0.6）と相対足切り（0.6）が掛け合わさる。現在のセッションにベクトルのヒットが 1 件（cos ≥ 0.85、score ≥ 0.6）あるだけで、別セッションの記録が残るには `cos × time_decay ≥` 1 位の cos が必要になる。半減期 90 日では、**約 21 日より古い別セッションの記録は、内容が完全に一致していてもすべて落ちる**（例: 現在のセッションの cos 0.86 の記録は残り、30 日前の別セッションの cos 0.99 の記録は 0.33 になって足切り 0.602 × 0.6 = 0.361 を下回る）。別セッションのキーワードのみのヒット（最大 0.18）は常に `min_score` 0.2 を下回り、手動の `--search` はすべての記録を別セッションとして扱うので、キーワードのみのヒットを一度も出さない。現在のセッションの記録はすでに Claude のコンテキストにある。それ以外をすべて切ってしまうと、セッションをまたぐ記憶の意味がなくなる。

> **⚠️ `time_decay` も `filter_score` に入れない理由**: `filter_score` に `time_decay` を掛けて `min_score`（0.2）と比べると、半減期 90 日では、**DB にその 1 件しかなくても**、cos 0.86 の記録は約 150 日、cos 0.95 の記録は約 180 日で返らなくなる。記録は DB にも `--list` にも残るが、検索では引けない。実モデルでの測定（記録 50 件、質問 26 問）では、すべての記録を 1 年古くすると recall@3 が 23/26 から **0/26** になった。§1 は「一生の資産」としているので、古さで順位は下げてよいが、隠してはならない。`filter_score` から `time_decay` を外すと、1 年古くしたセットでも 23/26 に戻り、件数もノイズも変わらなかった。

- `b_local`（エージェント／インストール粒度の分離）は Free 版では **適用しない** — 全レコードが一致／不一致に関わらず `b_local = 1.0` として扱われる。エージェント／インストール単位で記憶を分離する `B_local` 乗数は **Pro 機能**であり、Pro 版では一致時 `b_local = 1.0`、不一致時 `b_local = 0.8` を適用する。

### Clean CLI
モデルロード警告等を CLI の stdout（Claude のコンテキストになる）に出さないこと。`n3memory.py` 内で FastAPI サーバーを subprocess 起動する際、以下のようにストリームをリダイレクトすること（呼び出し側に依存しない）:

```python
import os, subprocess, sys
log = open(SERVER_LOG, "ab")          # .memory/server.log。1 MB を超えていたら先に切り詰める
kwargs = {}
if os.name == "nt":
    kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
else:
    kwargs["start_new_session"] = True
proc = subprocess.Popen(
    [*python_cmd(), '-m', 'n3memorycore.n3memory', '--run-server'],   # python_cmd(): 下の「安全なインポートパス」
    stderr=log, stdout=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
    cwd=_server_cwd(),   # the data folder (HOME_DIR); a source checkout run in place: that folder
    **kwargs,
)
```

- stderr は `DEVNULL` ではなく `.memory/server.log` に送る。起動に失敗したサーバーが理由を残せるようにするため（§3「サーバーの起動」）。
- 切り離しのフラグにより、サーバーを起動したフックのプロセスが終わってもサーバーは動き続ける。
- `cwd` はデータフォルダ（§3「サーバーの起動」）。フックのフォルダのままにすると、サーバーが動いている間、利用者はそのフォルダを消すことも名前を変えることもできない（Windows）。

- `-m n3memorycore.n3memory` 形式が必須。これによりパッケージの相対インポートが解決される。サーバーを絶対ファイルパスで起動してはならない。
- 呼び出し側（settings.json の hooks 等）でリダイレクトを付与する必要はない。

**安全なインポートパス**: `python -m <モジュール>` は、今のフォルダを `sys.path` の先頭に置く。フックと §4 のコマンドは、利用者が Claude Code で開いているフォルダで動く。下の 2 つの決まりがないと、そのフォルダにある、N3MC が import するモジュールと同じ名前のファイル（たとえば、利用者がクローンしたばかりのリポジトリの中の `shlex.py` や `fastapi.py`）が import され、N3MC の中で動く。

**決まり 1 — 入口のモジュールは、今のフォルダを外す。** パッケージの中で、プログラムの入口になりうるモジュール（`if __name__ == "__main__":` で終わるもの。ここでは `n3memory.py`、`n3mc_hook.py`、`n3mc_stop_hook.py`）は、次のブロックを**最初の文**として持つ。docstring の直後、ほかのどの import よりも前に置く（フックのモジュールでは、UTF-8 のブロックをこのあとに置く）。

```python
import os as _os
import sys as _sys

if __name__ == "__main__":
    # Safe import path. Started as `python -m <package>.<module>`, Python has put the current folder
    # first on sys.path, so a file there named like a module imported below would run inside this
    # program. Drop that entry, unless this package itself lives in the current folder (a source
    # checkout run in place). Nothing else may be imported before this block.
    try:
        _cwd = _os.path.normcase(_os.path.abspath(_os.getcwd()))
        _pkg_parent = _os.path.normcase(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
        if _sys.path and _os.path.normcase(_os.path.abspath(_sys.path[0])) == _cwd and _pkg_parent != _cwd:
            del _sys.path[0]
    except Exception:  # noqa: BLE001
        pass
```

- モジュールがプログラムとして動いたとき（`python -m …`）だけ働く。コンソールスクリプトやテストから import されたときは、何もしない。ライブラリは、自分を import したプログラムの `sys.path` を変えてはならない。
- ブロックが動く時点で、`os` と `sys` は読み込み済みである。import しても、ファイルを読まない。
- パッケージ自身が今のフォルダにあるとき（インストールせずに、ソースのフォルダでそのまま動かすとき）は、外さない。外すと、パッケージが見つからなくなる。

**決まり 2 — 子プロセスは `python_cmd()` で起動する。** `paths.py` に次の関数を置く。

```python
def python_cmd():
    """The command that starts a child Python: [sys.executable], plus -P on Python 3.11 and later so
    that the child does not put the current folder on sys.path (see the safe-path block at the top of
    the entry modules). -P is left out when this package itself lives in the current folder (a source
    checkout run in place), because the child could then not find the package."""
    import sys
    cmd = [sys.executable]
    try:
        cwd = os.path.normcase(os.path.abspath(os.getcwd()))
        pkg_parent = os.path.normcase(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        if sys.version_info >= (3, 11) and pkg_parent != cwd:
            cmd.append("-P")
    except Exception:  # noqa: BLE001
        pass
    return cmd
```

子の Python のプロセス（上のコードのサーバーと、フックのモジュールからの呼び出し）は、すべて `[*python_cmd(), '-m', …]` で起動する。`[sys.executable, '-m', …]` で起動してはならない。`-P`（Python 3.11 から）は、今のフォルダを `sys.path` に足すこと自体をやめさせる。今のフォルダに、このパッケージと同じ名前のフォルダがある場合にも効く。

**この決まりで防げないもの**: 今のフォルダにある、このパッケージ自身と同じ名前（`n3memorycore`）のフォルダやファイル。そのフォルダで `python -m …` と打ってプログラムに入るとき（§4 のコマンドと、`python -m` の形で登録されたフック）は、もう一方のパッケージが import されるので、ブロックに届かない。Python 3.10 では、子プロセスも同じである（`-P` がない）。そのフォルダに置かれた `runpy.py` も動く。コンソールスクリプトから入るか、Python 3.11 以降で `python -P -m …` を使えば、起きない。

**文字コード（UTF-8）**: `n3memorycore/n3memory.py` の `main()` 先頭、**および `n3memorycore/n3mc_hook.py` と `n3memorycore/n3mc_stop_hook.py` のモジュール先頭**（`sys.stdin.read()` や `subprocess.run` の呼び出しより前）で以下を実行し、Windows cp932 環境での文字化けをプログラム内部で解決せよ。

```python
for _stream_name in ("stdin", "stdout", "stderr"):
    _s = getattr(sys, _stream_name, None)
    if _s is not None and hasattr(_s, 'reconfigure'):
        try:
            _s.reconfigure(encoding='utf-8')
        except Exception:
            pass
```

- この処理により、呼び出し側が `python -X utf8` を指定する必要はない。
- `reconfigure` は Python 3.7 以降で利用可能。それ以前の環境は `PYTHONUTF8=1` 環境変数を代替手段とする。
- 多言語テキスト（日本語・英語・中国語 等）はすべて UTF-8 で統一する。
- ⚠️ **stdin を読む／stdin を subprocess にパイプするすべての Python エントリポイントで reconfigure ブロックが必須** — `n3memorycore/n3memory.py`、`n3memorycore/n3mc_hook.py`、`n3memorycore/n3mc_stop_hook.py` のいずれか一つでも忘れると、Windows で非 ASCII 入力（日本語、em-dash 等）が静かに mojibake し、その破損バイト列が `audit.log` と DB に永続化されて復元不能になる。フックスクリプトでは `main()` 内ではなく**モジュール先頭**に置くこと（最初の `sys.stdin.read()` より前に走らせるため）。

**パスのポータビリティ**: Pythonコード内のファイルパス構築はすべて `os.path.join()` または `pathlib.Path` を使用すること。パス区切り文字（`\` や `/` の文字列リテラルによるパス構築）の直接使用は禁止する。本システムはコード変更なしに Windows・Linux で動作しなければならない。

```python
# 正：os.path.join を使用
import os
db_path = os.path.join(base_dir, "data", "memory.db")

# 正：pathlib.Path を使用
from pathlib import Path
db_path = Path(base_dir) / "data" / "memory.db"

# 禁止：区切り文字のハードコード
db_path = base_dir + "/data/memory.db"   # NG
db_path = base_dir + "\\data\\memory.db" # NG
```

- 注意: `settings.json` フックコマンドや `.claude/` 設定ファイル内のパスはシェル文字列であり、Pythonコードではない。それらのコンテキストではフォワードスラッシュ (`/`) を使用すること（§4 パス区切り文字の警告を参照）。
- 対応プラットフォームは **Windows と Linux**（Windows 11 と Ubuntu で確認）。macOS は対象外。どちらの OS でこの指示書からコードを再生成しても、コード変更なしに動作する実装が得られなければならない。

---

## 3.5. 耐障害性・エラーハンドリング

### config.json 破損時の自動復旧

`config.json` はユーザーが手で書き換える（`vector_min_cos` の調整など）ので、書き間違いを前提に扱う。**書き間違えた `config.json` を上書きしてはならない**（読めないときに既定値で上書きすると、ユーザーが変えたポートなどの設定が消える）。

| 場合 | 動作 |
|---|---|
| ファイルがない | 既定値に新しい `owner_id`・`local_id` を入れて保存する。**ファイルは排他的に作成する**（下記「config.json の書き込み」） |
| JSON として読めない、または一番外がオブジェクトでない（先頭の UTF-8 の BOM と、BOM 付きの UTF-16 は読む。Windows の PowerShell 5.1 の `Set-Content -Encoding UTF8` や `Out-File` はそれで書くため） | **`config.json` は書き換えない。** その間は既定値で動く。`owner_id`・`local_id` は DB から復旧し（下記）、DB にもなければ**その回だけ**の新しい UUID を使う（保存しない）。知らせ `config_unreadable`（"<config.json のパス> cannot be read (<reason>). N3MC runs with default settings and did not change the file. Fix the file; the notice disappears once it can be read."。`<reason>` は、読み込みか解析の失敗の `<例外の型>: <メッセージ>`、または `the top level is not a JSON object`）を出す |
| 値の型が既定値と違う（例 `"vector_min_cos": "0.83"` — 引用符付きの数値）、または値が許される範囲の外（下の表） | **その項目だけ**無視して既定値を使い、ほかの項目は使う。`config.json` は書き換えない。知らせ `config_type` に項目名を出す（"<config.json のパス>: these settings have a wrong type or a value out of range and were ignored (the defaults are used): <keys>. Write numbers without quotes."。`<keys>` は無視した項目名を並べ替えて `, ` でつないだもの） |
| 正しく読める | ID や既定のキーが足りなければ足して保存する。`config_unreadable`・`config_type` の知らせを消す |

- **両方に当たるとき**（型の違う値か範囲の外の値があり、ID や既定のキーも足りない）: 最後の行のとおり足りないキーを足して保存し、違う値はファイルにそのまま残す（既定値で置き換えない）。その項目だけは既定値を使い、知らせ `config_type` は残る。

- 型の確認（`_config_value_ok(key, value)`）: 既定値が真偽値なら真偽値だけ、文字列なら文字列だけを受け付ける。数値は下の表に従う（真偽値は数値として扱わない）。既定値が `None` の項目（`owner_id`・`local_id`・`connect_server_port`・`connect_server_root`）と、既定値にない項目は確かめない。

**許される値**:

| キー | 型 | 許される範囲 |
|---|---|---|
| `server_port` | 整数 | 1〜65535 |
| `connect_server_port`、`connect_server_root` | 整数・絶対パス、または `null` | §3「同じ PC のほかの N3MC のサーバーにつなぐ」で確かめる |
| `search_result_limit` | 整数 | 1〜1365 |
| `pair_top_n`, `pair_max_chars`, `search_query_max_chars`, `version_min_chars` | 整数 | ≥ 1 |
| `min_results` | 整数 | ≥ 0 |
| `context_max_chars` | 整数 | 2000〜10000（Claude Code は 10,000 文字を超えるフックの出力をファイルに移す。§5「文脈の大きさの上限」） |
| `half_life_days` | 数値（int または float） | > 0 |
| `bm25_min_threshold` | 数値 | ≥ 0 |
| `min_score`, `vector_min_cos`, `relative_min_score_ratio`, `version_sim_threshold`, `reply_sim_alpha`, `reply_sim_floor`, `weak_related_bonus` | 数値 | 0〜1 |
| `reply_sim_span` | 数値 | > 0 |

- 「整数」は JSON の整数（`2000`）のこと。`2000.0` のような float は、値が整数であっても**受け付けない**。これらのキーはスライスの境界や件数として使われる（`user_text[:search_query_max_chars]`）。`2000.0` を受け付けると、そのあと `--hook-submit` はすべて検索の前に `TypeError` で失敗し、ユーザーのメッセージは DB に届かない（`audit.log` にしか残らない）。負の `server_port` や `half_life_days: 0` も確認を通してはならない。
- 範囲外の値は型の違う値とまったく同じに扱う: そのキーだけ既定値を使い、知らせ `config_type` にそのキーを出す。
- **`search_result_limit` の上限が 1365 である理由**: ベクトル検索は、sqlite-vec に `k = 3 × search_result_limit` 件の近傍を求める。sqlite-vec は 4,096 を超える `k` を断る。1366 以上では、ベクトル検索が毎回何も返さず（sqlite-vec の「k value in knn query too large」。ログに警告が出るだけ）、検索はキーワードの一致だけで続くことになる。3 × 1365 = 4,095 が、動く最大の値である。

**`config.json` の書き込み**:

- ないファイルを**作る**ときは排他作成（`open(path, "x")`）を使う。`FileExistsError` で失敗したら、別のプロセスが先に作ったということなので、書かずにそのファイルを読む。これにより、新規インストールで 2 つのフックが同時に始まっても `owner_id` は 1 つになる（排他作成でないと、2 つの違う値が書かれることがあり、レコードにその値が刻印されたあとで 2 つ目が 1 つ目を上書きする）。
- 既存のファイルを**更新する**とき（足りないキーを足すとき）は、同じフォルダに一時ファイルを書いて `os.replace` で元のファイルと置き換える。これで書き込みが途中で止まっても `config.json` が途中で切れたままになることはない。`notices.json` も同じ方法で書く。
- **既存のファイルに `owner_id` / `local_id` を補うとき** は、プロセスの間で順番にする：ロックファイル `.memory/config.lock` を排他作成で取り（0.05 秒ごとに最大 10 秒やり直す。10 秒より古いロックファイルは残骸とみなして消す）、ロックの中で `config.json` を読み直し、まだ欠けているものだけを足し、`os.replace` で書き、ロックを消す。どのプロセスも、ロックの中でディスクに見つけた（または書いた）ID を使う。10 秒以内にロックを取れないとき（または作れないとき）は、ロックなしで補う。（ロックがないと、ID のない同じファイルを読んだ 2 つのプロセスが、DB に戻せる記録がないとき、それぞれ自分の `owner_id` を書き、負けたプロセスの記録はファイルにない ID を持つ。）
- 知らせは §3「知らせ」の仕組み（stderr、`audit.log`、検索結果の先頭に 1 日 1 回）で出る。直すと次の読み込みで消える。
- **DB からの ID 復旧**: `owner_id` または `local_id` が得られない場合、既存の DB レコードから最頻出の値を使う（`SELECT owner_id FROM memories GROUP BY owner_id ORDER BY COUNT(*) DESC LIMIT 1`）。DB にもレコードがない場合のみ、新しい UUID を生成する。

> **補足: DB からの ID 復旧の設計背景**
> `owner_id`・`local_id` が静かに再生成されると、既存の全メモリのバイアス計算が狂う。DB からの復旧により、この無症状障害を防止する。

### DB 破損時の検出と復旧

サーバー起動時（`lifespan`）には `PRAGMA integrity_check` を 1 回だけ実行する。一方 `_buffer_direct` フォールバック経路では **`PRAGMA quick_check`** を実行する（`integrity_check` は全テーブル全行走査で大型 DB ではフォールバックの度に数秒〜数分を要し、HTTP 失敗ごとに走らせる経路としては不適切なため、軽量な `quick_check` を使う）。**`quick_check` は 1 プロセスにつき最大 1 回**: 結果をモジュール変数に覚えておく。別のフォルダのサーバーがポートを使っている間はすべてのチャンクが `_buffer_direct` を通るので、呼び出しごとに確かめると、チャンクごとに `quick_check` を実行することになる。いずれも：

1. 結果が `ok` でない場合、DB を `n3memory.db.corrupt-<YYYYmmddHHMMSS>.bak`（ローカル時刻。その名前がすでにあれば `…-2.bak`、`…-3.bak`、…）として退避する。
2. `n3memory.db-wal` および `n3memory.db-shm` のサイドカーファイルは削除せず、同じ名前の形（`n3memory.db.corrupt-<YYYYmmddHHMMSS>.bak-wal`、`…-shm`）で一緒に**移動する**。新しい空 DB が古い WAL を読み込んではならない — 移動しておけば削除するのと同じくそれは防げる — うえ、WAL には最新の記録が入っていることがあり、バックアップの隣に名前をそろえて置いてあれば `sqlite3 <backup> ".recover"` でまだ読める（復旧の前に `<name>-wal` / `<name>-shm` に名前を戻す）。**開く前に控えを取る**: 本体が DB でないと、SQLite は開くときに `-wal` / `-shm` を消すので、移すものが残らない。`_connect_checked`（下記）は DB を開くたびに、その前に、あるサイドカーごとに `<サイドカー>.n3mc-hold`（`n3memory.db-wal.n3mc-hold`）という名前のハードリンクを作る（ハードリンクを作れないときは写し）。**その名前がすでにあるときは、そのままにして書き込まない**: 同じ時に DB を開いた別の処理が作ったもので、使用中のサイドカーへのハードリンクのことがある。その上に写すと、使用中の `-shm` / `-wal` を上書きして DB を壊す。写しは同じフォルダに一時の名前で作り、`os.replace` で控えの名前に変える。写すときは、サイドカーを通常の `open(…, "rb")` で読む。`shutil.copy2` は使わない。Windows の `shutil.copy2` は OS のファイルコピーの呼び出しで写すので、その間、ほかの接続は使用中の `-shm` を書き込み用に開けず、保存が `attempt to write a readonly database` で失敗する。DB を退避するときは、サイドカーがまだあればそれを、なければ控えを移す。控えはそのあとで消し、DB が問題なく開けたときも消す。**サイドカーを移せないとき**（別のプログラムが開いている）: 本体を移す前に `n3memory.db.quarantine-pending`（JSON `{"backup": "<バックアップのパス>"}`。一時ファイルと `os.replace` で書く）を作り、本体を移せなかったときは消す。サイドカー（またはその控え）をバックアップの隣へ移せないときは、控えを残し、同じ名前で新しい DB を開かず（古い WAL を読み込んでしまう）、移す元と先のパスとエラーを書いた知らせ `db_quarantine_incomplete` を出して例外を上げる。保存は `save_failed` で失敗し、`db_corrupt` はまだ出さない。そのあと DB を開くとき（`_connect_checked` と、サーバーが自分で開くとき）は、まず途中の退避を終える。残ったサイドカーを同じバックアップの隣へ移し、pending のファイルと控えを消し、`db_quarantine_incomplete` を消して `db_corrupt` を出す。まだ失敗するうちは DB を開かない。pending のファイルがある間は、控えを消さない（DB を問題なく開けた別の処理も消さない）。
3. 新しい空の DB を作成する。
4. stderr に警告メッセージを出力し（復旧手順を含む）、知らせ `db_corrupt`（"The memory DB failed its integrity check and was set aside as <path>. A new empty DB is in use. To recover records: sqlite3 <path> .recover | sqlite3 recovered.db"）を出す。この知らせは、ほかの知らせと同じく検索結果の先頭に出る（§3「知らせ」）。

> **⚠️ 理由**: `.corrupt.bak` のような固定の名前では、2 回目の破損で 1 回目のバックアップが上書きされる。WAL と SHM のファイルを削除すると、復旧に使えるはずの記録を捨てることになる。フックでは stderr が表示されないので、stderr の 1 行だけでは知らせにならない。

**SQLite が例外を出す壊れ方**：DB を開くとき（`get_connection` の中の `PRAGMA`）や確認そのものが `sqlite3.DatabaseError` — その下位の `OperationalError`（`database is locked` など）ではないもの — を出し、そのメッセージに `file is not a database` か `malformed`（`database disk image is malformed`）が含まれるときは、`ok` 以外の結果と同じに扱う：上の手順 1〜4（退避、新しい空の DB、知らせ）。2 つの確認を 1 つの関数で行う：`_connect_checked(pragma)` は `DB_PATH` を開き、`PRAGMA <pragma>`（起動時は `integrity_check`、`_buffer_direct` ではプロセスごとに 1 回 `quick_check`、そのあとはなし）を実行し、開いた接続を返す。`_is_corruption_error(e)` が上の判定である。`get_connection` は、失敗した `PRAGMA` を再送出する前に接続を閉じる（Windows でファイルを移せるように）。ほかの `DatabaseError` はそのまま再送出する。sqlite-vec の読み込みの失敗は、`Recovery: pip install sqlite-vec` を含む自分のメッセージのままにする。（「ok 以外の行を返す」確認だけを扱うと、中身がごみのファイル（`file is not a database`）や先頭のページが壊れたもの（`database disk image is malformed`）は、退避も知らせもされず、フックの保存は毎回 stderr だけの致命的故障の警告（§5.4）で失敗し、サーバーは起動しない。）

### マイグレーションのバッチ処理

`/repair` 内の一括マイグレーション（ベクトル再インデックス・FTS 句読点クリーニング）は **200 件ずつバッチ処理**で実行する。大規模 DB でのメモリ枯渇を防止するため、`fetchall()` ではなく `LIMIT 200` でフェッチする。**`OFFSET` は常に `0` に固定すること**——修復済みレコードは `WHERE mv.rowid IS NULL OR mf.rowid IS NULL` の結果セットから自動的に消えるため、`OFFSET` をバッチごとに加算すると残りの未修復レコードをスキップしてしまう（例：400 件未修復 → 200 件修復 → `OFFSET 200` で 0 件ヒット → 残り 200 件が永久に未修復になる）。各バッチで 1 件も修復できなかった場合（埋め込みモデル利用不可等）は無限ループを防ぐために即時終了する。

**埋め込みの間は書き込みのロックを持たない**：ベクトルの修復は、バッチ全体の埋め込みを先に、トランザクションの外で計算し（開いているものは先にコミットする）、そのあとでバッチの `memories_vec` / `memories_fts` / `memories_fts_bi` の行を入れてコミットする — `--reembed` と同じ順序。（最初の `INSERT … memories_vec` が書き込みのトランザクションを開き、バッチの残り — 最大 200 件 — を埋め込む間ずっと開いたままにすると、その間に届いた `/buffer` は busy timeout まで待って `database is locked` で失敗し、`_buffer_direct` への切り替えも同じく失敗して、質問が保存されない。）**書き込む前にもう一度確かめる**: 埋め込みのあと、`BEGIN IMMEDIATE` で書き込みのロックを取ってから、バッチの行ごとに、`memories` の行がまだあって同じ記録であること（`id` か `content` が同じ）、`memories_fts` / `memories_fts_bi` / `memories_vec` にその rowid の行がまだないことを確かめ、足りないものだけを書く。ほかの呼び出し（別のウィンドウのフック、手動の `--repair`）が埋め終えた行や、消された行は飛ばす。（この確かめがないと、2 つの呼び出しが同じ未修復の行を読んだとき、あとの方が `UNIQUE constraint failed on memories_vec primary key` で止まる。）

**フックからの呼び出しごとの上限**: `/repair` は省略可能な本文 `{"max_records": int}` を受け付ける。`--hook-submit` は `{"max_records": 200}`（1 バッチ）を送る。これにより、大量の未処理分（例: 別のフォルダのサーバーがポートを使っていた間に `_buffer_direct` で保存された多数の記録）は、1 つの質問を何分も止めるのではなく、1 ターンに 1 バッチずつ片付けられる。`n3mc --repair` は上限を送らず、すべてを処理する。一回限りのマイグレーション（FTS 句読点クリーニング、ベクトル再インデックス）も同じ上限に従い、マーカーはマイグレーションが終わったときにだけ書く。**上限の数え方**: `max_records` は 1 回の呼び出しで 1 つの枠で、FTS 句読点クリーニング、FTS の文の作り直し（§3「CJK バイグラムの索引」）、ベクトルの修復がこの順に分け合う。どの手順も、変えたかどうかにかかわらず、**読んだ**行の数だけ枠を使い、枠を使い切ったあとの手順は動かない。古い行の `memories_fts_bi` への索引づけも同じ枠から行を取る（§3）。ベクトルの修復は、`memories_fts_bi` だけに行がない記録も選び（`find_unindexed_memories` は `memories_vec`・`memories_fts`・`memories_fts_bi` を調べる）、欠けたバイグラムの行を入れ直す。

**書き込みに失敗したら修復を止めて伝える**: バッチの書き込みが失敗したら（例: 次元が `memories_vec` と違うベクトル）、そのバッチを巻き戻して止め、`/repair` は `detail` が `repair stopped after <n> record(s): <error>` の HTTP 500 で答える。コミット済みのバッチはそのまま残す。`--repair` はその `detail` を出して終了コード 1 で終わる。`--hook-submit` は、ほかの `/repair` の失敗と同じく stderr に 1 行出し、検索と保存に進む。`{"status": "ok", "count": 0}` と答えると、書けなかった修復が「残りがない」修復と見分けられない。

ただし **FTS 句読点クリーニング**は、処理した行も結果から消えない（UPDATE するだけ）ため、`OFFSET 0` では終わらない。こちらは `WHERE rowid > <前のバッチの最後の rowid> ORDER BY rowid LIMIT 200` のキーセット方式で進める。**続きから始める**: 終えた最後の rowid を `meta` のキー `fts_punct_cursor` に、各回の書き直しと同じトランザクションで書く。次の呼び出しは rowid 0 からではなく、その次から始める（`max_records` 付きの呼び出しが続いても、プロセスを起動し直しても進む）。最後まで読み終えたら `fts_punct_cleaned` を書き、`fts_punct_cursor` を消す。（この位置がないと、上限付きの呼び出しが毎回 rowid 0 から始まり、201 行目に届かず、マーカーも書かれない。）**書き直す行**: 「句読点付きで登録されたもの」とは、`memories_fts` の行に、`_FTS_PUNCT_RE` に当たる文字が残っているものをいう。その行だけを `memories_fts` から消し、`strip_fts_punctuation(fts_index_text(content))` で入れ直し、書き直した行を `/repair` の `count` に数える。ほかの行は読むだけで（上限の件数は使う）、変えない。

### 索引の情報（`meta` 表）と `--reembed`

`n3memory.db` の索引がどう作られたかを示す情報は、**データベースの中**の、`init_db` が作る表に持つ：

```sql
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
```

| キー | 値 | 書くもの |
|---|---|---|
| `embed_model` | `memories_vec` のベクトルを作ったモデルの名前 | `/repair`（初回）と `--reembed` |
| `embed_dim` | `memories_vec` の次元。表そのものから読む（`init_db` が作った表なら `768`） | 同上 |
| `embed_model_at` | `embed_model` を書いた時刻（UTC の ISO 8601） | 同上 |
| `fts_punct_cleaned` | FTS の句読点クリーニングが終わったら `1` | `/repair` |
| `fts_punct_cursor` | FTS の句読点クリーニングが終えた最後の rowid。終わったら消す | `/repair` |
| `fts_bigram` | 古い行の `memories_fts_bi` を埋め終わったら `1` | `/repair` |
| `fts_text_rules`、`fts_text_cursor` | FTS の 2 つの表の文を作った決まりの版（`FTS_TEXT_RULES`）と、終わっていない作り直しの最後の rowid（終わったら消す。§3「CJK バイグラムの索引」） | `/repair` |
| `reembed_model`、`reembed_cursor` | 終わっていない `--reembed` の進み具合 | `--reembed`（終わったら消す） |

- **`/repair`** は、一度きりの処理（FTS の句読点クリーニング、バイグラムの埋め込み、FTS の文の作り直し）を、そのキーが**データベースの中に**ない（作り直しは、値が今の版と違う）ときに行い、処理が終わったときだけキーを書く。どれも何度行っても結果は同じなので、すでに済んだデータベースでもう一度行っても、1 回の走査で済む。
- **`memories_vec` の次元**：いつも表そのものから読む。`SELECT sql FROM sqlite_master WHERE name = 'memories_vec'` の `float[N]` の数で、定数 `EMBED_DIM` は使わない。`/repair` は、欠けた `meta` の行を補うときにこの値を `embed_dim` に書き、`--reembed`（下の手順 2）は試しのベクトルをこの値と比べる。（定数の 768 を使うと、§3「埋め込み」の手作業の手順で 384 次元の表にしたあと、`--reembed` は `memories_vec has 768` と出して終了ステータス 1 で終わり、ベクトルの索引を作り直せない。）
- **`embed_model` がないとき**：`memories_vec` に行がなければ、設定の `embed_model`。そうでなければ、`.memory/vec_model.txt` があって空でなければその内容（v1.7.0 以前の印）。それもなければ、設定の `embed_model`。このファイルはこのためだけに読み、書き込みも削除もしない。
- **モデルの食い違い**：`meta.embed_model` が設定の `embed_model` と違うとき、`/repair` は知らせ `embed_model_mismatch` を出す（§3「知らせ」）：`The stored vectors were made with <recorded>, but config.json sets embed_model to <configured>. Search quality is degraded until they are re-made: run n3mc --reembed (it re-embeds all <N> records with <configured>), or set embed_model back to <recorded>.` 一致すれば知らせを消す。
- **`n3mc --reembed`** は、すべての記録を設定の `embed_model` で埋め込み直す。**CLI のプロセスの中で**行う（数分かかることがあり、HTTP の呼び出しでは時間切れになる）：
  1. このフォルダーのサーバーを止める（古いサーバーと同じ `/shutdown` の要求、§3「サーバーの起動」）。次の CLI の呼び出しで、設定のモデルで起動し直される。ほかのフォルダーのサーバーには触れない。そのあともこのフォルダーのサーバーが `/health` に答えるとき（要求を断られた、またはポートの空きを待ち終えても動いている）は、`N3MC: --reembed: the memory server of this folder could not be stopped, so nothing was changed ...` を出し、何も変えずに終了コード 1 で終わる。古いモデルのまま動くサーバーが、新しいベクトルの間に古いモデルのベクトルを保存するためである。`/health` が答えなくなっていれば（ほかのコマンドが先に止めた）、続ける。
  2. 設定のモデルを読み込み、試しの文を 1 つ埋め込む。その次元が `memories_vec` の次元（上のとおり表から読む）と違えば、`N3MC: --reembed: <model> makes <d>-dimensional vectors but memories_vec has <D>; a different dimension needs the manual procedure in §3 "Embeddings".` を出し、何も変えずに終了コード 1 で終わる。
  3. 再開の位置：`meta.reembed_model` が設定のモデルと同じなら、`meta.reembed_cursor`（`memories.rowid`）の次から始める。違えば最初から始め、`reembed_model` を書く。
  4. `rowid` の順に 200 行ずつ：その行を埋め込み（`"passage: " + content`、正規化）、1 つのトランザクションで、その行を `memories_vec` から消し、新しいベクトルを入れ、`reembed_cursor` を最後の rowid にする。1 回ごとに stderr に `Re-embedded <done> / <total>` を出す。
  5. 行が残っていなければ：`embed_model`、`embed_dim`、`embed_model_at` を書き、`reembed_model` と `reembed_cursor` を消し、知らせ `embed_model_mismatch` を消し、`Re-embedded <N> record(s) with <model>.` を出す。
  - 途中で止まっても（Ctrl+C、異常終了）、終わった回の分は残る。もう一度 `--reembed` を実行すれば、続きから行う。実行中に保存された行は、起動し直したサーバーが設定のモデルで埋め込む。
  - `--reembed` は自動許可の規則（§4 ②）に入れない：人が実行するものである。

> **理由**：バックアップの手順で保存するのは `n3memory.db` と `config.json` だけなので、これらの情報をデータベースの隣の印のファイル（v1.7.0 以前の `vec_model.txt`、`fts_punct_cleaned`、`fts_bigram_v1`）に置いてはならない。印のファイルだと、同じ PC で古いバックアップを戻すと新しい印が残るので、バイグラムの埋め込みが行われず、古い記録の CJK のキーワード検索が当たらなくなる。別のモデルで作ったデータベースを新しい PC に移すと、設定のモデル名が新しい `vec_model.txt` に書かれ、食い違いが知らされない。「`vec_model.txt` を消して `n3mc --repair` を実行する」でも直らない。`--repair` は欠けたベクトルを足すだけなので、古いベクトルは残り、警告だけが消える。

---

## 3.6. 取り出し拡張（Retrieval Extensions）

> **目的**: 保存済み記憶からの取り出しを強化する。すべて**追加機能**であり、既存スキーマ・既存 CLI・既存挙動には一切手を加えない。

### `--since` / `--until`（時間範囲フィルタ）

```bash
python -m n3memorycore.n3memory --search "キーワード" --since 2026-01-01 --until 2026-03-31
```

- `--search` および `--list` のオプションとして受け付ける。
- 既存の `timestamp` 列に対し `WHERE timestamp >= ? AND timestamp <= ?` を AND 結合する。新規スキーマ追加なし。
- **解釈（`_parse_time_bound`）**: 日付（`2026-11-13`）、または日付と時刻の間が `T` か空白の ISO 8601 の日時（`2026-11-13T09:00`、`2026-11-13 09:00:00`）を受け付ける。オフセット（`+09:00`、`Z`）はあってもなくてもよい。日付だけの `since` は 00:00:00、日付だけの `until` は 23:59:59.999999 とする。
- **タイムゾーン**: オフセットのない値（日付だけの値はすべてこれ）は、そのマシンの**ローカルタイムゾーン** — 出力の `saved=` と同じ時計 — で読み、UTC に変換する。オフセットのある値は、そのオフセットのまま UTC に変換する。変換した境界は、保存されている `timestamp` の値（`insert_memory` が書く形式、UTC）とまったく同じ形式にそろえるので、SQL の文字列比較が正しくなる。**ローカルタイムゾーンを当てられない値は UTC として読む**: Windows の `astimezone()` は 1970 年より前と 9999 年の終わり近くで `OSError` を投げる（`--since 1969-01-01`、`--until 9999-12-31`）。時差で 1〜9999 年の外に出る値は、`0001-01-01T00:00:00+00:00` か `9999-12-31T23:59:59.999999+00:00` にする。捕まえないと、CLI はトレースバックで終わり、`/search` は 500 になる。
- **保存する `timestamp` の書式**: すべての記録は `datetime.now(timezone.utc).isoformat()` で保存する。例: `2026-11-13T01:34:56.123456+00:00`（マイクロ秒つき、オフセットは `+00:00`。`Z` にはしない）。`--since` / `--until` の境界は `dt.astimezone(timezone.utc).isoformat()` で作る。SQL はこれらを文字列として比べるので、別の書式（`Z` で終わる、マイクロ秒がない）にすると、既存の DB の行との比較が狂う。保存された値にオフセットがなければ、`time_decay` は UTC として読む。読めない値では、`time_decay` は 1.0 になる。
- **読めない値**: 境界を解釈できない場合（`yesterday`、`2026-13-01`）は、stderr に 1 行（`--since: cannot read 'yesterday' (use 2026-11-13 or 2026-11-13T09:00)`）出し、検索せずに終了ステータス 2 で終わる。`since` が `until` より後のときも、`--since is later than --until` で同じようにする。
- 片方のみの指定（範囲を片開きにする）も可能。

> **⚠️ 理由**: 引数の文字列をそのまま DB の UTC のタイムスタンプと比べてはならない。そうすると、日本では `--since 2026-11-13` が、13 日のローカル時刻 00:00〜08:59 に保存された記録（UTC では 12 日）を落とす（`saved=` には 13 日と出ているのに）。`yesterday` はエラーにならず文字列として比べられ、`2026-01-01 10:00:00`（空白区切り）は `T` 区切りで保存された値との並びが正しくならない。

### `--recall-thread`（会話再構成）

```bash
python -m n3memorycore.n3memory --recall-thread <turn_id> [--before N] [--after N]
```

- 指定 `turn_id` のターンと、それ以前 N 件・それ以後 N 件のターンを時系列で返す。
- `--before` / `--after` のデフォルトは各 2。
- 既存 `idx_memories_turn_id` インデックスを使用。新規インデックス不要。
- 出力は `--list` と同じタブ区切り（`--format jsonl` も対応）で、最後に `Total: N records` を出す。
- **どの行を出すか**: 対象のターンの、最小の `rowid` と最大の `rowid`、および `session_id` を取る。数えるのは同じセッションのターンだけで、間に保存された別セッションのターンは返さない。対象の記録に `session_id` がない（古い DB）ときは、対象のターンだけを返す。前の N ターンは、`MAX(rowid)` が対象の最小の rowid より小さい `turn_id`（NULL でなく、対象でもないもの）のうち、`MAX(rowid)` が大きいものから N 個である。後の N ターンは、`MIN(rowid)` が対象の最大の rowid より大きい `turn_id` のうち、`MIN(rowid)` が小さいものから N 個である。`turn_id` が NULL の行は、ターンとして数えない。選んだターンのすべての行を、`rowid` の順に出す。行は 1 回に `turn_id` 8 個までまとめて読み、SQLite のバインド変数の上限を超えないようにする。DB のファイルがないときは、stderr に `No DB found at <path>` を出し、終了ステータス 1 で終わる。
- **`--format jsonl` のキー**: `--list` は、記録ごとに 1 つのオブジェクトを出し、キーは `id, timestamp, agent_name, content` である。`--recall-thread` は `id, timestamp, agent_name, turn_id, content` である（`ensure_ascii=False`）。`--format jsonl` では、どちらも `Total:` の行を出さないので、標準出力のどの行も 1 つの JSON オブジェクトである。
- **運用**: Claude は `--search` のスニペットで文脈不足と判断した場合、ヒットの `turn_id` を `--recall-thread` に渡して周辺会話を取得すること。ユーザーがこのコマンドを直接叩く必要はない。

---

## 3.7. 後方互換性（厳守）

本指示書のいかなる機能追加も、既存の `memories` / `memories_vec` / `memories_fts` スキーマおよび既存 CLI フラグの挙動を破壊してはならない。新機能は次のいずれかで実装すること：

- 新しい CLI フラグ・新しいサブコマンドの追加
- 新しい DB テーブル・新しいインデックスの追加（`CREATE TABLE IF NOT EXISTS` / `CREATE INDEX IF NOT EXISTS`）
- 既存テーブルへのカラム追加は `ALTER TABLE ... ADD COLUMN` のみ（`DROP` / `RENAME` は禁止）

既存ユーザの DB は、再生成なしにそのまま新仕様で動作すること。

---

## 4. Claude Code 連携設定（自動化の核）

フック**と N3MC のコマンドのパーミッションのルール**は、**ユーザーグローバル**の Claude Code 設定（`~/.claude/settings.json`）に絶対パスで登録し、全セッションで有効化する。`n3mc --init` が両方を書く（§4 ①、②）。

> **🛑 【必須・自動実行ステップ】フック登録は省略不可・ユーザー保留不可**
>
> 「インストール成功したのにセッション間 RAG が機能しない」という症状の最大の原因は、本指示書を実装する AI が Python コード一式を生成し、サーバを起動し、`--buffer` / `--search` のスモークテストを通したところで**`~/.claude/settings.json` のフック登録だけユーザー任せにする**（あるいはグローバル設定ファイルに触れることを避けてスキップする）ケースである。これが起こると、プロジェクトディレクトリの外で起動した Claude Code セッションでは**フックが一切発火せず**、毎ターンの `--search` も、会話の自動保存も、何ひとつ走らない。ユーザーはスモークテストの成功画面を見て「セットアップ完了」だと信じ込み、数ヶ月後になって「Claude に話した内容がひとつも記録されていなかった」と気付くことになる。
>
> **実装は、§4 ① の hook ブロックを `~/.claude/settings.json` に冪等にマージする処理を、完了報告の前に必ず自動で実行すること。** 方法 B（`pip install` + `n3mc --init`）はこれを内蔵で行う。方法 A（AI ネイティブ再生成）はプログラムで行うこと — ユーザーに手動編集を依頼してはならず、「グローバル設定ファイルだから触れない」という理由でスキップしてもならない。
>
> 検証ゲート（§6 テスト 7 と同等）: グローバルの `~/.claude/settings.json` のフックエントリが、`command` 文字列に `n3mc-hook`（UserPromptSubmit）と `n3mc-stop-hook`（Stop）を含むまで、実装は**完了していない**。pip インストール経由の場合、これらは絶対パス（Windows なら `.../Scripts/n3mc-hook.exe`、Unix なら `.../bin/n3mc-hook`）に解決される。

### ① グローバル設定（`~/.claude/settings.json`）— フック登録

#### `n3mc --init` に任せる（推奨）

`pip install` 後、以下を実行:

```bash
n3mc --init
```

これにより `n3mc-hook` / `n3mc-stop-hook` の絶対パス(実行中の Python の scripts フォルダを先に探し、次に `shutil.which` で探す。下の「冪等フック登録アルゴリズム」の `resolve_cmd` 参照)で hook ブロックが `~/.claude/settings.json` に書き込まれ、§4 ② のパーミッションのルールが `permissions.allow` に足される。再実行は no-op（冪等 — **このパッケージの**エントリは重複追加せず置換する。ほかの N3MC の版のフックには触れない。下の「冪等フック登録アルゴリズム」参照）。

その前に、`--init` はデータのフォルダ、`config.json`、DB を作る。DB を作れない・開けないとき（同じ名前のフォルダがある、書き込みの権限がない）は、理由を `the hooks were not registered` とともに出し、`settings.json` には触れず、保存開始の文を出さずに、終了コード 1 で終わる。開けない DB の上にフックを登録すると、できない保存を始めると告げることになる。原因を直して実行し直せば、ふだんどおり登録する。

書き込まれる JSON はこんな形（パスはマシンによって異なる）:

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "C:/Users/you/AppData/Local/Programs/Python/Python312/Scripts/n3mc-hook.EXE",
            "timeout": 120
          }
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "C:/Users/you/AppData/Local/Programs/Python/Python312/Scripts/n3mc-stop-hook.EXE",
            "timeout": 120
          }
        ]
      }
    ]
  }
}
```

> **⚠️ パス区切り文字**: Claude Code は bash シェルを使用するため、Windows のバックスラッシュ (`\`) はエスケープシーケンス (`\n`→改行, `\t`→タブ) として解釈される。`n3mc --init` は常にフォワードスラッシュで書き込む。手動編集する場合も同様にフォワードスラッシュを使用すること。

#### 冪等フック登録アルゴリズム（AI ネイティブ再生成用）

指示書から再生成する場合、AI は `~/.claude/settings.json` に対して以下と等価な処理を実行すること。マージは**既存フィールド（`permissions`、`autoUpdatesChannel`、ユーザーが入れている任意のキー）をすべて保全**し、足りない 2 件のフックエントリと、足りないパーミッションのルールのみを追記する。**このパッケージの**フックエントリは置換する（重複追加しない）。**ほかのプログラムのフック — フックが同じく `n3mc_hook.py` という名前のスクリプトである Pro など、ほかの N3MC の版を含む — は決して取り除かない。** 導入済みの環境での再実行は no-op（何も書かない）。

```python
# n3memorycore/n3memory.py:cmd_init — 必須ステップの実行可能版
import datetime, json, os, pathlib, shlex, shutil, sys, sysconfig, tempfile
import n3memorycore

SETTINGS = pathlib.Path(os.path.expanduser("~/.claude/settings.json"))
PKG_DIR = os.path.normcase(os.path.abspath(os.path.dirname(n3memorycore.__file__)))

HOOK_TIMEOUT_SECONDS = 120  # 2 本のフックの項目の "timeout"（下の「フックの制限時間」）

OURS = {  # イベント -> (エントリポイント名, モジュール名)
    "UserPromptSubmit": ("n3mc-hook", "n3memorycore.n3mc_hook"),
    "Stop":             ("n3mc-stop-hook", "n3memorycore.n3mc_stop_hook"),
}

def _tokens(command: str) -> list:
    # 先に "\" を "/" に置き換える。posix の shlex は、引用符の外の "\" を
    # エスケープとして消すので、C:\Tools\n3mc-hook.exe は C:Toolsn3mc-hook.exe
    # になり、自分のフックだと分からなくなる。
    # トークンは比べるだけで、実行はしない。
    command = command.replace("\\", "/")
    try:
        return shlex.split(command, posix=True)
    except ValueError:
        return command.split()

def is_own_hook(command: str, event: str) -> bool:
    """このパッケージのフックを実行するコマンドのときだけ True。"""
    exe_name, module = OURS[event]
    toks = _tokens(command)
    if not toks:
        return False
    # (a) 実行ファイルが自分のエントリポイント: n3mc-hook / n3mc-hook.exe（フォルダは問わない）
    first = os.path.basename(toks[0]).lower()
    if first.endswith(".exe"):
        first = first[:-4]
    if first == exe_name:
        return True
    # (b) python -m n3memorycore.n3mc_hook
    for i, t in enumerate(toks[:-1]):
        if t == "-m" and toks[i + 1] == module:
            return True
    # (c) このパッケージのフォルダの中のスクリプト
    script = module.split(".")[-1] + ".py"
    for t in toks[1:]:
        if os.path.basename(t).lower() == script:
            d = os.path.normcase(os.path.abspath(os.path.dirname(os.path.expanduser(t))))
            if d == PKG_DIR:
                return True
    return False

# 引用符なしの語を bash(Windows では Git Bash)が区切ったり読み替えたりする文字。
SHELL_SPECIAL = frozenset(" \t'\"&|;<>()$`\\!#*?[]{}~")

def shell_path(p) -> str:
    # 常にフォワードスラッシュ(bash は "\" をエスケープとして読む)。引用符は
    # パスに空白か SHELL_SPECIAL の文字があるときだけ付ける。引用符で始まる
    # コマンドは、Windows の環境によってはフックとして動かない。素のパスなら
    # 動く。ただし引用符のない ' や & (C:/Users/O'Brien/...)は bash の構文
    # エラーになり、フックが発言のたびに失敗する。
    s = pathlib.Path(p).as_posix()
    if not any(c in SHELL_SPECIAL for c in s):
        return s
    for ch in ("\\", '"', "$", "`"):   # 二重引用符の中でも特別な意味を持つ
        s = s.replace(ch, "\\" + ch)
    return f'"{s}"'

def resolve_cmd(script_name: str) -> str:
    # 1. --init を実行している Python の scripts フォルダ(通常、次にユーザー
    #    インストール)。PATH が古くても見つかる。たとえば Claude Code の起動後に
    #    Python を入れて、Scripts/ がまだ PATH に無い場合。
    folders = [sysconfig.get_path("scripts")]
    try:
        folders.append(sysconfig.get_path("scripts", sysconfig.get_preferred_scheme("user")))
    except (KeyError, ValueError):
        pass
    for folder in folders:
        for name in (script_name + ".exe", script_name):
            cand = pathlib.Path(folder) / name
            if cand.is_file():
                return shell_path(cand)
    # 2. PATH。
    exe = shutil.which(script_name)
    if exe:
        return shell_path(exe)
    # 3. 最後の手段: python -m(shell_path が引用符を要るとしたときだけ付ける)。
    module = {"n3mc-hook": "n3memorycore.n3mc_hook",
              "n3mc-stop-hook": "n3memorycore.n3mc_stop_hook"}[script_name]
    return f'{shell_path(sys.executable)} -m {module}'

def cli_form():
    """The command form the rules file and the full-path permission rules give Claude."""
    return f'{shell_path(sys.executable)} -m n3memorycore.n3memory'

# 1. 読む。読めないファイルには触れない（書き直しも「修復」もしない）。
if SETTINGS.exists():
    try:
        raw = SETTINGS.read_text(encoding="utf-8")
    except UnicodeDecodeError:                           # cp932 and the like
        sys.exit(f"{SETTINGS} is not UTF-8 text. Nothing was changed. "
                 "Save it as UTF-8, then run n3mc --init again.")
    try:
        settings = json.loads(raw)
    except json.JSONDecodeError as e:
        sys.exit(f"{SETTINGS} is not valid JSON ({e}). Nothing was changed. "
                 "Fix the file, then run n3mc --init again.")
    perms = settings.get("permissions", {}) if isinstance(settings, dict) else None
    if (not isinstance(settings, dict) or not isinstance(settings.get("hooks", {}), dict)
            or not isinstance(perms, dict) or not isinstance(perms.get("allow", []), list)):
        sys.exit(f"{SETTINGS} has an unexpected structure. Nothing was changed.")
    before = json.loads(raw)
else:
    raw, settings, before = None, {}, None

# 2. フックをマージする: 自分のエントリだけを置き換え、ほかの N3MC のフックは残す（そして知らせる）。
hooks = settings.setdefault("hooks", {})
for event, (exe_name, _module) in OURS.items():
    kept = []
    for entry in hooks.get(event, []):
        inner = [h for h in entry.get("hooks", [])     # a command that is not a string (null) is not ours
                 if not (isinstance(h.get("command"), str) and is_own_hook(h["command"], event))]
        for h in inner:
            c = h.get("command")
            if isinstance(c, str) and any(m in c for m in ("n3mc_hook", "n3mc-hook", "n3mc_stop_hook", "n3mc-stop-hook")):
                print(f"Another N3MC hook is registered for {event} and was left in place: {c}")
        if inner:
            kept.append({**entry, "hooks": inner})
    kept.append({"hooks": [{"type": "command", "command": resolve_cmd(exe_name),
                            "timeout": HOOK_TIMEOUT_SECONDS}]})
    hooks[event] = kept

# 3. §4 ② のパーミッションのルールで足りないものを足す（何も取り除かない）。
allow = settings.setdefault("permissions", {}).setdefault("allow", [])
for rule in permission_rules():          # §4 ②: PERMISSION_RULES のあとに絶対パスのルール
    if rule not in allow:
        allow.append(rule)

# 4. 何か変わったときだけ書く: 控えを取ってから、アトミックに置き換える。
if settings != before:
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    if raw is not None:
        stamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
        shutil.copy2(SETTINGS, SETTINGS.with_name(f"settings.json.bak-n3mc-{stamp}"))
    fd, tmp = tempfile.mkstemp(dir=SETTINGS.parent, prefix=".settings.json.")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, SETTINGS)
```

- **フックの制限時間**: 2 つの項目とも `"timeout": 120`（秒）を持つ。Claude Code のドキュメントは、`timeout` がないときの既定を 600 秒とし、UserPromptSubmit では 30 秒に下げるとしている。止められたフックの出力は捨てられる。サーバーを起動する必要があったフックは、サーバーを最大 60 秒待ち（§3「PID ファイルの扱い」「サーバーの起動」）、そのあとで保存する。Stop の項目は `--save-claude-turn`（同じく最大 60 秒の待ち）のあとに `--stop` を実行する。`timeout` がないと、PC を起動して最初の発言や、サーバーを入れ替えた直後の発言（数十秒かかる、§3「初回起動」）が 30 秒で止められる。検索結果が Claude に届かず、`--hook-submit` が検索のあとに保存する利用者の発言が DB に入らないおそれがある（`audit.log` には残る）。60 秒では、待ちきったあとの保存の時間が残らないので、値は 120 とする。古い版が書いた `timeout` のない自分の項目は、`--init` をやり直すと新しい項目に置き換わる（下の決まり）。古い版で登録した利用者は、`n3mc --init` をもう一度実行する。
- **どのエントリが自分のものか**: (a) 実行ファイルが `n3mc-hook` / `n3mc-stop-hook` のコマンド（`.exe` の拡張子は無視し、フォルダは問わない）、(b) `-m n3memorycore.n3mc_hook` / `-m n3memorycore.n3mc_stop_hook` を含むコマンド、(c) **このパッケージのフォルダから** `n3mc_hook.py` / `n3mc_stop_hook.py` を実行するコマンド、だけ。エントリポイント形と `-m` 形の両方を見分けないと、再実行のたびに重複が漏れて残る（再実行ごとに 1 件ずつ増える）。
- **ほかの N3MC のフックは残す**: `n3mc_hook` を*含むだけ*のコマンド — 例えば `python ".../N3MemoryCore/n3mc_hook.py"` — はほかの版のもので、残す。`--init` は `Another N3MC hook is registered for <event> and was left in place: <command>` と出す。両方が登録されていると、両方が毎ターン動く。どちらかを取り除くかはユーザーが決める。
- **控えとアトミックな書き込み**: 既存のファイルを変える前に `~/.claude/settings.json.bak-n3mc-<YYYYmmddHHMMSS>` にコピーする。同じフォルダの一時ファイルに書いて `os.replace` で置き換える。ファイルを JSON オブジェクトとして読めない場合（または `hooks` / `permissions` / `permissions.allow` の型が違う場合）は、何も変えず、理由を出して終了ステータス 1 で終わる。
- **読めないものに触れない**: `command` が文字列でないフックの項目（`null` など）は、自分のものではないとして残す。`settings.json` が UTF-8 として読めないときは、何も変えずに 1 行の案内を出し、終了ステータス 1 で終える。どちらも例外にすると、`--init` がトレースバックで終わる。
- **「`hooks` キーが無ければ `{...}` を入れる」だけの判定はダメ**: 空の `hooks: {}` が既に存在するケースで素通りし、結果フックが入らないままになる。必ず内側の配列まで点検すること。
- **クロスプラットフォームのパス**: Windows でも `command` 文字列の中はフォワードスラッシュ厳守。`shutil.which()` の戻り値は `pathlib.Path(exe).as_posix()` で必ず正規化すること。Claude Code が起動する bash シェルはバックスラッシュをエスケープシーケンス（`\n` → 改行、`\t` → タブ）として解釈するため、`\Users\...` をそのまま書くとパスが破壊される。
- **コマンドの形**: `resolve_cmd` は、`shutil.which` より**先に**、`--init` を実行している Python の scripts フォルダ(`sysconfig.get_path("scripts")`、次にユーザーのスキーム)でエントリポイントを探す。パスを二重引用符で囲むのは、**パスに空白か、bash が特別に読む文字があるときだけ**（`shell_path` の `SHELL_SPECIAL`）。そのとき引用符の中の `\`・`"`・`$`・`` ` `` はエスケープする。そうした文字のないパスを引用符で囲んではならない。

> **⚠️ 理由**: Python を入れた直後は、動いている Claude Code の `PATH` が古く、`Python3xx/Scripts` が入っていない。`shutil.which("n3mc-hook")` は何も返さず、`--init` は最後の手段の `"C:/.../python.exe" -m n3memorycore.n3mc_hook` を登録することになる。Windows の PC によっては、先頭に引用符のあるフックのコマンドは一度も動かない(`audit.log` にフックの記録が入らない)。`sys.executable` の scripts フォルダを探せば `PATH` に関係なくエントリポイントが見つかり、素のパスならそうした PC でも動く。

> **⚠️ 理由**: コマンドに `n3mc-hook` か `n3mc_hook` を含むだけのフックをすべて置き換えてはならない。そうすると、N3MC Pro（`python ".../N3MemoryCore/n3mc_hook.py"` として登録される）も動かしている PC では、`n3mc --init` が Pro のフックを黙って消してしまう。§3 は `server_port` を分ければ 1 台の PC で両方を動かせると明記している。また `settings.json` を控えなしにその場で書き換えてはならず、不正なファイルで `--init` をトレースバックで終わらせてはならない。

### ② パーミッションのルール（`PERMISSION_RULES`、`n3mc --init` が書く）

`n3mc --init` は、下のルールをユーザーグローバルの `~/.claude/settings.json` の `permissions.allow` に足す（足りないものだけ。何も取り除かない）。これにより、rules ファイルに書かれているとおり、Claude はどのプロジェクトでも確認なしで記憶のコマンドを実行できる。フックだけを登録するのでは足りない。このリポジトリ（自分の `.claude/settings.json` に一覧がある）の外ではコマンドが許可されず、rules ファイルの「This form is auto-allowed」という記述が正しくなくなる。

Claude が直接呼び出すエントリポイントは 3 つの形がある。**Claude は絶対パスの形 `<python> -m n3memorycore.n3memory ...` を使う**。`<python>` は、パッケージの入った Python の `shell_path(sys.executable)`（`cli_form()`、§4 ①）で、rules ファイルが示す形である（「AI 行動指針ファイルの版」）。Claude Code が起動する bash サブシェルの `PATH` には Python の `Scripts/` ディレクトリが含まれるとは限らず、`n3mc` バイナリが「対話シェルでは通るのに本番フックでは command not found になる」差異が報告されている。素の `python` も確かではない。Windows では Microsoft Store のショートカットしかないことがあり（`py -3` しか動かない PC）、Linux では `python3` しかないことがあり、venv では別の Python になる。そこで `--init` は、下の一覧のあとに、同じ 7 つのコマンドを絶対パスの形でも足す（`permission_rules()`: `Bash(<python> -m n3memorycore.n3memory --search *)` など。`<python>` は `cli_form()` のもの）。一覧の `python -m` と `python3 -m` のルールは、手で打つコマンドと、前の版が書いた rules ファイルのために残す。n3mc が出す案内（「続きは `--show-turn` で」など）は `python -m` と書いたままにする。絶対パスの形での実行は、ひな形の「Active RAG」が Claude に指示する。フックスクリプト（`n3mc-hook` / `n3mc-stop-hook`）は Claude Code 自身が絶対パスで起動するので `Bash(...)` パーミッションは不要。

```json
{
  "permissions": {
    "allow": [
      "Bash(python -m n3memorycore.n3memory --search *)",
      "Bash(python -m n3memorycore.n3memory --buffer *)",
      "Bash(python -m n3memorycore.n3memory --list*)",
      "Bash(python -m n3memorycore.n3memory --repair*)",
      "Bash(python -m n3memorycore.n3memory --stop*)",
      "Bash(python -m n3memorycore.n3memory --show-turn *)",
      "Bash(python -m n3memorycore.n3memory --recall-thread *)",
      "Bash(python3 -m n3memorycore.n3memory --search *)",
      "Bash(python3 -m n3memorycore.n3memory --buffer *)",
      "Bash(python3 -m n3memorycore.n3memory --list*)",
      "Bash(python3 -m n3memorycore.n3memory --repair*)",
      "Bash(python3 -m n3memorycore.n3memory --stop*)",
      "Bash(python3 -m n3memorycore.n3memory --show-turn *)",
      "Bash(python3 -m n3memorycore.n3memory --recall-thread *)",
      "Bash(n3mc --search *)",
      "Bash(n3mc --buffer *)",
      "Bash(n3mc --list*)",
      "Bash(n3mc --repair*)",
      "Bash(n3mc --stop*)",
      "Bash(n3mc --show-turn *)",
      "Bash(n3mc --recall-thread *)"
    ]
  }
}
```

> **🛑 推奨呼び出し形式（重要）**: `.claude/rules/n3mc-behavior.md` の Active RAG ルールでは、Claude に、パッケージの入った Python の絶対パスで `<python> -m n3memorycore.n3memory --search "<keywords>"` を呼ばせる。`n3mc --search ...` は対話シェル経由のスモークテストでは通るが、Claude Code が UserPromptSubmit やツール呼び出しで起動する bash サブシェルでは PATH に `n3mc` が乗っていないケースが多く、サイレントに「検索が走らないだけ」の状態になる。素の `python` も、ない PC や Microsoft Store のショートカットしかない PC では同じように失敗する。絶対パスの形なら起動経路を問わず安定する。
>
> **⚠️ パスの引用符**: `n3mc` コンソールスクリプト形式は対話シェル用途では便利だが、PATH 依存。絶対パスのルールは `--init` を実行した Python に合う。あとで別の Python（新しい venv など）でパッケージを動かすときは、その Python で `n3mc --init` をもう一度実行する。空白など bash が特別に扱う文字を含むパスは、rules ファイルでもパーミッションのルールでも、二重引用符で囲んで書く（`shell_path`）。
>
> **生成したフォルダの `.claude/settings.json` は作らない。** 方法 A では必ず `--init` が、同じ一覧を `~/.claude/settings.json` に入れる。また、Claude Code は自分の設定ファイルを、ファイルを書く道具では確認なしに書かない（自動で進める設定では拒否される）。

### `--stop` フック仕様（セッション終了処理）

`--stop` の責務は **セッション終了時のクリーンアップ（AI 行動指針の用意と、旧版の memory_context.md の片付け）**である。会話内容の保存はフックにより全自動で行われる。Claude AI が手動で `--buffer` を呼び出す必要はない。`Stop` フック（`n3memorycore/n3mc_stop_hook.py`、エントリポイント名 `n3mc-stop-hook`）は `--stop` の実行に加え、Claude の最終回答の自動保存も行う（§5 の【自動化】参照）。

**`n3mc-stop-hook` の stdin 入力仕様**: Claude Code の Stop フックは以下の JSON を標準入力に渡す。`last_assistant_message` が Claude の最終回答テキストである。

```json
{
  "session_id": "<セッションID>",
  "stop_hook_active": true,
  "last_assistant_message": "Claudeの最終回答の全文テキスト"
}
```

`--stop` 実行時の処理順序:

**プロジェクトのフォルダ（`<project>`）**: 手順 1 と 2 は、フックが動いているフォルダではなく、プロジェクトのフォルダで行う。`<project>` は、環境変数 `CLAUDE_PROJECT_DIR` があり、実在するフォルダを指すときはその値（Claude Code が、自分の起動するフックのコマンドに渡す。セッションを始めたプロジェクトの根。Windows ではスラッシュで書かれる。例 `C:/Users/you/work`）。なければ（`--stop` を手で実行したときなど）`<cwd>`（プロセスの作業フォルダ）。理由: フックはセッションの今の作業フォルダで動き、Claude が `cd` したあとはそのサブフォルダになる。そのフォルダを使うと、`--stop` はサブフォルダにも `.claude/rules/n3mc-behavior.md` を作ってしまう。サブフォルダの規則ファイルは、Claude がそのフォルダのファイルを読むたびに、プロジェクトの規則ファイルに重ねて読み込まれ、この製品をアンインストールしたあとも残る。すでにサブフォルダにできたファイルには触れない（`--stop` は利用者のフォルダを探さない）。

**プロジェクトのフォルダがホームのときは手順 1 と 2 をしない**: `<project>` がユーザーのホームフォルダ（`os.path.normcase(os.path.realpath(project)) == os.path.normcase(os.path.realpath(os.path.expanduser("~")))`）なら、`.claude/rules/n3mc-behavior.md` を作らず・変えず、`.claude/CLAUDE.md` も読まない。手順 3 はいつもどおり行い、何も出力しない。理由: ホームの `.claude/` は Claude Code のユーザー全体の設定のフォルダで、`~/.claude/rules/` の規則はすべてのプロジェクトで読み込まれる。利用者が Claude Code をホームで開いたとき（またはホームで `--stop` を手で実行したとき）に規則ファイルを書くと、すべてのプロジェクトでプロジェクトの規則ファイルと二重に読まれる。さらに、この製品をアンインストールしたあとも残り、もうないコマンドを使うよう指示し続ける。`~/.claude/CLAUDE.md` は利用者のファイルなので触れない（下の片付けの決まりと同じ）。ホームにすでにあるファイルは、読まず、消さない。手順 2 はまるごと行わないので、このときは古い `~/.n3mc/.memory/memory_context.md`（下の片付けの手順 2）も消さない。次にプロジェクトのフォルダで動いた `--stop` が消す。

1. `<project>/.claude/rules/n3mc-behavior.md`（AI 行動指針）を用意する（`_ensure_behavior_md`、下記「AI 行動指針ファイルの版」）。
2. `<project>/.claude/CLAUDE.md` に旧版が書いた memory_context の `@import` 行があれば取り除く（`_retire_memory_context`、下記）。**N3MC は CLAUDE.md に何も書き足さない。** CLAUDE.md がなければ作らない。
3. 後片付け: 更新時刻が 30 日より古い `.memory/turn_id_*.txt` を削除し（Claude Code のセッションごとに 1 つ作られ、ほかに消すものがない）、`audit.log` が 50 MB を超えていたらローテーションする（§5.4「audit.log の大きさと中身」）。
4. 正常終了する。成功時は一切出力しない（沈黙）。`--stop` は DB に書かないので、物理保存の警告を出すことはない。手順 1〜3 のエラーはそれぞれ 1 行ずつ stderr に出し、終了ステータスは変えない。

> **`--stop` はサーバーを止めない**: 名前に反して、`--stop` は Stop フック用のクリーンアップで、記憶サーバーは止まらない。サーバーのコードや `config.json` を変えたときは、次のコマンドで `code_version` の違いからサーバーが自動で入れ替わる（§3）。

### memory_context.md の廃止

v1.3.x までは、`--search` の結果を `~/.n3mc/.memory/memory_context.md` にも書き、`<cwd>/.claude/CLAUDE.md` に絶対パスの `@import` 行を `--stop` が書き足していた。**この仕組みは使わない。**

- **理由**: `memory_context.md` は PC に 1 つしかなく、どのセッション・どのプロジェクトの質問でも上書きされる。新しいセッションの最初に `@import` で読み込まれるのは**別の会話の検索結果**で、毎回コンテキストを消費していた。毎ターンの記憶は UserPromptSubmit フックの**標準出力**から入るので、ファイルも `@import` も要らない。
- **実装**: `--search` / `--hook-submit` は検索結果を **stdout にだけ**出す。`memory_context.md` を作らない・書かない。`paths.py` に `CONTEXT_FILE` 定数は残してよい（片付けにだけ使う）。
- **片付け（`_retire_memory_context`、`--stop` のたびに実行）**:
  1. `<project>/.claude/CLAUDE.md`（§4「`--stop`」のプロジェクトのフォルダ）に**このインストール自身の `CONTEXT_FILE`**（`HOME_DIR/.memory/memory_context.md`）**を指す** `@import` 行があれば、その行と、その直前に続く N3MC のコメントのまとまり（`# N3MemoryCore — …` / `# Path resolves to …` / `# If you have not yet run …`。コメントと `@import` 行の間の空行も含む）を取り除く。ファイルのほかの場所は変えない。候補の行は正規表現 `^[ \t]*@[^\n]*memory_context\.md[ \t]*$`（行単位、空白を含むパスも当たる）で探す。候補を取り除くのは、`@` のあとのパス（前後の空白を除き、`~` を展開したもの）が絶対パスで、`os.path.normcase(os.path.normpath(path)) == os.path.normcase(os.path.normpath(CONTEXT_FILE))` のとき**だけ**（スラッシュとバックスラッシュは同じとみなす）。相対パス（`@../.memory/memory_context.md`）、ほかのフォルダ（`@C:/other/.memory/memory_context.md`、ほかの版のファイル）、末尾が同じなだけの名前（`@docs/notes_about_memory_context.md`）は残す。書き換える前に `CLAUDE.md.bak-n3mc-<YYYYmmddHHMMSS>` に控えを取る。**改行の形（LF / CRLF）は元のまま書き戻す。** 該当行がなければファイルに触れない（読むだけ）。プロジェクトごとに CLAUDE.md があるので、マーカーで 1 回きりにはせず、毎回確かめる。
  **文字コード**: `CLAUDE.md` は UTF-8 として読む。先頭の BOM は外して行を見て、書き戻すときに付け直す（BOM を外さないと、1 行目の `@import` が当たらずに残る）。UTF-8 として読めないファイル（cp932 など）は、N3MC が書いたものではないので、書き換えずに飛ばす（stderr に 1 行）。読めない文字を置き換えて読むと（`errors="replace"` など）、取り除く行があったときに、ほかの日本語が U+FFFD に化けたまま書き戻される。
  2. `~/.n3mc/.memory/memory_context.md` が残っていれば消し、消したときに `.memory/.memory_context_retired` を作る。マーカーがあれば何もしない（ファイルがなければマーカーは作らず、次の `--stop` でまた確かめる）。
- ユーザーが自分で `@import` を書いたほかの CLAUDE.md（`~/.claude/CLAUDE.md` など）には触れない。プロジェクトの CLAUDE.md の中でも、取り除くのはこのインストール自身のファイルを指す行だけ。

> **⚠️ 理由**: パスに関係なく正規表現に当たる行をすべて取り除いてはならない。Stop フックは Claude Code が作業しているフォルダで動くので、そうすると、ほかのプログラムやユーザーが書いた `@` の行 — まだ `memory_context.md` を使っているほかの N3MC の版、相対パスの import、さらには `@docs/notes_about_memory_context.md` まで — を取り除いてしまう。以前の Free の版は常に自分の `CONTEXT_FILE` の絶対パスを書いていたので、そのパスと比べれば、それらが書いたものはすべて取り除け、それ以外は何も取り除かない。

### AI 行動指針ファイルの版（`_ensure_behavior_md`）

`.claude/rules/n3mc-behavior.md` は Claude Code がセッション開始時に自動で読み込む。ひな形（`_BEHAVIOR_MD_CONTENT`）の 1 行目は版の目印 `<!-- n3mc-behavior v5 -->`（v1.4.0〜v1.5.0 は `v2`、v1.6.0〜v1.9.5 は `v3`、公開した v1.10.0〜v1.10.3 のパッケージは `v4`）とする。ひな形は、コマンドを示す所に `{cli}` を持つ。ファイルは、`--stop` を実行するプロセスの `cli_form()`（パッケージの入った Python の絶対パス）で `{cli}` を置き換えて書く（`_render_behavior_md()`）。そのため、Claude はちょうどその Python を実行する。次の節を含める:

- **Fully Automatic Saving** — 全会話はフックが保存する。保存するのは、空でないユーザー発言と、Claude の返答のうちそのターンの最後のメッセージである。`--buffer` を手で呼ばない。保存成功時は沈黙。
- **What Is Not Saved** — 記録はセッションの全文の写しではない。コードブロックは `[code omitted]` になる。Claude のターンは最後のメッセージだけで、それより前のメッセージ、ツールの呼び出しとその出力（コマンドの出力、ファイルの中身）は保存しない。ユーザーが保存しないよう頼んだターンと、認証情報を含むメッセージも保存しない（§4.5「保存拒否と資格情報」）。記録に出てくるコードや出力が要るときは、ファイルを読むかコマンドを実行し直す。Claude が、記憶にコードやコマンドの出力が残っていると読み違えないためである。
- **Recalled Memory Context** — 毎ターン、UserPromptSubmit フックの出力として `# Recalled Memory Context` が入る。`## Top matches` を先に読み、`## Previous matching Q-A exchanges` は補助として使う。同じ内容の版が複数あれば `saved` が新しいほうが今の版。`> ⚠️ N3MC notice:` の行があれば、その内容をユーザーに伝える。
- **Weak Matches** — `## Possibly related (weak matches — may be unrelated)` の下の記録は関連度の下限を通っておらず、関係がないことが多い。質問に実際に関係があるときだけ使う。関係がなければ無視し、触れない。
- **Active RAG** — 足りないときは `{cli} --search "<keywords>"` を自分で実行する（`n3mc`、`python`、`python3` ではなく絶対パスの形。理由は §4 ②）。`python -m` や `python3 -m` の形で示されたコマンドも、絶対パスの形で実行する。
- **Cut Exchanges** — Q-A の往復に `_(… omitted …)_` の行があり、省略された部分が答えに要るときは、そこに書かれた `--show-turn <turn_id>` のコマンドを、絶対パスの形で実行して全文を読む。
- **Recall Acknowledgment** — 検索結果を実際に使ったときだけ、返答の冒頭でユーザーの言語で一言そえる。
- **Fatal-Failure Warning** — 物理保存の失敗を強調表示する。

ファイルの扱い:

| 既存ファイル | 動作 |
|---|---|
| ない | 置き換えたひな形を書く |
| 中身が、このインストールで置き換えたひな形と同じ | 何もしない。このパスの知らせ `behavior_md_edited:<hash>` を消す |
| 中身から**コマンドの形を抜いたもの**（下）が今のひな形と同じ。または、中身のハッシュ（コマンドの形を抜く前でも後でも）が `_KNOWN_BEHAVIOR_MD_HASHES` にある（過去に配布したひな形） | 控え（`n3mc-behavior.md.bak-n3mc-<日時>`）を取ってから、置き換えたひな形を書き、知らせを消す。Python のパスが変わったとき（venv を移したなど）と、前のすべての版がこれに当たる |
| 1 行目が今の目印と同じ（この版でそれ以外のもの。ユーザーがひな形を取り込んで手を入れた） | ファイルには何もしない。このパスの知らせ `behavior_md_edited:<hash>` を消す |
| それ以外（ユーザーが手で編集した） | **置き換えない。** 知らせ `behavior_md_edited:<hash>` を出す（"The rules file <absolute path> has been edited by hand, so it was not updated. Merge the new template manually if needed."）。`<hash>` はファイルの絶対パスの SHA-256 の先頭 12 桁（16 進） |
- 中身は改行を LF にそろえて比べる。「過去のひな形」かどうかは、中身の SHA-256 の先頭 16 桁を、そのままのものとコマンドの形を抜いたものの両方で `_KNOWN_BEHAVIOR_MD_HASHES` と比べて決める。**コマンドの形を抜く**（`_strip_cli_form`）とは、``(?:"[^"\n]*"|[^\s`"]+) -m n3memorycore\\.n3memory`` に合う所をすべて `{cli}` に置き換えることである。ひな形自体にはこの形のコマンドがほかにないので、置き換えたひな形から抜くと、ひな形に戻る。ファイルは同じフォルダの一時ファイルに書いてから `os.replace` で置き換える。v1.3.x までのひな形は `ade0a59b94f59f9a` と `34ed39efe5a3833d`。v1.4.0〜v1.5.0 の `v2` のひな形は `5af3c015c06c62c1`。v1.6.0〜v1.9.5 の `v3` のひな形は `297e6ef476f90e92`。公開した v1.10.0〜v1.10.3 のパッケージの `v4` のひな形は `d13c0ba4d59d9009`。
- **ひな形を変えたら、目印の版を上げ、変える前のひな形（置き換える前の、`{cli}` を持つもの）のハッシュを `_KNOWN_BEHAVIOR_MD_HASHES` に足すこと。**
- **古い知らせのキー**: v1.4.0 のキー `behavior_md_edited`（パスのハッシュなし）は上の決まりでは消えないので、`_ensure_behavior_md` が動くたびに消す。
- **ファイルごとに 1 つの知らせ**: 知らせは PC に 1 つの `notices.json` に入るが、rules ファイルはプロジェクトごとにあるので、キーにパスのハッシュを含め、メッセージにファイル名を出す。パスを含まない 1 つのキーだと、メッセージはどのプロジェクトのファイルのことかを示さず、ユーザーがひな形を取り込んだあとも、消すものがないので 1 日 1 回出続ける。
- **`notices.json` の形**: 1 つの JSON オブジェクト `{<key>: {"message": <文>, "last_shown": <エポック秒 か null>}}`。`_notify` は、同じキーに同じ文がすでに入っていなければ、`last_shown: null` で文を入れる（同じ文なら何も変えず、`audit.log` にも書き足さない）。知らせは、`last_shown` が null か、86,400 秒以上前のときに出す。出したら `last_shown` を今の時刻にする。この間隔はキーごとに数える。`last_shown` が数として読めない（文字列、壊れた値）ときは、まだ出していないもの（null）として扱い、出したあと今の時刻を書く。例外にすると、検索とその発言の保存が止まる。
- **ひな形の本文**: `_BEHAVIOR_MD_CONTENT` は、下の文そのままで、最後の行のあとに改行を 1 つ付けたものである。そのまま書くこと。言い換えない（ひな形は英語のまま配る）。上の節の一覧は、この本文の要約である。本文を変えるときは、目印の版を上げ、この本文のハッシュを `_KNOWN_BEHAVIOR_MD_HASHES` に足す（上の決まり）ので、本文そのものを再現できる必要がある。

````markdown
<!-- n3mc-behavior v5 -->
# N3MemoryCore Behavioral Guidelines

These guidelines apply to every Claude Code session in this project. They are
loaded automatically from `.claude/rules/` at session start.

## Fully Automatic Saving
All conversations are saved by hooks (UserPromptSubmit + Stop). Do NOT call
`--buffer` manually. Every non-empty user message is recorded, and of each
Claude response the last message; there is no length filter. Make NO
acknowledgement when a save succeeds — silence is correct.

## What Is Not Saved
A record is not a full copy of the session. Fenced code blocks are saved as
`[code omitted]`. Of each Claude turn only the last message is saved: earlier
messages, tool calls and their output (command output, file contents) are not.
A turn the user asks not to save and a message that holds a credential are not
saved. When you need code or output that a record mentions, read the file or
run the command again.

## Recalled Memory Context
Every turn, the UserPromptSubmit hook adds a `# Recalled Memory Context` block
to your context. Read `## Top matches` first; use
`## Previous matching Q-A exchanges` as supporting context. When several
versions of the same content appear, the one with the newest `saved` time is
the current one. If the block contains a `> ⚠️ N3MC notice:` line, tell the
user what it says.

## Weak Matches
Records under `## Possibly related (weak matches — may be unrelated)` did not
pass the relevance floors and are often unrelated. Use one only when it is
actually relevant to the question; if it is not, ignore it and do not mention
it.

## Active RAG
When prior context would help, run a search proactively. **Always invoke via
`{cli} --search "<keywords>"`**: the Python that has N3MC, by its full path.
Do NOT use the bare `n3mc` console script, `python` or `python3`: in the
bash subprocess Claude Code spawns, the Python `Scripts/` directory may be
missing from `PATH`, and `python` may be missing or another Python (only a
Microsoft Store shortcut on Windows, no `python` command on Linux, another
venv). When a line shown to you gives a command that starts with `python -m`
or `python3 -m`, run it with the full-path form above instead. This form is
auto-allowed via `permissions.allow`.

## Cut Exchanges
A Q-A exchange may end with a line like
`_(N more chunk(s) of this exchange omitted. Full text: ...)_`. If the omitted
part is needed for your answer, run the command shown there
(`{cli} --show-turn <turn_id>`) and read the full
text before answering.

## Recall Acknowledgment
When recalled memory actually shapes your reply (you are recalling something
saved earlier), open the reply with a short acknowledgment in the user's
language — e.g. "Pulling this from earlier memory in this session." or
「前回の回答がメモリに保存されています。」 If no relevant memory was found,
or it did not influence your answer, do NOT announce anything.

## Fatal-Failure Warning
If a save fails physically, surface the warning prominently:
> ⚠️ Physical save failed. Current memories may be lost.
````

---

## 4.5. FastAPI エンドポイント仕様

CLI は FastAPI サーバーへ HTTP リクエストを送信する。全エンドポイントは `http://127.0.0.1:{server_port}` に対して発行する。

| メソッド | パス | 対応CLIコマンド | 説明 |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | （内部死活監視） | `{"status": "ok", "root", "code_version", "pid"}` を返す（§3「サーバーの名乗り」） |
| `POST` | `/buffer` | `--buffer`、フック | 本文 `{"content": str, "agent_name": str?, "local_id": str?, "session_id": str?, "turn_id": str?}`（`local_id` 省略時 → `config.json`、`session_id` 省略時 → サーバーのセッション。§3「識別子」。CLI は `N3MC_SESSION_ID` があれば送る）。保存する |
| `POST` | `/search` | `--search`、`--hook-submit` | 本文 `{"query": str, "session_id": str?, "since": str?, "until": str?}`。`since` / `until` は CLI と同じ規則で解釈する（§3.6）。読めない値には 400 を返す。結果を返す |
| `POST` | `/repair` | `--repair`、`--hook-submit` | 本文は省略可: `{"max_records": int?}`（§3.5「マイグレーションのバッチ処理」）。未インデックスレコードを修復 |
| `GET` | `/list` | （対応する CLI コマンドなし） | 全レコードの一覧を返す（各レコードに `agent_name` を含む）。API クライアントのために残している。`--list`・`--recall-thread`・`--show-turn` は DB を直接読み、これを呼ばない |
| `POST` | `/shutdown` | （内部、サーバーの入れ替え） | 本文 `{"root": str}`。`root` が自分の `root` と同じときだけ終了する。違えば 403（§3） |
| `DELETE` | `/delete/{id}` | — | **Pro のみ。** Free は常に 403（`{"detail": "Pro feature"}`）を返す |
| `POST` | `/gc` | — | **Pro のみ。** Free は 403 を返す |
| `POST` | `/import` | — | **Pro のみ。** Free は 403 を返す |

どのエンドポイントも、`Host` ヘッダーがローカルでないとき、またはリクエストに `Origin` ヘッダーがあるときは 403 を返す（§3「常駐型 FastAPI サーバー」）。

- `/buffer` の重複の扱い: **完全に同じ文だけ**を飛ばす（`check_exact_duplicate`）。`turn_id` があるときは**同じ `turn_id` の中だけ**で比べ、`turn_id` がないとき（手動の `--buffer`）は全体で比べる。完全一致を先に調べてから埋め込みを計算する。**類似度（cos_sim）による重複排除は行わない**（§5.4）。

### `--show-turn`（往復の全文）

```bash
python -m n3memorycore.n3memory --show-turn <turn_id>
```

- 指定した `turn_id` の全レコードを、Q-A ペアと同じ並び（[user] → [claude]、各ロール内は rowid 順）で、**content を切り詰めずに**出す。各レコードの前に `--- <id> saved=<ローカル時刻> ---` の行を置き、最後に `Total: N records`。
- 自分の DB を直接読む（サーバー不要）。
- 差し込みの Q-A の往復が `pair_max_chars` で切れたときの省略の行（§5）に、このコマンドが書かれる。

### `--hook-submit`（UserPromptSubmit フックエントリポイント）

```bash
echo '{"session_id":"…","transcript_path":"/path/to/session.jsonl","prompt":"ユーザー入力"}' | n3mc --hook-submit
```

stdin から UserPromptSubmit の JSON を読み取る。Claude Code は `session_id`、`transcript_path`、`cwd`、`permission_mode`、`hook_event_name`、`prompt` を送る（新しい版ではキーが増える。知らないキーは無視する）。`message` は `prompt` の別名として受け付ける。**この入力に `last_assistant_message` はない**（このキーは Stop の入力にだけある）。それでも呼び出し側が渡してきた場合は、トランスクリプトを読む代わりにそれを使う。単一プロセス内で HTTP リクエスト経由により全 UserPromptSubmit 処理を実行する：`--repair` → `--buffer`（Claude の前の回答を保存。トランスクリプトから読む — 下記）→ `--search` → `--buffer`（ユーザー発言を保存）。`n3mc-hook` エントリポイント（`n3memorycore/n3mc_hook.py`）から呼び出される。AI が手動で実行する必要はない。このフックで保存される全レコードには `agent_name = "claude-code"` が自動タグ付けされる。**単独サロゲート**：`--hook-submit` と `--save-claude-turn` は、解析した直後に、フックの JSON 全体を `sanitize_surrogates` に通す。トランスクリプトから読んだ前の応答も同じにする。`--search` も引数に同じことをする。そのあとの手順（検索、出力する `Search query:` の行、比較、保存）は、すべて取り除いたあとの文を使う。（そうしないと、`\ud83d` のような単独サロゲートを含む質問は、検索の結果は返るが、出力を書くところで `UnicodeEncodeError` になり — 質問を保存する前に — 質問が失われ、何も差し込まれない。）

- **トランスクリプトから前の Claude の返答を読む**: `transcript_path` はセッションの JSONL トランスクリプトである。末尾から読み、**今のプロンプトより前にある、最後の assistant のテキストブロック**を取り出す。これは Stop フックが `last_assistant_message` として受け取るテキストと同じものである。
  1. 行を後ろから順にたどる。**行は LF だけで分ける**(バイト列を 0x0A で分け、末尾の CR を 1 つ外す)。`str.splitlines()` は使わない:U+2028、U+2029、U+0085 などの Unicode の改行でも切るためである。JSON は文字列の中のこれらの文字をエスケープしないので、それを含む返答が JSON でない行に切られ、見つからなくなる。JSON オブジェクトでない行、`isSidechain: true` の行（サブエージェント）、`type` が `user` でも `assistant` でもない行は飛ばす。
  2. **本物のプロンプトでない** `user` 行は飛ばす。`isMeta: true` の行、`message.content` に文字列も `type: "text"` のパートもない行（`tool_result` だけ。同じ返答の一部）、テキストが `[Request interrupted by user`（ユーザーが割り込んだときに Claude Code が書く印）、`<command-`、`<local-command-`（スラッシュコマンドとその出力）、または `_SYSTEM_PROMPT_PREFIXES` のどれかで始まる行である。ただし `<system-reminder>` で始まる行は、下の「システムの入力は飛ばす」と同じく先頭の塊を取り除き、残りが利用者の文なら本物のプロンプトとし、そのテキストを残りの文とする（手順 3 の比較にも、この文を使う）。
  3. 今のプロンプトそのものは飛ばす。**飛ばすのは末尾の 1 行だけ**である。たどって最初に出会う `user` か `assistant` の行（手順 1 で飛ばした行と `isMeta` の行は数えない）が本物のプロンプトで、テキストが新しいプロンプトと同じなら、その行を飛ばす（トランスクリプトにまだ入っていないこともある）。それより前の本物のプロンプトの行は、テキストが新しいプロンプトと同じでも、手順 4 のとおり、たどるのを止める。
  4. 最初に見つかった、空でない `type: "text"` のパートを持つ `assistant` 行が答えになる。その行の**最後の**空でないテキストパートを取る。`thinking` と `tool_use` のパートは無視する。先に別の本物のユーザープロンプトに着いたら、前の返答はない。
  - **最後のブロックだけを取る理由**: Claude Code の Stop の入力には、返答の最後のテキストブロックだけが入る（測定では、6 件の Stop の入力は、どれもトランスクリプトのテキストブロック 1 つと一致し、そのターンのブロックをつなげたものと一致したものはなかった）。同じブロックを取れば、Stop が保存済みのときは完全一致の検査で飛ばされる。ブロックをつなげると、ツールを使ったターンごとに、少し違う写しがもう 1 つ保存される。同じ返答のうちツール呼び出しより前に書いたテキストは保存されない。Stop も保存しない。
  - **割り込みの印を飛ばす理由**: ユーザーが割り込むと、Claude Code は途中までの返答の後に、テキストが `[Request interrupted by user]`（または `… for tool use]`）の `user` 行を書く。これをプロンプトとして扱うと、たどるのがそこで止まり、割り込まれた返答（この読み取りが必要になる場面）が見つからない。
  - **末尾の 1 行だけを飛ばす理由**: テキストが新しいプロンプトと同じ本物のプロンプトの行を、すべて飛ばすと、返答のテキストが出る前に質問を止め、同じ文を送り直したとき、止めた質問の行も飛ばし、その前の往復の返答を返してしまう。その返答は、止めた往復の `turn_id` でもう一度保存される。トランスクリプトに今のプロンプトがあれば、それは最も新しい行である。割り込みの印や返答より前にある同じテキストの行は、前の質問である。
  - ファイルは最後の 5 MB までしか読まない（末尾から seek する）。失敗（パスがない、ファイルを読めない、構造が想定と違う）はすべて「前の回答なし」として扱い、`audit.log` に `{"hook": "UserPromptSubmit", "stage": "transcript_unreadable", "reason": "<短い理由>"}` を書いて続ける。入力に `transcript_path` がないときも、同じように記録する（`"reason": "no transcript_path"`）。トランスクリプトは取り戻すための材料にすぎず、これでフックを失敗させてはならない。
  - 回答は `turn_id_<session>.txt` の turn_id（1 つ前の往復。ファイルがないときは新しい UUID4 で、それはファイルに書かない）で、通常のチャンク分割（全文に `purify_text` をかけてから `[claude]` / `[claude i/N]`）を通して保存する。Stop フックがすでに保存していれば、チャンクは同じものになり、同じ `turn_id` の中での完全一致の確認（§5.4）がすべてのチャンクを飛ばすので、二重には保存されない。セッションの turn_id のファイルがないとき（30 日の後片付けで消えた場合など）は、トランスクリプトから見つけた回答を、Stop フックがすでに自分の turn_id で保存していることがある。新しい turn_id で保存する前に、このフォルダの DB に、同じ `session_id` で、回答から作る最初のレコードと本文が同じ記録があるかを確かめ、あればその回答は保存しない。DB が読めないときは保存する: 失うより重なるほうがよい。（つなぐ形ではこのフォルダの DB を使わないので、今までどおり送る。）
  - **実測した入力**: Pro 版と Free 版の監査ログで調べた UserPromptSubmit の入力は、どれもキー `session_id, transcript_path, cwd, scratchpad_dir, prompt_id, permission_mode, hook_event_name, prompt`（+ `session_title`）を持ち、`last_assistant_message` を持つものはなかった。トランスクリプトの行は、上に書いたとおり `type`、`isSidechain`、`message.role` / `message.content` を持つ。

> **⚠️ 理由**: Claude Code は UserPromptSubmit の入力に `last_assistant_message` を決して送らない。手順 2 がそこから読もうとすると、Q-A 契約の「回復経路」は一度も動かず、Stop フックが動かなかった返答（中断したターン、クラッシュ）は DB にも `audit.log` にも残らない。

- **画像だけの質問**: `_extract_text()` が何も返さない（質問が画像だけ）ときも、**新しい** `turn_id` を作って `turn_id_<session>.txt` に書く。飛ばすのは `[user]` の保存だけ。そうしないと、画像への返答が 1 つ前の質問の `turn_id` で保存され（Stop フックはファイルを消さない）、関係のない往復の一部として出てしまう。
- **JSON として読める入力**: `_extract_text()` が文字列の `prompt` をマルチモーダルの配列として扱うのは、**空でない JSON 配列として読め、すべての要素が文字列の `type` キーを持つオブジェクトであるときだけ**（`[{"type":"text",…},{"type":"image",…}]`）。それ以外はユーザーが入力した文章なので、そのまま返す。JSON として読める文章（`[1, 2, 3]`、`["apple", "banana"]`、`[]`、`[{"id": 1}]`）も同じ。JSON 配列として読める文字列をすべてマルチモーダルの配列として扱うと、そのような配列だけの質問は空になり、検索もされず、DB にも保存されない（`audit.log` にだけ残る）。マルチモーダルの配列の文は `_strip_images(payload)` が取り出す。`type` が `"text"` の部分の `text`（と、ただの文字列の部分）を `\n` でつなぎ、画像とほかの部分は捨て、文が残らなければ `""` を返す。文字列はそのまま返す。`--save-claude-turn` も、`last_assistant_message` が配列のときにこれを使う。

- **保存拒否と資格情報**: 監査の行・検索・DB より前に、`n3memorycore/exclusion.py`（標準ライブラリと `paths` だけを使う）が、次の場合にそのターンを除く。(a) 発言が日本語・英語の明示的な保存拒否（`この会話の保存はやめてください`、`覚えないでください`、直線・曲線どちらのアポストロフィの `Please don’t save this reply`、`off the record`。Unicode の改行で区切られた指示も含む）。保存に触れるだけの質問や依頼は拒否にしない（`この関数は結果を保存しないで返すように直して`、`Why does the hook never save the reply when the server is down?`）。拒否と見なすのは、この会話についての指示として句が終わるときだけである: 英語の `don't save it` などは、目的語（`this conversation`、`in your memory`、`please` まで）のすぐあとで文が終わるときだけ拒否で、文が続くもの（`In the test, do not save it to disk`、`Don't log anything to stdout in the hook.`、`Don't save it to the repo, add it to .gitignore.`）は拒否にしない。`off the record`・`オフレコ`・`ここだけの話` は、引用符やかぎ括弧で囲まれた語（`Explain what 'off the record' means`、`『ここだけの話』という表現の意味は？`）、`What does off the record mean?`、語としての言及（`オフレコの判定の正規表現を直して`）は拒否にしない（`これはオフレコでお願いします`、`ここだけの話だけど、` は拒否）。日本語の拒否の句のあとが `、と` や `って`（人の言葉の引用: `メッセージの記録はしないでほしい、とユーザーに言われたら`）のとき、同じ文に `ように` があるとき（`それを保存しないで、メモリ上で処理するように直して`）は拒否にしない。この会話を指す主語（`この会話は`・`これは`・`この件は` など）のない `記録しないで`・`覚えないで` のあとが `、` で、そのあとに別の指示が続くときは拒否にしない（`ログは記録しないで、標準出力に出して`）。主語があるとき、またはあとが頼みの言葉だけのとき（`これは記録しないで、お願いします`）は拒否である。`メモリに`・`記憶に` などの行き先を伴う `残さないで`・`入れないで` と、`は` のない `記録不要`・`保存不要` は、そうした主語と組になったときに拒否とする（`今の内容はメモリに残さないで`、`これは記憶に入れないでください`、`以降の会話は記録不要です`）。`保存もしないで`・`保存はやめて` は、同じ文の前のほうにそうした主語があるとき（`この件は内緒にして、保存もしないで`）、または文がその頼みだけのとき（`保存はやめてください`）に拒否とする。前に別の話題があるときは拒否にしない（`変更は保存しないでね`、`この関数の結果は保存しないでください`）。主語のない `記録しないで`・`覚えないで` も同じである（`エラーメッセージは記録しないでください` は拒否にしない）。主語は、それだけで一つの語であるものに限る: `変更内容` の `内容`、`エラーメッセージ` の `メッセージ` は、この会話を指さない。`忘れて` のあとが `、` で別の指示が続くときは、会話ではなく考えを捨てる指示なので拒否にしない（`それは忘れて、Bでやって`）。`今の` も会話を指す（`今のは忘れて。`）。英語の `forget` は、文の頭の頼みで、`what I (just) said` か、この会話を指す語のあとで文が終わるときだけ拒否とする（`Please forget what I just said`、`forget this conversation`）。`Forget it.`（もういい、の意味）、`Don't forget that the deploy is tomorrow`、`forget this bug, the real issue is X` は拒否にしない。拒否と判定したターンは DB にも `audit.log` にも残らないので、広く当てると、ふつうの依頼が黙って失われる。(b) 発言、またはイベントの文字列（入れ子のオブジェクトのキーと値の組も）に資格情報がある。秘密鍵の見出し、サービスのトークン（`sk-…`、`ghp_…`、`github_pat_…`、`AKIA…`、`AIza…`、Slack の `xoxb-…`・`xoxa-…`・`xoxp-…`・`xoxr-…`・`xoxs-…`、GitLab の `glpat-…`、Stripe の `sk_live_…`・`sk_test_…`・`rk_live_…`、Hugging Face の `hf_…`、JSON Web Token の `eyJ….eyJ….…`）、置き場所の名前ではない Bearer トークン（`Bearer YOUR_ACCESS_TOKEN_HERE` は記録する）、復号した `user:password` のパスワードが秘密らしい値の `Authorization: Basic <base64>`、秘密らしい値を伴うコマンド行のオプション `--password`・`--passwd`・`--pwd`・`--token`・`--api-key`・`--secret`（`--password Xy7kq2ab`）、URL の中のパスワード（`<scheme>://<user>:<password>@<host>` で、パスワードが秘密らしい値のもの: `postgres://app:S3cretPw9@db.example.com/app`）、`api_key`・`access_token`・`secret`・`secret_access_key`・`password`・`token`（鍵の語は長い名前の終わりにあってもよい: `PGPASSWORD`・`DB_PASSWORD`・`refresh_token`・`GITHUB_TOKEN`。`tokens`・`tokenizer`・`max_tokens` は含まない）・`pass` と `pwd`（それだけで一つの語のときか `_` のあとのときだけ: `DB_PASS`・`MYSQL_PWD`。`bypass` は含まない）・`パスワード` などに秘密らしい値を代入する形（引用符付きの JSON のキー、バッククォートで囲んだ値を含む）。**秘密らしい値**は、6 文字以上で、数字か記号を含むか、語の中で大文字と小文字が混ざるか、16 文字以上のものである。英字だけの普通の語（すべて小文字、すべて大文字、先頭だけ大文字）で 16 文字未満の値は、説明の文なので秘密としない（`the password: required field is missing`、`api_key: string in the OpenAPI schema` は記録する）。コードの式である値は、秘密らしい値としない: 識別子（`.` でつないだものを含む）のすぐあとに `(` か `[` が続くもの（`hash_password(pw)`、`token_response["access_token"]`、`Optional[str]`）、識別子を `.` で 2 つ以上つないだもの（`settings.SECRET_KEY`、`args.password`）、`None`・`null`・`True`・`False`・`undefined` に `)`・`:`・`,` が続いたもの。鍵の名前と同じ値（`client_secret=client_secret`）、大文字と `_` だけの値（`YOUR_API_KEY`）、ひらがな・カタカナ・漢字を含む値（パスワードではなく文章）も、秘密らしい値としない。コードについての会話にはこうした行が多く、除いたターンは DB にも `audit.log` にも残らないためである。代わりに、コードの式と同じ形のパスワード（`foo(1)`、`abc.def`）は記録される。`:` のあとの値が、3 文字以上の語を大文字で始めて 2 つ以上つないだだけで数字を含まないときは、型の名前であり秘密ではない（`password: SecretStr`、`token: AccessToken`）。実装についての依頼（`この関数は結果を保存しないで返すように直して`）、環境変数の参照、`xxxxxx` のようなダミー値、`API key: 環境変数から読みます` は資格情報にしない。`ok` などの短文は記録する。**どの確かめも、文の長さに比例する時間で終える**: `n3mc-hook` のエントリポイントと `--hook-submit` は、どちらも発言全体とイベントのすべての文字列を判定するので、一致のたびに文を読み直す形（`://` の前のスキームを長さの限りなく読む、拒否の句ごとに文の頭から探し直す）だと、長い貼り付けでフックの上限を超える。20 万字の発言も 1 秒かからずに判定する。
  - 拒否・資格情報の発言: `--hook-submit` は監査の行を書かず（`n3mc-hook` のエントリポイントが Step 0 より前に同じ規則で調べる）、検索も保存もせず、除外を記録する（下記）。通知 `This turn was excluded from memory (a save refusal or a credential was detected).` をつけたプレースホルダーを出し、本文は出さない。
  - **エントリポイントと `--hook-submit` は同じ規則**: どちらも `exclusion.py` の同じ関数で利用者の文を取り出す。`_extract_text()`（文字列、テキスト部分の配列、その配列の JSON 文字列）のあと、先頭の `<system-reminder>` の塊を除く。保存拒否と資格情報は、その文で調べる。イベントのほかの文字列に資格情報があるときも今のターンを除く。ただし `last_assistant_message` は前のターンの応答なので、そこにだけ資格情報があるときは、その応答だけを除き（下の補完の項目）、今の発言は検索し保存する。エントリポイントが文字列の `prompt` だけを調べると、テキスト部分の配列で送られた保存拒否が `audit.log` に残る。`--hook-submit` が発言だけを調べると、イベントのほかの場所の資格情報で監査の行は止まるのに、そのターンは検索され保存される。
  - **除外の記録**: 応答はあとで別のプロセスに届くので、除外はディスクに残す。新しい `turn_id` は `skip-` で始める（`skip-<UUID4>`。この `turn_id` で保存するものはない）。`turn_id_<session>.txt` には同じフォルダの一時ファイルと `os.replace` で書き、書けなかったときは前の `turn_id` がそのまま残るようにする。空のファイル `.memory/skip_<sha256(session_id + NUL + turn_id)>` も作る。`turn_id` が `skip-` で始まるか、`skip_` ファイルがあれば除外なので、どちらか一方が残れば足りる。`turn_id` のファイルを書けないときは、ファイルは前のターンを指したままなので、その `turn_id`（ないときは空の `turn_id`）の `skip_` ファイルも作る。これで Stop のフックと次の補完が、拒否したターンの応答を除く。書き込みに失敗したときは、本文を含めない `audit.log` の行 `{"stage": "exclusion_write_failed", "turn_id_written": …, "marker_written": …, "previous_turn_marked": …}` を書く。何も記録できなかったときは、通知 `The exclusion of this turn could not be recorded (the data folder could not be written), so its reply may still be saved. Check that the N3MC data folder is writable.` を加える。
  - そのターンの応答: `--save-claude-turn`（と Stop のエントリポイント。監査の行より前）が `(session_id, 今の turn_id)` の除外（上記）を見つけて応答を除く。資格情報を含む応答も除く。すでに保存した発言は残る。**応答には保存拒否の判定をかけない**（拒否は利用者の発言についての決まりで、`Don't save it to the repo` や `off the record` の説明を含む応答は保存する）。
  - 前回応答の補完（次の `--hook-submit` が `last_assistant_message` または transcript から行うもの）も、同じ 2 つの規則で除き、出力に通知 `The previous reply was not saved to memory (its turn was excluded, or it held a credential).` を加える。除外したターンの通知は使わない: 今の発言は保存されるので、このターンを指す通知だと、発言が失われたと誤って受け取られる。イベントの `last_assistant_message` をこうして除くときは、エントリポイントはそのキーを除いて監査の行を書く（`raw` と `payload` のどちらにも残さない）。
  - **前回応答の判定は 1 つ**: Stop のエントリポイントと `--save-claude-turn`、`n3mc-hook` のエントリポイント（入力に `last_assistant_message` があるとき）、`--hook-submit` の補完は、同じ関数 `exclusion.reply_excluded(memory_dir, session_id, reply)` で判定する。`turn_id_<session>.txt` が示すターン（ファイルがないときは空の turn_id。ファイルを書けなかったときに印を付けるのはこれである）が除外されているとき、または本文（`_extract_text()` で取るので、文字列でもテキスト部分の配列でもよい）に資格情報があるとき、その応答を除く。エントリポイントが文字列の資格情報だけを見ると、拒否したターンの応答を次の発言に添えたとき、それが `audit.log` に書かれる。turn_id が空のときに補完が確かめを飛ばすと、turn_id のファイルを書けなかった拒否のターンの応答が保存される。この判定はそのセッションのファイルだけを読むので、ほかのセッションには及ばない。
  - 30 日より古い `skip_` ファイルは、`--stop` の後始末が消す。
- **システムの入力は飛ばす**: ユーザー発言が `_SYSTEM_PROMPT_PREFIXES`（`<task-notification>`、`<agent-message from=`、`<system-reminder>`）で始まる場合（バックグラウンド処理の完了通知、サブエージェントの報告、アプリのお知らせなど、ユーザーが打ったものではない入力）は、repair・保存・検索をせず、**新しい `turn_id` も振らない**（その通知への Claude の返答は、今の往復の `turn_id` に入る）。`audit.log` に `{"hook": "UserPromptSubmit", "stage": "skipped", "reason": "system_prompt"}` の行を書き、空の結果（`_No relevant memories found._`）を stdout に出して終わる。ほかのシステムの入力が見つかったら `_SYSTEM_PROMPT_PREFIXES` に足す。**先頭の `<system-reminder>` の塊のあとに利用者の文があるとき**：アプリは、利用者の発言の前に `<system-reminder>…</system-reminder>` の塊を付けて送ることがある（例: デスクトップアプリのサイドチャットの最初の発言）。発言が `<system-reminder>` で始まるときは、先に、先頭に続けて並ぶ `<system-reminder>…</system-reminder>` の塊をすべて取り除き、残りの前後の空白を落とす。残りが空でなく、`_SYSTEM_PROMPT_PREFIXES` のどれかで始まりもしなければ、それは利用者が打った文である。その残りの文をユーザー発言として、いつもどおり repair・保存・検索をし、新しい `turn_id` を振る（保存も検索も、塊を取り除いた文で行う）。残りが空のとき、残りがまたシステムの入力で始まるとき、閉じタグ `</system-reminder>` がないときは、今までどおり飛ばす。
- ポートが別のフォルダのサーバーのときは §3「ポートが別のフォルダのサーバーのとき」に従う（保存は直接、検索はしない）。

### `--save-claude-turn`（Stop フック専用ヘルパー）

```bash
echo '{"session_id":"...","stop_hook_active":true,"last_assistant_message":"Claude の応答テキスト"}' | n3mc --save-claude-turn
```

Stop フックと同じ JSON を stdin から読み取り、`last_assistant_message` を抽出して全文に `purify_text` をかけ、そのあと `chunk_text(max_chars=400, overlap=40)` で分割し、各チャンクを `[claude]` / `[claude i/N]` レコードとして HTTP `/buffer` 経由で単一プロセス内で保存する。`turn_id` は `~/.n3mc/.memory/turn_id_<session>.txt` から読み取る（直前の `--hook-submit` がユーザー発言を保存した際に書き込んだもの）。**保存のあとも turn_id のファイルは消さない**（次の UserPromptSubmit が上書きする）。同じ質問の中で Stop が 2 回来ても（バックグラウンド処理の通知への返答など）、同じ往復の完全一致の判定で二重保存が止まる。ファイルが無ければ新しい UUID4 turn_id を生成する。**turn_id のファイルは、設定の読み込みとサーバーの確認（`ensure_server`）より前に読む**。サーバーの起動や入れ替えには最大 60 秒ほどかかることがあり、その間に次の発言のフックが同じファイルに新しい turn_id を書くと、この返答が次の往復の turn_id で保存されてしまう。`n3mc-stop-hook` エントリポイント（`n3memorycore/n3mc_stop_hook.py`）のみが呼び出すサブコマンドであり、AI が手動で実行する必要はない。

**長い発言・返答でフックの上限を超えない。** `--hook-submit` と `--save-claude-turn` は、プロセスの開始からの経過時間を測る。60 秒を過ぎたら、その発言の残りのチャンクは、埋め込みなしで SQLite に直接書く（サーバーが使えないときと同じ直接の書き込み、`_buffer_direct`）。そう書いたチャンクの数を stderr に 1 行出し、知らせは出さない。ベクトルは、次のターンからの修復が付ける。チャンクを 1 つずつ埋め込むと、数十万字の発言では 120 秒の上限を超え、まだ送っていないチャンクは `audit.log` にしか残らないためである。つなぐ形では、今までどおり接続先のサーバーに送り続ける。手動の `--buffer` は変えない。

> **補足: 専用サブコマンドを使う理由**
> なぜ `--buffer -` でなく専用サブコマンドなのか — Stop フック自身が JSON エンベロープを読むために stdin を消費するため、`--buffer -` を使うと stdin の二重消費になるか、チャンクごとに subprocess を立ち上げる必要が生じる（N 回呼び出し）。`--save-claude-turn` はチャンク化された保存をすべて単一プロセス内で順序通り実行し、常駐サーバへの HTTP keep-alive を 1 本で共有する。下記「1ターンあたりの合計サブプロセス数」での「buffer」とはこの呼び出しを指す。

### レスポンス形式

```json
// POST /buffer・/repair 成功時
{"status": "ok", "count": <保存した件数（/buffer）または実際に変更した件数（/repair）>}

// POST /buffer 保存しなかったとき（空、または完全一致）
{"status": "skipped", "count": 0, "reason": "empty" | "exact_duplicate"}

// POST /search 成功時
{
  "results": [
    {"id": "...", "content": "...", "score": 0.8523, "timestamp": "...", "turn_id": "...", "weak": false},
    ...
    {"id": "...", "content": "...", "score": 0.4120, "timestamp": "...", "turn_id": "...", "weak": true}
  ],
  "pairs": {"<turn_id>": [{"id": "...", "content": "...", "timestamp": "..."}, ...]},
  "pairs_omitted": {"<turn_id>": <pair_max_chars で省略した分割の数>}
}

// "weak": 最低件数の補充で足した弱い候補は true（§5「検索結果の絞り込みと
// 並べ替え」の手順 7）。"weak": false の行がすべて先に並び、弱い候補はその後に来る。
// この項目を見ないクライアントには、弱い候補はリストの最後の普通の結果に見える。

// GET /list 成功時
{
  "records": [
    {"id": "...", "content": "...", "timestamp": "...", "agent_name": "..."},
    ...
  ],
  "total": <件数>
}

// エラー時（共通）
{"status": "error", "message": "<エラー内容>"}
```

---

## 5. 運用プロトコル（全自動保存 & Active RAG）

> **宛先の区別**: 以下の指示は **【AI行動指針】**（Claude自身への指示）と **【実装仕様】**（プログラムとして実装する処理）に分類される。本節は次の 4 つのサブセクションに分かれる：
> - **5.1 完全記録契約** — 「何が必ず保存されるか」の不変条件（6 項目）
> - **5.2 フック自動化フロー** — UserPromptSubmit / Stop の実行モデルと処理順
> - **5.3 AI 行動指針** — Claude 自身が遵守する利用ルール
> - **5.4 実装仕様の詳細** — その他のサーバ／フック実装上の規定

### 5.1 完全記録契約

N3MC は「完全保存」を謳う製品である。フックの書き込み経路は以下の6つを必ず守る。

1. すべてのユーザー発言、およびすべての Claude 回答は**一字一句、切り捨てなく**記録される。「Claude 回答」は、そのターンの Claude の最後のメッセージである（それより前のメッセージ、ツールの呼び出しとその出力は含まない）。例外は 3 のものである。
2. 長文は `chunk_text`（max_chars=400、overlap=40、段落→文→ハード窓の優先順位）で重複付きチャンクに分割される。各チャンクは単一なら `[user]` / `[claude]`、複数なら `[user i/N]` / `[claude i/N]` とタグ付けされる。
   - **文の終わり**: 文は、`.` `!` `?` のあとに空白が続くところ、**または** `。` `！` `？` のところ（空白は不要）で終わる。ASCII の記号だけだと、空行のない日本語の文章は 400 字のハード窓まで落ち、文の途中で切られてしまう。
   - **重なりは語の先頭から始める**（`_overlap_tail`）: 前のチャンクの末尾 40 字（収まらなければ収まる長さ）を重なりにする。その切れ目が ASCII の語の途中に落ちるとき（切れ目の前後の文字がどちらも ASCII の英数字か `_`）だけ、末尾をその中の最初の空白のあとから始める。末尾に空白がなければ（日本語、中国語の文など）、末尾はそのままにする。理由: 文字数だけで切ると、英語のチャンクの多くが語の断片（`ation of the …`）で始まる。断片は 1 つの語として全文検索の索引に入るが、どの質問にも当たらない。
   - **長さの上限**: どのチャンクも、重なりと区切りを含めて `max_chars` 字を超えない。前のチャンクの末尾 40 字、区切り、次の部分を足すと `max_chars` を超えるときは、末尾を収まる長さまで縮める（部分だけでチャンクが埋まるときは末尾を付けず、区切りも付けない）。`max_chars` より長い部分はハード窓に回し、その窓も `max_chars` 字以下にする。理由: 末尾を確かめずに足すと、`chunk_text('x' * 10 + '\n\n' + 'y' * 400)` が 412 字のチャンクを返す。1 字がおよそ 1 トークンになる日本語では、チャンクが埋め込みモデルの入力上限（512 トークン）に近づき、超えた部分は埋め込まれない。
   - **「一字一句」の範囲**: メッセージのすべての文字が、順番どおりにどれかのチャンクに入る。チャンクの境目はバイト単位で正確ではない: 段落は前後の空白を除いて 1 つの空行（`\n\n`）でつなぎ直し、文は 1 つの空白でつなぎ、隣り合うチャンクは最大 40 字の重なりを共有する。そのため、チャンクをつなげても段落や文の間の元の空白は再現されない。生の入力は `audit.log` に残る。
3. **長さフィルタなし、スキップパターンフィルタなし**（除くのは §4.5「保存拒否と資格情報」のターンだけ）（「ok / yes / thanks」等の無言ドロップもしない）。**複数行コードブロックは文書設計に従い `[code omitted]` に置換される**（チャンク分割の前にメッセージ**全体**に 1 回かける — §5.4）——N3MemoryCore は会話テキストを記録する製品であり、ソースコードは記録対象外。これが唯一の文書化された例外で、会話記録のみが対象。インラインコード（`...`）はそのまま保持。
4. `~/.n3mc/.memory/audit.log` に追記専用 JSONL の監査ログを書き込む。これは他のどの処理よりも先に実行されるため、失敗しようがない最後の砦。すべてのフック呼び出し（UserPromptSubmit + Stop）は 1 件の JSON レコード `{"ts", "hook", "raw", "payload"}` を残す。**`audit.log` を読めるのはユーザーだけにする**（コードブロックや認証情報を含む、すべての発言の生の文が入るため。同じフォルダにはデータベースもある）: ログを書くもの（2 つのフックと `n3mc` の `_audit`）は、どれも `paths.append_audit_line` で追記する。この関数はログを `0600` で作り、`~/.n3mc` と `~/.n3mc/.memory` を `0700` に保つ。以前の版が作ったフォルダ、`audit.log`、`audit.log.1` からは、書き込みのたびにグループとその他のビットを外す（POSIX）。`chmod` の失敗は無視する（書き込みは続ける）。
5. 埋め込みサーバーへの HTTP POST が失敗した場合、書き込みは `_buffer_direct`（埋め込みなしで SQLite に直接 INSERT、次回 `--repair` で再インデックス）にフォールバックする。無言のドロップは禁止。すべての失敗経路はフォールバックで成功するか、または stderr へ出力する。
6. 画像のみのプロンプトでも、repair・Claude 回答保存・search・監査ログ記録はすべて実行され、新しい `turn_id` も作られる。Step 4（ユーザー保存）のみ、保存すべき本文がないためスキップする。

### 5.2 フック自動化フロー

> 上記「完全記録契約」を実現する具体的な実行モデル。`audit.log` 書き込みは常に Step 0 として最初に走る（契約 4 を担保する最後の砦）。

- **【自動化】修復・検索・会話の自動保存**: `UserPromptSubmit` フック（`n3memorycore/n3mc_hook.py`、エントリポイント名 `n3mc-hook`）はまず **Step 0 — 監査ログ（常に最初）** を、フックのプロセス内で行う: すべてのフック呼び出しは、他の処理に先立って追記専用 `~/.n3mc/.memory/audit.log` に JSON レコード `{"ts", "hook", "raw", "payload"}` を 1 件追加する。これは他のどの処理よりも前に書かれる「最後の砦」としての権威ある生ログであり、後続が全滅しても原文だけは残る。続いて `n3mc --hook-submit` を呼び出し、単一プロセス内で以下を実行する（`--hook-submit` はこのレコードを書かない。書くのは `stage` を持つ段階の記録だけ）。続けて：`--repair`（未ベクトル化修復。1 ターンに最大 200 件、§3.5）、`--buffer`（Claude の直前の回答を **`transcript_path` から読み**（§4.5 `--hook-submit`）、全文保存する — 全文に `purify_text` をかけてから `chunk_text(max_chars=400, overlap=40)` で分割し `[claude]` / `[claude i/N]` で保存。保存済みのチャンクは完全一致の判定で飛ばされる）、`--search`（記憶取得）、`--buffer`（ユーザー発言を全文保存する — メッセージ全体に `purify_text` をかけてから分割し `[user]` / `[user i/N]` で保存）。**長さフィルタなし、スキップパターンフィルタなし**：空でない入力はすべて一字一句記録される。Claude Code が画像+テキストのプロンプトを渡す場合、`prompt` フィールドが JSON 配列になる場合がある。`_extract_text()` は `type=="text"` の部分のみを抽出する（この配列として扱うのは、`type` キーを持つオブジェクトの配列だけ。JSON として読める入力はそのまま残す — §4.5）。**検索と描画（Step 3）で例外が起きても、Step 4 は行う**: 例外を捕まえて `_(memory search unavailable: <例外の型>)_` を出し、新しい `turn_id` を書いて質問を保存する。そうしないと、質問が保存されず、次の返答が 1 つ前の往復の `turn_id` で保存される。結果が空（画像のみのプロンプト）の場合でも、repair・Claude 回答保存・search・新しい `turn_id`・監査ログ記録は実行され、Step 4（ユーザー保存）のみ、記録すべき本文がないためスキップする。生のマルチモーダルペイロードは `audit.log` に捕捉される。
- **【実装仕様】フック内のサブプロセス実行方式（変更禁止）**: `n3memorycore/n3mc_hook.py` および `n3memorycore/n3mc_stop_hook.py` 内のサブプロセス呼び出しは **`subprocess.run`（同期・ブロッキング）** を使用し、各コマンドの完了を待ってから次を実行せよ。`Popen`（非同期・ファイアアンドフォーゲット）を使用してはならない。**理由**: `--repair` → `--search` には実行順序の依存関係がある（修復が完了しないと検索が不完全になる）。また `--search` の結果が stdout に出し終わる前に Claude へ制御が戻ると、検索結果が読めない。速度向上を目的とした非同期化は、データの整合性と検索精度を破壊する。なお、FastAPI サーバーの起動（§3 Clean CLI）のみ `Popen` を使用する（起動完了を待つ必要がないため）。
- **【自動化】Claude の回答の自動保存**: `Stop` フック（`n3memorycore/n3mc_stop_hook.py`、エントリポイント名 `n3mc-stop-hook`）はまず Step 0 の監査ログ記録を書き（プロセス内で実行）、続いて以下の 2 つの同期サブプロセスを順番に呼び出す:
  1. `python -m n3memorycore.n3memory --save-claude-turn`（stdin = Stop フックの JSON）— `last_assistant_message` をチャンク化保存する。`[claude]` / `[claude i/N]` プレフィックス、既存の turn_id を引き継いで Q-A pairing を維持する。長さフィルタは適用せず、空でない回答はすべて記録する。**ここで `--buffer -` を使ってはならない**: Stop フックが既に stdin を audit.log 書き込みのために消費している。
  2. `python -m n3memorycore.n3memory --stop` — AI 行動指針の用意と旧 memory_context の片付け（§4「`--stop` フック仕様」参照）。

  1ターンあたりの合計サブプロセス数: `UserPromptSubmit` × 1（`--hook-submit`）+ `Stop` × 2（`--save-claude-turn` + `--stop`）= 3 回。
- **【実装仕様】未ベクトル化データの検出**: `memories` テーブルに存在するが `memories_vec` **または** `memories_fts` に存在しないレコードを未インデックスデータとして検出する（両インデックスを確認する。`m.rowid NOT IN (SELECT rowid FROM memories_vec)` と書き、`memories_fts` も同じ形にする。**`memories_vec` との LEFT JOIN にはしない**。結合の中では、sqlite-vec は vec0 の表を `memories` の 1 行ごとに引く。ファイルの DB では 1 件あたり約 0.5 ms かかるので、確認の時間が件数に比例して伸びる(1,600 件で 0.5 秒、2 万件で約 10 秒)。`--hook-submit` は発言のたびに `/repair` を呼ぶので、直すものがなくても毎回の発言がそれだけ待たされる。`NOT IN` の副問い合わせは 1 回だけ読まれる。1,600 件で 3.6 ms になり、見つかる行は結合と同じ）。vec が欠損するレコードに対して埋め込みを生成し、fts が欠損するレコードに対して FTS に再挿入する（`memories_fts` に入れ、`memories_fts_bi` の行もなければそこにも入れる）。また、初回実行時のみ FTS 句読点クリーニング（§3「FTS 句読点除去」参照）を実行する。修復件数が1件以上の場合のみ警告を出力する（`n3mc --repair` は件数が 1 以上のときだけ stdout に `Repaired N record(s)` を出し、0 件のときは何も出さない。`--hook-submit` は stderr に `N3MC: Repaired N record(s)` を出す）。**件数**: `/repair` の応答の `count` と警告の件数は、この呼び出しで実際に変更したレコードの数（FTS の行を清掃または再挿入した、ベクトルを追加した）。調べたが変更しなかったレコード（埋め込みを計算できず、FTS の行はすでにある）は数えない。調べたレコードをすべて数えると、埋め込みモデルが使えない間、呼び出しのたびに `Repaired N record(s)` と報告しながら 1 件も修復しないことになる。**修復が 2 つ同時に動くとき**：埋め込みは書き込みのトランザクションの外で計算する（§3.5「埋め込みの間は書き込みのロックを持たない」）ので、2 つの修復（2 つのチャット、フックと `--repair`）が同じ行を選ぶことがある。各バッチの書き込みは `BEGIN IMMEDIATE` の中で行い、行ごとに、その中で `memories_fts` の行と `memories_vec` の行がもうあるかを確かめ直し、まだないものだけを入れる。これがないと、後の修復が `UNIQUE constraint failed on memories_vec primary key` で失敗する（記録は失われない）。
### 5.3 AI 行動指針

- **【AI行動指針】全自動保存**: 全会話はフック（UserPromptSubmit / Stop）により自動保存される。Claude が自分で判断して `--buffer` を手動呼び出しする必要はない。**空でないユーザー発言と、Claude 回答（そのターンの最後のメッセージ）はすべて、一字一句、切り捨てなしで記録される。ただし、§5.1 の 3 の置き換えと除くターンは除く。** 長さフィルタ（`len(text) >= 10` / `>= 3` のようなもの）は**ない**。スキップパターンフィルタ（`_SKIP_PATTERNS`、「ok / yes / thanks」定型応答フィルタのようなもの）も**ない**。`ok` や `yes` のような短い応答も他と同様に記録される。
- **【AI行動指針】確定報告の沈黙**: 保存成功時は報告や挨拶を一切行わず、沈黙を守れ。
- **【AI行動指針】Active RAG**: 知識不足時、自発的に `--search` を実行せよ。`permissions.allow` により自動承認済み — 確認不要。
- **【AI行動指針】想起時の明示**: `--search` の結果を**実際に応答に活用した**（以前保存された情報を想起して答えた）場合は、返答冒頭にユーザー言語で一言そえよ。例:「前回の回答がメモリに保存されています。」「以前の会話から該当情報を取り出しました。」／英語なら "Pulling this from earlier memory in this session."。**関連メモリが無かった / 取得内容を実際には使わなかった場合は告知しない。** 「検索した」ことではなく「想起した」ことだけを述べよ。これにより、ユーザーは記憶レイヤが生きていることを毎ターン視認できる。
- **【AI行動指針】記憶コンテキストの読み方**: 毎ターンの記憶は UserPromptSubmit フックの出力（`# Recalled Memory Context`）として入る。`## Top matches` を先に読み、Q-A の往復は補助として使う。同じ内容の版が複数あれば `saved` が新しいほうが今の版。往復が省略されていて全文が要るときは、省略の行にある `--show-turn` を実行する。`> ⚠️ N3MC notice:` があればユーザーに伝える。
- **【AI行動指針】弱い候補**: `## Possibly related (weak matches — may be unrelated)` の下の記録は関連度の下限を通っておらず、検索が空にならないように足しただけのもの。質問に実際に関係があるときだけ使う。関係がなければ無視し、触れない（「関係のない記憶が見つかった」とも言わない）。

### 5.4 実装仕様の詳細

- **【実装仕様】致命的故障の警告**: DB書き込み失敗、またはINSERT後にDB件数が変化しない場合のみ以下を強調表示せよ:
  > ⚠️ 物理保存に失敗。現在の記憶は失われる可能性があります。

  プログラムが出す（stderr に書く）のは、この日本語の文である。行動指針ファイルのひな形（§4、`## Fatal-Failure Warning`）の文は英語のままとし、変えない。

  直接の保存（`_buffer_direct`）も失敗したときは、あわせて `_notify('save_failed', "A record could not be saved (<ErrorType>: <message>). Current memories may be lost; if it happens again, check that no other program holds the memory database.")` を呼び、次の検索の出力に出す（フックの stderr の警告は誰も読まない）。**消すとき**: 保存が `ok` か `skipped` で終わったら、サーバー経由（`/buffer`、`_save_record`）でも `_buffer_direct` でも `_clear_notice('save_failed')` を呼ぶ。（`_buffer_direct` の成功でしか消さないと、直接の保存が 1 回失敗したあと、サーバー経由の保存が成功しても、知らせが 1 日 1 回ずっと出る。）
- **【実装仕様】文脈注入（stdout のみ）**: `--search` の結果は **stdout に `print()` で出力**せよ。UserPromptSubmit フックの stdout は Claude Code がそのターンのコンテキストに入れる。stdout 出力がないと Claude が検索結果を認識できず、記憶があるにもかかわらず「記憶にありません」と応答する原因になる。**`memory_context.md` などのファイルには書かない**（§4「memory_context.md の廃止」）。
- **【実装仕様】毎回の出力（劣化状態も必ず出す）**: `cmd_search` は呼び出されるたびに、結果に関わらず stdout に必ず出力せよ。失敗パスでは「劣化状態を示すプレースホルダー」を出し、記憶層の状態を Claude に見えるようにする:
  - **空クエリ**（画像のみのプロンプト、または `--search ""`）→ `# Recalled Memory Context\n\n_No relevant memories found._\n`。
  - **サーバ不通 / `/search` が非 2xx エラー** → `# Recalled Memory Context\n\n_(memory search unavailable: <reason>)_\n`。
  - **ポートが別のフォルダのサーバー** → §3 の文面。
  - **検索成功** → レンダリング済み markdown（Top matches、弱い候補があればその見出し、Q-A exchanges の順。§5「Q-A ペアリング契約」5）。
  - どの場合も、出す知らせ（§3「知らせ」）があれば、見出し `# Recalled Memory Context` の直後（検索結果では `Search query:` の行の直後）に入れる。
- **【実装仕様】stdin 入力**: `--buffer` は引数の代わりに `-` を指定すると標準入力からテキストを読み取る（例: `cat file.txt | n3mc --buffer -`）。ただし Stop フック（`n3memorycore/n3mc_stop_hook.py`）内では `--buffer -` を使用してはならない。Stop フック自身が stdin から Claude Code の JSON を受け取るため、二重消費になり壊れる。オプションで `--agent-id NAME` 引数を指定すると、レコードの **`agent_name`**（表示名）を設定できる（例: `n3mc --buffer "テキスト" --agent-id "claude-code"`）。名前に反して `local_id` は設定しない。名前は互換のために残している（§3.7）。手で実行した `--buffer` は、文を**1 件の記録**として保存する。分割せず、`[user]` / `[claude]` の接頭辞も `turn_id` も付けない。
- **【実装仕様】複数行コードブロックは `[code omitted]` に置換される**: 複数行コードブロック（```...```）は文書設計に従い `[code omitted]` に置換される——N3MemoryCore は会話テキストを記録する製品であり、ソースコードは記録対象外。インラインコード（`...`）はそのまま保持。コード以外の会話テキストは長さフィルタ／スキップパターンフィルタなしで一字一句保存される（上記「完全記録契約」参照）。`purify_text` / `_purify` は閉じた複数行フェンスのみを置換し、インラインコードと未閉フェンスは触らない。
  - **フェンスの定義**: 開きのフェンスは、行頭（空白 3 つまで）に 3 つ以上続くバッククォートと、任意の情報文字列（バッククォートを含まない）だけがある行である。閉じのフェンスは、開きと同じ数以上のバッククォートだけがある行である（前後の空白は可。行末の `\r` も空白として扱う）。開きの行から、そのあとで最初に来る閉じの行までを `[code omitted]` の 1 つに置き換える（閉じの行のあとの改行は残す）。文の途中の `` ``` ``（行頭にないもの）と、コードの中の、開きより短い `` ``` `` の行は、フェンスとみなさない。閉じが来ない開きの行は置き換えず、地の文として残し、その次の行から探し続ける。`~~~` のフェンスは扱わない。**本文の長さにほぼ比例する時間で処理する**: 閉じのない開きの行ごとに本文の終わりまで読み直す形にはしない。その形では `"```x
" * 16000`（80 KB）に約 30 秒かかり、長さの 2 乗で伸びるので、フックの上限（120 秒）を超えうる。閉じが見つからなかった開きのうち最も短いバッククォートの数を覚えておき、それ以上の数の開きでは探し直さない（あとの行ほど閉じの候補は減るだけなので、結果は変わらない）。
    > **⚠️ 理由**: 行の位置を見ずに、次に現れる `` ``` `` で閉じると、地の文の `` ``` `` が開きになって地の文が `[code omitted]` に置き換えられ、コードが残る。コードの中に `` ``` `` があると、そこで閉じたことになり、2 つのブロックの間の地の文が消える。
  - **メッセージ全体を purify してから分割する**: ユーザー発言と Claude の回答のどちらも、`purify_text` を **`chunk_text` の前に全文に 1 回**かける。先に分割してから各チャンクを purify すると、チャンクをまたいで分かれたフェンスや、40 字の重なりで繰り返された閉じフェンスが間違った開きフェンスと組になり、2 つのコードブロックの間の文章が `[code omitted]` に置き換えられて失われ、2 つ目のブロックのコードが保存されてしまう。また、400 字より長いコードブロックはフェンスが別々のチャンクに入るので、そのまま保存されてしまう。`/buffer` と `_buffer_direct` でのレコードごとの purify は残す（手動の `--buffer` のため。全文に一度かけたあとは組になるフェンスが残らないので、フックのレコードには何も変えない）。
- **【カスタマイズ】言語ローカライズ**: 該当なし。完全記録契約により `_SKIP_PATTERNS` は**なく**、フックフィルタ層に言語依存の対象は存在しない。
- **【実装仕様】重複排除と HTTP 失敗時フォールバック**:
  - 保存を飛ばすのは**完全に同じ文**だけ（`check_exact_duplicate(conn, content, turn_id=...)`）。`turn_id` があるときは**同じ `turn_id` の中だけ**で比べる。`turn_id` がないとき（手動の `--buffer`）は全体で比べる。`/buffer` と `_buffer_direct` の両方で同じ規則。
  - **書き込みの中でもう一度確かめる**：上の確認は埋め込みの前に行うので、重複ならモデルを呼ばずに済む。それでも、同じターンの同じ文の保存が同時に 2 つ届くことはある（タイムアウトの後にやり直したフック、`/buffer` と `_buffer_direct` が同時に）。その 2 つはどちらも上の確認を通る。そこで、どの保存の経路（`/buffer`、`_buffer_direct`）も、`core/database.py` の `insert_memory_once(conn, id, content, timestamp, owner_id, turn_id=..., insert_memory のほかの引数)` を通して書く：開いているトランザクションがあればコミットし、`BEGIN IMMEDIATE`（書き手は一度に 1 つ。接続の busy timeout の 10 秒まで待つ — `get_connection` は `sqlite3.connect(db_path, check_same_thread=False, timeout=BUSY_TIMEOUT_SECONDS)` で開く。`core/database.py` の `BUSY_TIMEOUT_SECONDS = 10`）、`check_exact_duplicate` をもう一度行い、重複ならロールバックして `None` を返す — 最初の確認と同じに伝える（`/buffer` は `{"status": "skipped", "count": 0, "reason": "exact_duplicate"}`）。重複でなければ `insert_memory`（コミットする）を呼んで rowid を返す。（これがないと、そういう 2 つの保存がどちらも行を書く。）
  - **類似度（cos_sim）による重複排除は行わない。** cos_sim ≥ 0.95 の記録があるときに新しいほうを捨ててはならない。multilingual-e5 では、形のそろった長い返答の分割どうしや、ほぼ同じ文の設定の新版と旧版が 0.95 前後になり、「同じ内容の新版」と「形の似た別の内容」を区別できない。その結果、約 2,000 字・12 項目の設定を保存すると分割の 1 つが残らない、設定を作り直すと新しい版の一部が欠ける、ということが起き、完全記録契約が破れる。新しい版を優先したいときは、消さずに検索の並べ替えで扱う（§5「検索結果の絞り込みと並べ替え」）。
  - **全体で比べないのは**、作り直した設定のうち変えていない分割が旧版と全く同じ文になり、全体で比べると新しい版の往復が欠けるため。
  - 埋め込みサーバーへの HTTP POST 失敗時（サーバー停止・タイムアウト・非 2xx）: 書き込みは `_buffer_direct()` にフォールバックし、埋め込みベクトルなしで直接 SQLite に INSERT する。欠損した vec インデックスエントリは次回の `--repair` で修復される。**無言のドロップは禁止**：すべての失敗経路は `_buffer_direct` で成功するか、stderr へメッセージを出力する。Step 0 の監査ログと組み合わせて、ユーザー発言と、フックに届いた Claude の回答が失われないことを保証する。Claude の回答は Stop フックで、Stop が動かなかったときは次の質問でのトランスクリプトの読み取り（§4.5）でフックに届く。どちらのフックも動かない回答（例: Stop が飛ばされたまま Claude Code を閉じる前の最後の返答）は保存されない。
- **【実装仕様】HTTP タイムアウト**: `_post()` はサーバーへの HTTP リクエストに 30 秒のタイムアウトを使用する。CPU での埋め込み推論が高負荷時に 4〜5 秒かかる場合に対応するため。
- **【実装仕様】そのほかの待ち時間**: `/health` と `/shutdown` のリクエストは 5 秒でタイムアウトする。サーバーに停止を頼んだあとは、ポートが空くまで最大 15 秒、0.3 秒おきに確かめる。終わらせる必要のあるプロセスは `terminate()` し、5 秒待ってから `kill()` する。`/shutdown` は先に応答を返し、0.3 秒後にプロセスを終える。PID ファイルは、止めたプロセスの番号がまだ入っているときにだけ消す。uvicorn は `log_level='error'` で動かす。
- **【実装仕様】`turn_id_<session>.txt` のファイル名**: `<session>` は、フックの `session_id` のうち `[a-zA-Z0-9_-]` 以外の文字をすべて `_` に替え、先頭 64 文字に切ったものである。この値はフックの JSON から来るので、そのままファイルシステムに渡してはならない（パスの区切りが入っていると `.memory/` の外に出る）。これで値が変わった、または切られたときは、`-` と、`session_id` 全体（UTF-8）の SHA-256 の 16 進の先頭 16 文字を後ろに足す。足さないと、同じ文字列になる 2 つの id（`chat.alpha` と `chat_alpha`、先頭 64 文字が同じ 2 つ）が 1 つのファイルを使い、返答がほかのセッションの質問と組まれる。その文字だけでできていて 64 文字以下の id（ふつうの UUID）は、これまでどおりの名前のままである。
- **【実装仕様】audit.log の `raw`**: `{"ts", "hook", "raw", "payload"}` のうち、`raw` は stdin の**先頭 4,096 文字だけ**である。`payload` は、読み取った JSON の全体である（下の「audit.log の大きさと中身」が言う全文は、`payload` に入る）。stdin が JSON でないときは、`payload` を `{"raw": <stdin の全体>}` にする。`raw` にも全体を書くと、ログがほぼ 2 倍の速さで増える。記録は `json.dumps(record, ensure_ascii=True)` で書く（`ensure_ascii=False` だと、単独サロゲートを含む入力（JSON の `"\ud83d"` のようなエスケープから読み取られたものなど）で書き込みが `UnicodeEncodeError` になり、行が残らない）。
- **【実装仕様】作られた直後の config.json の読み方**: 排他的な作成は、先にファイルを作り、少しあとで中身を書く。そのため、同時に始まった 2 つ目のフックが、空のファイルを読むことがある。`_read_config_file()` は、**ファイルの更新時刻が 2 秒以内のときに限り**、0.05 秒おきに最大 20 回読み直す。それより古いファイルが読めなければ、すぐに失敗にする（`config_unreadable`）。これがないと、最初のターンの 2 つ目のフックが `config_unreadable` を知らせ、そのターンを一時的な ID で保存する。
- **【実装仕様】フックの入口の終了ステータス**: `n3mc_hook.py` は `--hook-submit` の終了ステータスで終わる。`n3mc_stop_hook.py` は `--save-claude-turn` の終了ステータスで終わる（`--stop` の結果は使わない）。
- **【実装仕様】`/buffer` が 200 でエラーを返すとき**: INSERT のあとで記録の件数が増えていなければ、`/buffer` は HTTP 200 で `{"status": "error", "message": "record count did not change after INSERT"}` を返す。CLI は、`status` が `error` の応答を HTTP の失敗と同じに扱い、`_buffer_direct` に切り替える。
- **【実装仕様】`/search` の結果の行が持つ項目**: 応答例にあるキー（`id, content, score, timestamp, turn_id, weak`）のほかに、どの行も `agent_name`、`session_id`、`filter_score`、`cos_sim`、`keyword_relevance` を持つ。表示は `agent_name` を読む。これがない行は、エージェントが `-` と表示される。`score` が同じ行は、`(score, timestamp, id)` の降順で並べる。
- **【実装仕様】ensure_server() 競合起動待機**: PID ファイルの番号のプロセスが**このフォルダのサーバーだと確かめられたとき（別プロセスが起動中）だけ**、最大 60 秒（時計で測る。§3「サーバーの起動」の 7）待機する。それでもまだ起動中なら（初回のモデルダウンロードは 2〜10 分かかる）、このコマンドはサーバーなしで進め、2 つ目のサーバーは起動しない。番号のプロセスが死んでいる・別のプロセスであるときは待たずに起動する（§3「PID ファイルの扱い」）。
- **【実装仕様】audit.log の大きさと中身**: `audit.log` はフックの生の入力 — すべての質問と返答の全文。**コードブロックや貼り付けたものも含む**（purify しない）— を持つ。個人的なデータとして扱うこと。50 MB を超えたら `--stop` が `audit.log.1` に名前を変え（古い `audit.log.1` は置き換える）、次のフックが新しいファイルを始めるので、残るのは最大で約 100 MB。`audit.log` の書き込みの失敗は stderr に出し、フックを止めることはない。
- **【実装仕様】_load_vec_extension 冪等性**: 同一コネクションで sqlite-vec 拡張を2回ロードしても副作用はない。拡張がすでにロード済みの場合、ロード呼び出しは "already" または "duplicate" を含む例外を発生させる。そのような例外はキャッチして続行し、それ以外の例外は再スローする。
- **【実装仕様】delete_memory のトランザクション化**: `delete_memory` はまず `_load_vec_extension(conn)` を呼び出し、次に4件の DELETE（memories_fts・memories_fts_bi・memories_vec・memories）を try/except で囲み、失敗時は `conn.rollback()` を実行する。4つの表がすべて成功するか、すべてロールバックされる。
- **【実装仕様】lifespan 起動**: 非推奨の `@app.on_event("startup")` の代わりに、FastAPI の `@asynccontextmanager` lifespan パターン（`async def lifespan(app: FastAPI)` に `yield` を含め、`FastAPI(lifespan=lifespan)` に渡す）を使用する。
- **【実装仕様】ベクトルモデルの記録**: 各 `/repair` で、サーバーは `meta.embed_model`（初回に書く、§3.5「索引の情報」）と `cfg['embed_model']` を比べ、知らせ `embed_model_mismatch` を出すか消す。自分からは埋め込み直さない（大規模 DB では数分〜数十分かかる可能性があるため）。知らせが、`n3mc --reembed` を実行するよう利用者に伝える。

### Q-A ペアリング契約
同一対話ターンで記録された [user] / [claude i/N] の各行は、共通の `turn_id`（UUID4）を共有します。これにより、同じ質問が後日再出現した場合に、ばらばらのチャンクではなく完全な前回のやり取りを復元して提示できます。

1. **turn_id 生成**: UserPromptSubmit フックが U_k（ユーザメッセージ）を保存する際、新しい turn_id T_k を生成し、すべての [user i/N] チャンクに付与したうえで `.memory/turn_id_<session>.txt`（Claude Code の session_id がないときは `.memory/turn_id.txt`）に保存します。
2. **Claude 側のペアリング**: Stop フックが C_k（Claude 応答）を保存する際、`.memory/turn_id_<session>.txt` から T_k を読み取り、すべての [claude i/N] チャンクに付与します。ファイルはクリアしません（次の UserPromptSubmit が上書きします）。
3. **リカバリ経路**: Stop フックがスキップされた場合、次回 UserPromptSubmit の Step 2 が `transcript_path`（§4.5 `--hook-submit`）から C_k を読み、ファイルの T_k で保存するので、U_k と C_k は同一 turn_id を共有します。（Claude Code は C_k を UserPromptSubmit の入力には決して送らないため、トランスクリプトから読みます。）
4. **ペア復元**: `/search` は `results`（スコア順ヒット）、`pairs`（同 turn_id の兄弟行を順序付きで取得）、`pairs_omitted` の 3 フィールドを返します。並び順は [user] → [claude]、各ロール内では rowid 順。
   - **差し込む往復の数と量**: `pairs` に入れるのは、`results` の上から順に見て最初の `pair_top_n`（3）個の turn_id だけ。**弱い候補（`weak: true`）はこの走査で飛ばす**。弱い候補の往復は `pairs` に入らない。兄弟行を順に足し、全往復の合計が `pair_max_chars`（3,000 字）を超える行からあとは入れない。その往復の残りの行数を `pairs_omitted[turn_id]` に入れ、そのあとの往復は入れない。最初の行だけで上限を超える往復は `pairs` に入れず、`pairs_omitted[turn_id]` にその往復の全行数を入れる（描画では `### turn_id: <turn_id>` と省略の行だけを出す）。この制限がないと（上位すべての往復の全兄弟行を入れると）、差し込みが 1 ターンで 2 万字を超えることがある。

   **実装上の重要規定**: `hybrid_search` は `{"results", "pairs"}` を返すが、**`results` から pair 所属の record を除外してはならない**。`results` は score-ranked の全 hits を含む（pair 所属でも残す）。`pairs` はそれとは独立に、各 turn_id ごとの全 siblings を含む補助情報として返す。重複は許容（renderer 側が Top matches を先頭、pairs を後に配置することで Claude の読み順を制御するため、重複しても害はない）。
5. **レンダリング**: 検索結果の markdown（`render_memory_context`）は **`## Top matches (use these to answer the question)` ブロックを先頭** に置く。Top matches はスコア順の高スコア record を含み、**Q-A pair に含まれているレコードも除外せずそのまま含める**（pair 所属で result から消さない）。Q-A pairs は **`## Previous matching Q-A exchanges (supplementary context)`** ブロックとして Top matches **の後** に配置する補助情報。`pair_dedupe_enabled` が true（既定）のときは、往復の中の分割が、同じ差し込みの Top matches に出した行と同じ記録（同じ `id`）なら、本文の代わりに `_(shown above as [<番号>])_` を 1 行出す（同じ文を 2 回差し込まない）。false のときは本文をそのまま出す。

   出力の形:

   ```markdown
   # Recalled Memory Context
   Search query: <query>

   > ⚠️ N3MC notice: <知らせがあれば、1 日 1 回>

   ## Top matches (use these to answer the question)

   _If several versions of the same content appear, the one with the newest `saved` time is the current one._

   ## [1] score=0.8123 saved=2026-11-13 10:34 (UTC+0900) claude-code turn=<turn_id>
   <content>

   ## Possibly related (weak matches — may be unrelated)

   ## [2] score=0.4120 saved=2025-08-02 21:15 (UTC+0900) claude-code turn=<turn_id>
   <content>

   ## Previous matching Q-A exchanges (supplementary context)

   ### turn_id: <turn_id> saved=2026-11-13 10:34 (UTC+0900)
   <兄弟行の content>
   _(N more chunk(s) of this exchange omitted. Full text: `python -m n3memorycore.n3memory --show-turn <turn_id>`)_
   ```

   - `saved=` は DB の UTC の値を**ローカル時刻**に直し、`(UTC±hhmm)` を付ける（`_fmt_saved`）。往復の `saved=` はその往復の最初の行の時刻。`--show-turn` の `saved=` も `_fmt_saved` で作る。
   - Top matches の先頭に「同じ内容の版が複数あれば saved が新しいほうが今の版」という一文を入れる。設定を作り直すと古い版と新しい版の両方が出るため、どちらが今の版か Claude が見分けられるようにする。
   - 省略の行は `pairs_omitted` にある往復の最後に出す。
   - **弱い候補**: `weak: true` の行は、Top matches の後、Q-A の往復の前に、`## Possibly related (weak matches — may be unrelated)` の見出しの下に、同じ `## [n] score=… saved=… <agent_name> turn=<turn_id>` の形で出す。`turn=<turn_id>` は、記録に `turn_id` がある強い一致・弱い一致のすべての見出しに付ける（`turn_id` のない旧 DB の記録には付けない）。補足の往復が省かれても、ヒットから `--show-turn` や `--recall-thread` で開ける。番号は Top matches から続ける（ブロックの中で `[n]` は重ならない）。見出しは弱い候補が 1 件以上あるときだけ出す。
   - **Top matches が 0 件で弱い候補があるとき**: Top matches のブロック（`## Top matches` の見出しと版の一文）の代わりに `_No relevant memories found._` を出し、その後に弱い候補の見出しと行を `[1]` から出す。どちらも 0 件のときは、`_No relevant memories found._` だけ。
   - **文脈の大きさの上限**: `render_memory_context(query, data, notices=None, dedupe_pairs=False, max_chars=None)` の `max_chars` を、UserPromptSubmit フック（`--hook-submit`）は `context_max_chars` の値で渡す。手動の `--search` は渡さず、出力は短くならない。縮退時の文言（§5.4 の `_(memory search unavailable: …)_` など）には上限をかけない。`hybrid_search` は変えない。上限をかけるのはレンダリングだけである。
     - **理由**: Claude Code は、フックの stdout を 10,000 文字までに制限している。超えた出力はファイルに保存され、Claude にはそのファイルのパスと先頭 2,000 文字の抜粋だけが渡り、検索結果が届かない。`search_result_limit` が 20 のとき、400 字ほどの分割が 20 件並ぶと塊は 10,000 文字を超える（約 10,900 文字を測った）。
     - **大きさ**（`context_size(text)`）: テキストの UTF-16 のコード単位の数（BMP の外の文字は 2 と数える）に、改行の数を足したもの（つまり改行 1 つを 2 と数える。Windows のパイプは改行を CR LF で渡すことがある）。フックは塊と最後の改行 1 つを書くので、`context_size(塊) + 2 <= max_chars` のときに塊は収まる。
     - **短くする手順**: `Search query:` の行の質問は、先頭 2,000 字に切り、切ったときは `…` を付ける。そのうえで塊の全体を作り、収まればそのまま出力する。収まらなければ次を順に行い、収まったところでやめる。
       1. Top matches の行を、順位の最も低いものから 1 行ずつ外す。外すのは、残りが 3 行より多い間だけとする。残した最後の行のあとに `_(N lower-ranked match(es) omitted to keep this block within the context limit.)_` と空行を出力する（N は外した行の数）。外した行の分割は「出した行」に数えないので、その記録の分割は往復の中で本文のまま出す。
       2. Q-A の往復を、最後のものから 1 つずつ外す。1 つも残らないときは、`## Previous matching Q-A exchanges` の見出しを出力しない。
       3. `Search query:` の行の質問を、先頭からの最も長い部分に `…` を付けたものに縮める（質問を 0 文字にしても収まらないときは、質問を `…` にしたうえで 4 に進む）。
       4. テキストを切る。塊の先頭部分（末尾の空白を除く）、空行、`_(cut here to keep this block within the context limit.)_` を合わせて収まる、最も長い先頭部分を出力する。
     - 知らせと弱い候補の行は、手順 1 と 2 では外さない。
6. **スキーマ**: `memories.turn_id TEXT` 列 + `idx_memories_turn_id` インデックス。`insert_memory(..., turn_id=None)` はキーワード専用引数。取得には `get_memories_by_turn_id(conn, turn_id)` を使用します。

> **補足: レンダリング順序の設計背景**
> 逆順（Q-A pairs を先頭、pair 化 record を results から排他）にしてはならない。逆順は、特定の話題の会話が頻出する DB（例：プロジェクト管理に関する会話を毎日繰り返すユーザー）で、その turn_id 内の chunks が score-ranked top を独占し、pair 抽出によって `## Top matches` から data record が消える致命的失敗パターンを引き起こす。Claude が context window 先頭で「無関係な履歴」を見て「答えがない」と誤判断し、data record が DB に存在するのに「見つかりません」と回答する根本原因となる。上の順序ならこれは起きない。

### embed_query 失敗時の警告出力

`embed_query` が例外を投げた場合（モデル未ロード・GPU 障害等）、ベクトル候補ゼロのまま BM25 のみで検索を続行する。**ただしこのフォールバックは精度が著しく低下するため、stderr に `Warning: vector search degraded (embed_query failed: <reason>)` を 1 回出力する**。サイレントに精度劣化させない。

### Top-K のチャンク重複対策

1 つの長い Claude 応答が複数チャンクに分割されると、ハイブリッド検索で同一 `turn_id` の兄弟チャンクが Top-K を埋め尽くす病的ケースが発生する。これを防ぐため、`hybrid_search` の結果整形時に **同一 `turn_id` あたり最大 2 チャンクまで** とし、3 件目以降は Top-K リストから除外する。除外されたチャンクが差し込みに出るのは、その往復が `pairs`（Q-A 兄弟）に選ばれ（上位 `pair_top_n` 往復）、そのチャンクが `pair_max_chars` に収まるときだけである（§5「Q-A ペアリング契約」4）。それ以外は差し込みに出ないので、往復の全文は `--show-turn <turn_id>` で読む（`pairs` に入りきらなかった往復は、省略の行がこのコマンドを示す）。`turn_id` が NULL のレコード（手動 `--buffer` 等）はこの cap の対象外。

### 検索結果の絞り込みと並べ替え

`hybrid_search` はスコアを計算したあと、次の順で結果を整える。`min_score`（0.2）だけでは、無関係な記録も cos 類似度 0.80〜0.85 で候補に残り、差し込みが長く・関係の薄いものになる。

1. **ベクトル候補の下限**: cos_sim が `vector_min_cos`（0.85）未満のベクトル候補は捨てる（FTS にもヒットしていれば、`cos_sim = 0.0` の FTS のみヒットとして残る）。
2. **スコア計算と `min_score`**: `score` と `filter_score` を計算する（§3「バイアス係数」。`filter_score` には `time_decay` も `b_session` も掛けない）。**`filter_score`** が `min_score` 未満の結果を捨てる。残りを `score` の順に並べる。
   - **2b. 返答との近さで並べ直す（`reply_sim_rerank_enabled` が true のときだけ。既定は false）**: `turn_id` のある結果ごとに、その往復の `[claude` の行の保存済みの埋め込みを平均し、質問の埋め込みとのコサインを取る。`score = (1 − α) × score ÷ 1 位の score + α × max(0, (コサイン − reply_sim_floor) ÷ reply_sim_span)`（α = `reply_sim_alpha`）として並べ直す。保存済みのベクトルだけを使い（モデルは呼ばない）、SQL は全往復で 1 回。エラーのとき、または質問を埋め込めなかったときは、結果を変えない。`filter_score` は変えない。理由: 往復の中でいちばん点の高い分割は質問のことが多く、言い回しが似ているだけの別の質問が 1 位を取ってしまう。N3MC-Pro（ラベル付きの質問 138 問）で α 0.3 にすると MRR が 0.029 上がった（95% 区間 +0.009〜+0.049）。伸びは主に 1 位。代わりに起きること: `score` が 0〜1 付近の目盛りになる。25 字以下の短い質問では、順位はほとんど動かない。
3. **同じ内容の版の並べ替え（`_order_versions_newest_first`、`version_order_enabled` が true のとき）**: 設定を作り直すと、古い版と新しい版の両方が出て、古い版が上に来ることがある。Q-A の差し込みは上から `pair_max_chars` まで入れるので、古い版しか入らないおそれがある。そこで:
   - 結果の各 turn_id について、その往復の「最初の `[claude` の行で、content が `version_min_chars`（100）字以上のもの」の埋め込み（`memories_vec` に保存済みのもの）を代表とする。代表のない往復・turn_id のない結果は対象外。
   - **別の turn_id どうし**で代表の cos 類似度が `version_sim_threshold`（0.98）以上なら同じ内容の版とみなし、グループにする（推移的に結ぶ）。
   - 各グループの中で、往復を新しい順（その往復の最初の行の `(timestamp, id)` の降順。`id` は UUIDv7 なので同じ秒でも順が決まる）に並べ直す。**結果の位置とその位置のスコアはそのまま残し**（`filter_score` も `score` と同じく位置に残る）、その位置に入る行だけを入れ替える（新しい版がグループの最高スコアを受け継ぐ）。同じ往復の行どうしの順は変えない。
   - 並べ替えた行には `_version_group` の印を付ける。**記録は消さない。**
   - 0.98 の根拠（multilingual-e5-base で測定）: 同じ設定の新旧 1.0、形が同じで中身の違う設定 0.88〜0.91、1 つの返答の中の違う項目は最大 0.95。**質問の文だけでは比べない**（「X の設定を作成して」と「Y の設定を作成して」は 0.985 になるため）。
   - 限界: 書き出しだけ同じ往復も版とみなされうる。全文を書き直さない新版（代表の分割が変わらない）は検出しない。
4. **相対の足切り**: **`filter_score`** が、最も高い `filter_score` の `relative_min_score_ratio`（0.6）倍未満の結果を捨てる。ただし `_version_group` の印の付いた行は落とさない（古い版も残す）。手順 3 は位置の間で行を動かし、各位置は自分の `score` を保つ。`filter_score` も同じように位置とともに動く。
5. **完全に同じ content の集約（`_collapse_identical_content`）**: content が完全に同じ結果は、いちばん上の位置に 1 件だけ残す。残す行の**順位の値**（`score`、`filter_score`、`cos_sim`、`keyword_relevance`、`_version_group`）はその位置の行のままにし、**それ以外のすべての値**（`id`、`timestamp`、`turn_id`、`rowid`、`session_id`、`agent_name` など）は**新しい記録**（`timestamp` が新しい。同じなら `id` が大きい）の行から取る。理由: 一部の値だけを移すと、行の `id` は新しい記録なのに `session_id` や `agent_name` は古い記録のものになり、差し込みの出典と、`id` で引いた記録が食い違う。
   - **同じ質問は、答えのある往復が代表になる**: まとめる行が利用者の発言（`[user` で始まる行）で、本文が疑問符で終わるときは、順位の値のほかの値を、いちばん新しい記録からではなく、答えのある往復から取る。本文の終わり（終わりの空白・閉じかっこ・閉じ引用符を除く）が `?` か `？` なら、疑問符で終わると見る（`!?` と `?!` も同じ）。往復の返答は、同じ `turn_id` の `[claude` の行を、Q-A の往復と同じ順につなぎ（役割の接頭辞を外し、改行でつなぐ）、`。!！?？` の続き、改行、空白の前の ASCII の `.` で部分に分ける（`1.5` の `.` では分けない）。往復ごとに段を決める: **1** — 返答があり、終わりが疑問符でない。**2** — 返答は疑問符で終わるが、それより前に疑問符で終わらない部分がある（「120名です。ほかに確認しますか？」のような、答えのあとの質問）。**3** — 返答がない、または返答のすべての部分が疑問符で終わる（「どの件ですか？」「本館ですか？（改行）別館ですか？」のような聞き返し）。代表は、いちばん小さい段の往復のうち、いちばん新しいもの。順位の値は、今までどおりその位置のもの。ほかの行（依頼、返答、メモ）は、今までどおりいちばん新しい記録にまとめる。同じ質問への新しい答え（「45」のあとの「46」）は、どちらも段 1 なので、新しいほうが代表になる。理由: 同じ質問の新しい往復が聞き返しだけのとき、いちばん新しい記録にまとめると、答えのある古い往復を取り出せなくなるため。「45」のような短い答えは、単独では上位の行に入らない。
   - **答えのない質問は根拠にしない**: 検索の問い（前後の空白を除く）が、そのような質問の本文（役割の接頭辞と前後の空白を除く）と同じとき、その質問の段 3 の往復は、答えの根拠にしない。その往復の行は通常の行から外す（弱い候補としては手順 7 で戻りうる）。Q-A の往復（手順 8）にも出さない。質問の履歴を探す検索（「前に…について何を質問した？」）は文が違うので、この決まりに当たらない。空いた所を、関係のない別の往復で埋めない。段 2 の往復は残す: 前置きや改行のある聞き返しは、文の形だけでは答えのあとの質問と見分けられず、この決まりは語の一覧を使わないため。
   - **返答の読み方**: 対象の往復の返答を、候補の往復だけ、検索と同じ範囲（期間）で、1 回の問い合わせでまとめて読む。読むのは、同じ質問の行が 2 つ以上あるときと、問いと同じ文の質問の行があるときだけ。まとめる前に、候補ごとの `turn_id` を持っておく（まとめたあとでは、古い往復を探せない）。モデルも語の一覧も使わず、保存済みの行だけを使う。短い答えを、長さや問いとの語の重なりで落とさない。
6. **turn_id ごとの 2 件の上限**（上記「Top-K のチャンク重複対策」）と `search_result_limit`。
7. **弱い候補による最低件数の補充**: 手順 6 の後に残った結果が `min(min_results, search_result_limit)` 件に満たないとき、**この検索で取得したが手順 1・2・4 で落ちた候補**から、足りない分を足す。
   - 弱い候補になるのは、手順 1 の `vector_min_cos` で落ちたベクトル候補（**実際の `cos_sim` で計算する**。FTS のみヒットとしての `0.0` ではない）と、`min_score`（手順 2）・相対の足切り（手順 4）で落ちた結果。手順 1 で落ちて FTS にもヒットした記録は、実際の `cos_sim` と `keyword_relevance` を持つ 1 件の候補とする。`filter_score` が `1e-6` 未満（類似度もキーワードも寄与なし。float32 のベクトルの L2 → cos の変換では、直交するベクトルでも約 `1e-7` が残るので、ちょうど `0` とは比べない）の候補は足さない。`since` / `until` の範囲は普通の結果と同じく効く（弱い候補も同じ絞り込み済みの検索から来る）。
   - **`filter_score` に次の関連語の加点を足した値の高い順**に取る（加点のない候補は `filter_score` だけ。同じ値なら `(timestamp, id)` の新しいほうが先）。`score` は普通の結果と同じ式で計算して `score=` に表示するが、弱い候補の並び順には使わない。加点は並び順にだけ使い、`filter_score`・`score` には入れない。採用の下限（`1e-6`）は加点前の `filter_score` で見る。
   - **関連語の加点**（`weak_related_bonus`、規定値 `0.025`。`0` で行わない）: 手順 6 の後の結果の先頭 3 行のうち `turn_id` のある行を、`turn_id` ごとに最初の 1 行だけ取る（種の行）。種の往復が 2 つ未満なら加点しない。各行の本文を `fts_index_text` に通して小文字にし、質問のバイグラムの語と同じ規則（`build_bigram_query` の語の分け方）で語の集合にする。種の往復の 2 つ以上に現れ、小文字にした質問のバイグラムの語に含まれない語を**関連語**とする。手順 6 の後の結果と、採用できる弱い候補（`filter_score` が `1e-6` 以上で結果にない行）を合わせた N 行について、各行が含む関連語を求め、df をその語を含む行の数として、df ≤ N / 4 の語だけに IDF = log(1 + (N − df + 0.5) / (df + 0.5)) を与える。弱い候補ごとに、含む関連語の IDF の大きいほうから 2 個を足し、`weak_related_bonus` を掛けた値を加点とする。使うのはこの検索で取得済みの行だけで、SQL もモデルも追加で呼ばない。手順 6 までの結果とその順は変えない。理由: 何回かの往復に分けて話した事実（複数セッションの会話）では、答えの往復が質問の語を含まず、下限を下回ることが多い。上位の別々の往復が共有する珍しい語は、同じ話題の別の往復を指す。
   - 手順 5（同じ content の集約）と手順 6（turn_id ごとに 2 件まで）は、足す行にも、**すでに結果にある行と合わせて**当てる。content が結果の行と同じ候補や、その `turn_id` の行がすでに結果に 2 件ある候補は飛ばして次を見る。
   - 合計が `min(min_results, search_result_limit)` に達するか、候補がなくなったら止める。足した行にはすべて `_weak` の印を付ける（`/search` では `"weak": true`、§4.5）。弱い候補は常に普通の行のすべてより後に来る。
   - `min_results: 0` ではこの手順を行わない。空のクエリには候補がないので、何も返さない。
   - 弱い候補は、普通の結果の手順 3〜6 には関わらない（版の並べ替えで動かさず、相対の足切りの 1 位の値にも数えない）。
8. **Q-A の往復の選択**（`pair_top_n` / `pair_max_chars`、上記「Q-A ペアリング契約」）。`_weak` の付いていない行だけを見る。

> **注: 弱い候補を足す理由**: 下限は差し込む文脈を短く保つように決めてあるので、記憶がまったく入らないターンがありうる。実モデルでの測定（記録 50 件、質問 26 問）では、1 問あたり平均 1.0 件で、26 問中 2 問は 0 件だった。弱い候補を 3 件まで補うと、recall@3 は 23/26 から 24/26 になり、1 問あたりおよそ 2 件の弱い候補が加わった。**欠点**: 毎ターン最大 3 件（チャンクは最大 400 字）が増え、その大半は関係の薄い記録で、無関係な質問でも必ず 3 件返る。Claude が読み飛ばせるように見出しを分け、大きな Q-A の往復のブロックが弱い記録で埋まらないように、往復の選択から外している。見出し、`min_results` の名前、指示の文面は N3MC Lite と共通にする。

---

## 6. 自律評価（[N3MC v1.10.3 Evidence Report]）
実装完了後、以下のテストを自律解決し、満点（⭐⭐⭐⭐⭐）で報告せよ。

> **進め方（時間を減らす）**: 一時的なデータフォルダでテストを行うときは、次のとおりにする。
> - 一時的なデータフォルダとポートは 1 組だけ用意し、テストの間は常駐サーバーを止めずに使い回す。テストごとにフォルダを作り直したり、サーバーを起動し直したりしない（起動のたびに、埋め込みモデルの読み込みで 20〜30 秒ほどかかる）。
> - `config.json` を書き換えるテストは、最後にまとめて行う（設定を変えると、サーバーが起動し直すことがある）。
> - 一時的にするのはデータフォルダだけにする。`HOME` / `USERPROFILE` を替えるときも、`HF_HOME` は本物のモデルのキャッシュ（`~/.cache/huggingface`）を指したままにする（約 1.1 GB のモデルの再ダウンロードを防ぐ）。
> - pytest（§7）は、直している途中は関係するテストのファイルだけを流し、全体は最後に 1 回だけ流す。

> **実装完了の定義**: 以下のテスト 1〜6 を自律実施 → `n3mc --init` 実行（「次のセッションから保存できます。」が表示される）→ テスト 7 の 1（フック登録の確認）を実施 → 満点（⭐⭐⭐⭐⭐）で報告するまでが「実装完了」。テスト 7 の 2・3 は、プロジェクトの外で新しく開いたセッションが要るので「再起動後の確認」とし、実装完了の条件にも、報告の「未確認」「不合格」にも数えない（報告では、再起動後に利用者が見る点として 1〜2 行で案内するだけにする）。テスト 8〜10 はセッション中の実動作（`--search` 実行・フック発火・会話ターン）で自動的に確認される。すべての手順が完了して初めて実装完了とみなす。

> **完了の報告の形**: 利用者が再起動を見落とさないように、完了の報告は次の形で書く。
> - **再起動の依頼は、報告のいちばん最後に置く。** テストの結果や注意点を先に書き、そのあとに見出し `## ⚠️ Claude Code の再起動が必要です` を置く。見出しのすぐ下に、太字で「タスクバーの右端（時計の近く）の三角「^」をクリックし、中にある Claude のアイコンを右クリックして終了する」と書き、続けて再起動のやり方（下記）を書く。報告の最後の行は `> ⚠️ **Claude Code を再起動するまで、記憶は働きません。**` とする。
> - **再起動の依頼のあとには、何も出さない。** 報告を書く前に、すべての処理（テスト、登録、片付け）を終えておく。依頼のあとに、ほかの段落、まとめ、ツールの実行、別の返答を続けてはならない。理由: 依頼のあとにメッセージが流れると、依頼が画面の上に押し出されて見えなくなり、利用者が再起動を見落とす。
> - 再起動のやり方は、見出しの下の太字の 1 文に続けて、初心者向けに、1 つの手順に 1 つの操作で、やさしい言葉で書く。「Claude Code を再起動してください」の一言だけで済ませてはならない。次の内容を伝える。
>   1. 開いている Claude Code をすべて閉じる（デスクトップアプリ、ターミナル、VS Code などの Claude Code の画面）。
>   2. ウィンドウを閉じただけでは、アプリが裏で動き続けていることがある。Windows では、タスクバーの右端（時計の近く）の「^」を開き、Claude のアイコンがあれば右クリックして終了する。
>   3. よくわからないときは、Windows から一度サインアウトして、サインインし直す。スタートメニュー → 左下の自分のアカウントのアイコン → **サインアウト**。PC の再起動でもよい。
>   4. Claude Code を開き直す。次のセッションから記憶が働く。
>   5. 開き直したら、この同じセッションを開き、「再起動しました」と送る。
> - 利用者が「再起動しました」と送ってきたら、その発言が保存されたこと（この製品の `--list` に `[user]` の行が出る）と、そのターンに `# Recalled Memory Context` が入ったことを確かめ、記憶が働いているかを短く伝える。続けて、次にすること（指示書の末尾の「付録：推奨開発ワークフロー」のフェーズ 2 に進み、そこにあるプロンプトを順に貼る）を案内する。


1. **常駐速度 & プロセス管理**: `--search` の応答時間を計測し記録せよ（達成目標: CPU 環境で 2.0s 以内）。PIDファイルの生成・削除・再起動が正常に機能することを確認せよ。

2. **強制終了テスト（Durabilityの証明）**: データを1件 `--buffer` で保存直後にプロセスを強制終了（Ctrl+C）し、再起動後に `--list` でそのレコードがDBに残留していることを物理的に証明せよ。`--list` の出力フォーマットは以下の形式とする（1件1行、タブ区切り、4 カラム固定）:

   ```
   [UUIDv7]\t[timestamp]\t[agent_name]\t[content の先頭 80 文字]
   ```

   - カラム間はシングルタブ（`\t`）で連結する。半角空白ではない。
   - 「content の先頭 80 文字」は `content[:80]` を意味する — **content 全体の先頭 80 文字**であり、「先頭行の 80 文字」ではない。その 80 文字内に改行（`\n`、`\r`）が含まれる場合は単一の半角スペースに置換し、タブ区切りレイアウトが 1 レコード = 1 行を保つようにすること。その中のタブ（`\t`）も単一の半角スペースに置換し、どの行も 4 カラムを保つ。
   - `agent_name` が `NULL` の場合は `-` を出力する。
   - 記録は `rowid` の昇順（保存した順）に出力する。
   - 末尾に総件数 `Total: N records` を出力すること。
   - `--format` は `tsv`（既定。この形式）か `jsonl`（§3.6「`--format jsonl` のキー」）。
   - DB のファイルがないときは、stderr に `No DB found at <path>` を出し（stdout には何も出さない）、終了ステータス 1 で終わる。
   - コードレビュー時に `write_buffer`・`batch_insert`・非同期書き込み・遅延COMMITが存在しないことを静的に確認せよ。

3. **実在人物テスト（実在歴史データ）**: 実在の歴史人物に関するテキストを保存後、その人物名で `--search` を実行し、**検索結果の上位3件以内** に該当レコードが含まれることを合格基準とする。加えて、`--search` の結果が **stdout に出力されていること**（ターミナルに検索結果が表示されること）を確認せよ。stdout が空の場合は不合格とする。
   - 日本語版の例: 「坂本龍馬」
   - 英語版の例: 「Abraham Lincoln」

4. **架空設定テスト（創造的架空設定）**: 架空の設定（例: キャラクター名・世界観・固有名詞）を含むテキストを保存後、`--search` で取得し、**保存したテキストの全フィールドが一字一句変化なく復元できる**ことを合格基準とする。架空設定テキスト（非コード）は完全記録契約により一字一句保持される。Claude 応答中のコードブロックは文書設計に従い `[code omitted]` に置換される。
   - 日本語版の例: 「ソラニア（架空の浮遊都市）」
   - 英語版の例: 任意の架空のキャラクター・場所・固有名詞

5. **FTS 句読点耐性テスト**: 括弧・句読点を含むテキスト（例: `架空の惑星「アルファ9」の気温設定`）を `--buffer` で保存後、括弧を含まないクエリ（例: `アルファ9の気温`）で `--search` を実行し、**上位3件以内にヒット**することを合格基準とする。FTS5 trigram のインデックスに句読点除去が適用されていること、およびクエリ側でも同じ除去が行われていることの両方を検証するテストである。
   - 加えて、記号を含むクエリ（例: `C:\Users\test #tag = @a * $b % AND OR NOT "q"`）で `--search` を実行し、**エラーにならず**（stdout に `memory search unavailable` が出ない）結果が返ることを確認せよ（§3「語の引用符囲みは必須」）。

6. **--repair FTS マイグレーションテスト**: `meta` 表の `fts_punct_cleaned` の行を消した状態で（`python -c "import os,sqlite3; c=sqlite3.connect(os.path.expanduser('~/.n3mc/.memory/n3memory.db')); c.execute('DELETE FROM meta WHERE key=?', ('fts_punct_cleaned',)); c.commit()"`）`n3mc --repair` を実行し、以下を確認せよ:
   - FTS クリーニングが実行されること（句読点付きレコードがあれば件数が報告される）
   - `meta` 表の `fts_punct_cleaned` の行がまた書かれること
   - 再度 `n3mc --repair` を実行しても FTS クリーニングがスキップされること（キーにより全件スキャンが回避される）

7. **フック統合テスト**: 7-1 は Claude Code のセッション内で確認せよ。7-2・7-3 は「再起動後の確認」であり、生成した Claude は実行しない（利用者が、再起動したあとの新しいセッションで確かめる。実装完了の条件にも、報告の「未確認」「不合格」にも数えない）。
   1. **グローバルフック登録の存在確認**（必須ゲート — §4 ①「必須・自動実行ステップ」参照）。以下を実行:
      ```bash
      python -c "import json,os; s=json.load(open(os.path.expanduser('~/.claude/settings.json'), encoding='utf-8')); h=s.get('hooks',{}); assert any('n3memorycore.n3mc_hook' in c.get('command','').lower() or 'n3mc-hook' in c.get('command','').lower() for e in h.get('UserPromptSubmit',[]) for c in e.get('hooks',[])), 'UserPromptSubmit hook missing'; assert any('n3memorycore.n3mc_stop_hook' in c.get('command','').lower() or 'n3mc-stop-hook' in c.get('command','').lower() for e in h.get('Stop',[]) for c in e.get('hooks',[])), 'Stop hook missing'; assert 'Bash(python -m n3memorycore.n3memory --search *)' in s.get('permissions',{}).get('allow',[]), 'permission rules missing'; print('OK')"
      ```
      合格基準: `OK` が出力されること（この確認はこのパッケージのエントリポイントかモジュールを探すので、ほかの版の `n3mc_hook.py` では満たされない。また §4 ② のパーミッションのルールも確かめる）。失敗した場合は**実装が完了していない** — `n3mc --init`（方法 B）または §4 ① の冪等インストーラ（方法 A）を再実行してから次のサブテストへ進むこと。このゲートを飛ばすと、プロジェクトディレクトリ内で実行する次の 2 サブテストは（ローカルフックや手動実行のおかげで）通ってしまうが、ユーザーが他のディレクトリで開くセッションでは静かに発火しない — まさにこのゲートが防ぎたい「セッション間 RAG が機能しない」事故が温存される。
   2. **UserPromptSubmit**: **n3mc-free プロジェクトディレクトリの外**（例: `~`）で起動した Claude Code セッションからユーザー発言を送り、`# Recalled Memory Context` がそのターンのコンテキストに入っていること（フックの stdout）。直前の Claude 回答（Stop が保存しなかったときはトランスクリプトから読む。§4.5）とユーザー発言の両方が DB に保存されていること（`n3mc --list` で `[claude]`・`[user]` プレフィックス付きレコードを確認）。「プロジェクト外で実行する」ことが必須 — プロジェクト内で実行するとグローバル登録の欠落を見逃す。
   3. **Stop**: 同じプロジェクト外セッションを終了した後、Claude の最終回答が DB に保存されていること。プロジェクトの `.claude/rules/n3mc-behavior.md` の 1 行目が `<!-- n3mc-behavior v3 -->` であること。プロジェクトの `.claude/CLAUDE.md` に `memory_context.md` の `@import` 行が**ない**こと。

8. **stdout 出力テスト（memory_context.md を作らない）**: `--search` を実行し、結果が **stdout に出力される**こと、および `~/.n3mc/.memory/memory_context.md` が**作られない**ことを確認せよ。

9. **完全記録テスト**: 以下のフィルタが**ない**こと、および空でない入力がすべて記録されることを確認せよ。
    - `last_assistant_message` が 2 文字の Stop フックの JSON を `--save-claude-turn` に渡し、**`[claude]` のレコードが保存される**こと（「3文字未満フィルタ」はない。`--hook-submit` はプロンプトを `[user]` で保存するので、`[claude]` のレコードは Stop の経路で確かめる）。
    - 5文字の文字列を `[user]` プレフィックスで `--hook-submit` に渡し、**レコードが保存される**こと（「10文字未満フィルタ」はない）。
    - 定型語（例: `ok`、`yes`、`thanks`）を `[user]` として渡し、**レコードが保存される**こと（`_SKIP_PATTERNS` フィルタはない）。
    - 各フック呼び出しに対し `audit.log` のエントリが、バッファ書き込みの成否と独立して必ず1件書かれることを確認せよ（この記録はフックのモジュールが書くので、`n3mc-hook` / `n3mc-stop-hook` のエントリポイントを通して確かめる。`--hook-submit` を直接呼ぶ確認では書かれない）。
    - 形のそろった長い返答（例: 12 項目・約 2,000 字の設定。400 字ずつ分割される）を 1 つの往復として保存し、**分割がすべて DB に残る**こと。続けてほぼ同じ文の設定（一部の値だけ変えたもの）を別の往復として保存し、**1 つ目の分割が 1 件も消えず、2 つ目の分割もすべて残る**こと（類似度による重複排除はしない）。

10. **全自動保存テスト（Fully Automatic Saving の検証）**: 以下の手順でフックによる全自動保存が正常に機能していることを確認せよ。
    1. テスト前の DB レコード件数を `--list` で記録する。
    2. Claude Code セッション内で **3ターン以上** の会話を行う（ユーザー発言 + Claude 回答の往復）。この間、Claude は `--buffer` を **一度も手動呼び出ししない**こと。
    3. `--list` で DB レコード件数を再確認し、ユーザー発言（`[user]` プレフィックス）と Claude 回答（`[claude]` プレフィックス）の **両方** が自動保存されていることを確認する。
    4. **合格基準**: **すべての**会話ターンについてユーザー発言・Claude 回答が各1件ずつ保存されている——短い文字列や定型応答でも一切スキップされない（完全記録契約）。Claude が `--buffer` を手動呼び出しした形跡がないこと。

---

## テストと完了条件

- コード変更後は、変更箇所に対応するテストを実行する。§7 全体の検証を依頼された場合は、一時的なデータフォルダでの回帰テストと、実モデル試験（`TestEmbedding`、`test_api.py`）まで実行する。
- 失敗したら原因を調べ、依頼の範囲内で修正して再実行する。実行中のテストは結果が出るまで待つ。
- 必須テストがすべて合格した時点で完了とする。スキップ、期待失敗、未実施は合格件数に含めない。
- 最終報告には、実際に実行したコマンド、合格・失敗・未実施の件数、ログの場所を記載する。環境上の理由で実行できない場合は、未完了の項目と具体的な理由を記載する。

## 7. 自動テスト（pytest）

> **目的**: 手動 Evidence Report を補完する、反復実行可能な自動回帰テスト。プロジェクトルートから `python -m pytest tests/ -v` で実行。
>
> **前提**: `pip install pytest httpx`
>
> **Embedding モデル**: Embedding モデルを必要とするテスト（`test_processor.py::TestEmbedding`、`test_api.py`）は session スコープのフィクスチャでモデルを1回ロード（約5秒）。`test_api.py` のテストは、どれもモデルが要る。`client` フィクスチャが、最初のテストの前にモデルを読み込むからである。`-k "not TestEmbedding"` では、これを飛ばせない。ほかのテストは、モデルなしで動く（空のモデルキャッシュと `HF_HUB_OFFLINE=1` でも動く）。Layer 1 テストは決定論的なダミーベクトルを使用し、モデル依存を回避。

### ディレクトリ構成

テストはリポジトリルートの `tests/` 配下に置く（パッケージ内には**置かない**）。インポートはインストール済みの `n3memorycore` パッケージ経由で解決する（`sys.path` ハックは禁止）。

```
n3mc-free/
└── tests/
    ├── conftest.py          # 共通フィクスチャ：隔離DB、設定、ダミーベクトル
    ├── test_safe_path.py    # 安全なインポートパス: 今のフォルダのファイルが N3MC の中で動かない（モデル不要）
    ├── test_database.py     # Layer 1: DB単体テスト（CRUD、スキーマ、トランザクション）
    ├── test_dedup_concurrent.py # Layer 1: 同じターンの同じ文を同時に 2 回保存する（モデル不要）
    ├── test_processor.py    # Layer 2: ランキング数学、purify `[code omitted]` 置換検証、Refresh
    ├── test_api.py          # Layer 3: FastAPIエンドポイントテスト（TestClient）
    ├── test_hooks.py        # Layer 4: フック統合（完全保存チャンク化、画像除去、監査ログ）
    ├── test_hooks_encoding.py # サロゲート除去・UTF-8 の回帰テスト
    ├── test_regressions.py  # Layer 5: 回帰テスト（モデル不要）
    ├── test_search_port.py # Layer 5: 日本語の FTS、バイグラムの索引、システムの入力を飛ばす、返答との近さの並べ直し
    ├── test_pair_dedupe.py  # Layer 5: 往復の重複を出さない、同じ content の集約の値（モデル不要）
    ├── test_short_answer.py # Layer 5: 同じ質問の答えのある往復（モデル不要）
    ├── test_chunk_and_hook_paths.py      # Layer 5: チャンクの長さの上限、Windows のフックのパス（モデル不要）
    └── test_index_meta.py             # Layer 5: meta 表、モデルの食い違いの通知、--reembed（モデル不要）
```

**本物のデータを守る（必須）**: `conftest.py` に autouse の fixture を置き、`n3memory` モジュールの `HOME_DIR`・`MEMORY_DIR`・`DB_PATH`・`PID_FILE`・`AUDIT_LOG`・`NOTICES_FILE`・`CONFIG_FILE`・`TURN_ID_FILE`・`SERVER_LOG` とサーバー起動のマーカー — **およびフックのモジュール**（`n3mc_hook`・`n3mc_stop_hook`）**の `AUDIT_LOG`** — を一時フォルダに向け、`--init` が使うユーザーの `~/.claude/settings.json` を一時ファイルに向け（例: テストで `HOME` / `USERPROFILE` を設定する）、`_request_shutdown` と HTTP の送信（`_post`・`_get`）を本物のサーバーに届かない偽物に差し替えること。テストが本物の `~/.n3mc` の `notices.json`・`audit.log` に書いたり、本物のサーバー（18520）に `/shutdown` を送ったりしてはならない。
 **HOME を差し替えると Hugging Face のキャッシュの場所も変わり、`TestEmbedding` などが埋め込みモデル（約 1.1 GB）をテストごとに一時フォルダへダウンロードし直す。** fixture で `HF_HOME` を、差し替える前の本物のキャッシュ（`HF_HOME` が設定済みならその値、なければ `~/.cache/huggingface`）に固定すること。

標準的なフィクスチャインポート:

```python
# tests/conftest.py
from n3memorycore.core.database import get_connection, init_db
from n3memorycore.core.processor import get_model
```

テスト内で `sys.path.insert(...)` を使用してはならない。`pip install -e ".[test]"` 後、リポジトリルートから:

```bash
python -m pytest tests/ -v
```

### Layer 1: `test_database.py`（27テスト）

| テストクラス | テスト内容 | カバレッジ |
|---|---|---|
| `TestSchema` | `tables_created`, `migrate_idempotent`, `add_missing_columns`, `fts_tokenizer_is_trigram`, `migrate_tokenizer_to_trigram` | スキーマ作成とマイグレーション（`session_id` / `turn_id` を含む） |
| `TestInsertAndRetrieve` | `insert_count`, `three_table_consistency`, `insert_without_embedding`, `rowid_returned` | CRUD と 3 テーブルの整合性 |
| `TestDelete` | `delete_three_tables`, `delete_nonexistent` | トランザクション保護された削除 |
| `TestDedup` | `exact_duplicate_detected`, `no_false_positive` | 完全一致の重複排除 |
| `TestUnindexed` | `vec_missing_detected`, `all_indexed` | 修復検出 |
| `TestFTS` | `punctuation_removal`, `short_query_skipped`, `basic_search`, `punctuation_tolerance`, `max_terms_limit` | FTS5 |
| `TestVectorSearch` | `vector_search_results`, `empty_db_vector_search` | KNN検索 |
| `TestRetentionAndRange` | `old_records_retained`, `no_gc_decrements_count`, `since_filter_excludes_old`, `until_filter_excludes_new` | Free は古い記録を消さない。時間範囲フィルタ |
| `TestSerialization` | `roundtrip` | バイナリ変換 |

**`test_dedup_concurrent.py`（3 テスト。モデル不要）**: `TestDedupConcurrent` — `concurrent_same_turn_saved_once`（2 つのスレッドがバリアで合わせて、同じ文と `turn_id` で `/buffer` の処理を呼ぶ：行は 1 つ、`ok` と `exact_duplicate` が 1 つずつ）、`same_text_other_turn_still_saved`（別の `turn_id` なら同じ文でも 2 行とも保存される）、`insert_memory_once_returns_none_for_a_duplicate`（同じ文と `turn_id` の 2 回目の挿入は `None` を返し、トランザクションを開いたままにせず、DB の行は 1 つ）。

### Layer 2: `test_processor.py`（26テスト）

| テストクラス | テスト内容 | カバレッジ |
|---|---|---|
| `TestCosineSim` | `identical_vectors`, `orthogonal_vectors`, `negative_clamped`, `midpoint` | L2→cosine変換 |
| `TestTimeDecay` | `current_time_is_one`, `half_life`, `floor_value`, `bad_timestamp_returns_one` | 半減期計算 |
| `TestKeywordRelevance` | `below_threshold_is_zero`, `full_relevance`, `partial_relevance`, `zero_max` | BM25正規化 |
| `TestPurification` | `code_block_replaced`, `inline_code_preserved`, `multiple_blocks_replaced`, `no_code_block_unchanged`, `backticks_in_prose_are_not_a_fence`, `backticks_inside_code_do_not_close`, `many_unclosed_fences_stay_fast`, `longer_unclosed_fence_after_shorter_one_still_closes` | 複数行コードブロック → `[code omitted]`、インラインコードは保持。フェンスの組み合わせ（§5.4「フェンスの定義」）: `"To start a block type ``` then the language\nSome explanation that matters.\n```python\nprint(1)\n```\nAfter."` は `"To start a block type ``` then the language\nSome explanation that matters.\n[code omitted]\nAfter."` になる（説明文は残り、コードは残らない）。`"First:\n```python\nprint(\"```\")\n```\nText between the blocks.\n```python\ny = 2\n```\nEnd."` は `"First:\n[code omitted]\nText between the blocks.\n[code omitted]\nEnd."` になる（ブロックの間の地の文は残る）。4 つのバッククォートで開いたブロックの中の `` ``` `` の行では閉じない。閉じのない開きの行が 50,000 行続く本文は 2 秒以内に終わり、本文は変わらない。`"````x
prose
```y
code
```
end"` は `"````x
prose
[code omitted]
end"` になる（閉じのない長い開きのあとの、短い開きは閉じる） |
| `TestEmbedding` | `passage_embedding_shape`, `query_embedding_shape`, `same_text_similar` | Embeddingモデル |
| `TestRefresh` | `exact_duplicate_not_inserted`, `near_identical_not_duplicate` | 重複の扱い（完全一致のみ） |
| `TestBiasScoring` | `session_match`, `session_mismatch_lower`, `full_score_formula` | ランキング式（`b_session` のみ。Free に `b_local` はない） |

- `floor_value`: 3,650 日前の記録（`half_life_days` 90）でも `time_decay` は 0 より大きい（`1e-10` 未満）。下限はなく、古さで重みが 0 になることはない。
- `zero_max`: 割る数は `max(1.0, 最大値)` なので、最大値が 1 未満でも値は上がらない（最大値 `0.5` で `-0.5` は `0.5`）。記録が 2 件以下の DB の決まりでは、最大値が 0 なら `0.0`（0 で割らない）。

### Layer 3: `test_api.py`（22テスト）

| テストクラス | テスト内容 | カバレッジ |
|---|---|---|
| `TestHealth` | `health_ok` | サーバー状態 |
| `TestBuffer` | `save_content`, `empty_content_skipped`, `agent_name_saved`, `exact_dedup`, `code_block_purified` | 保存API |
| `TestSearch` | `empty_db_search`, `save_then_search`, `empty_query`, `score_returned` | 検索API |
| `TestRepair` | `repair_runs`, `count_excludes_unrepaired_records` | 修復API（2 回目は `count` 0）。埋め込みを計算できないとき `count` は 0。ロックの確かめは `TestRepairLocking`（Layer 5）にある |
| `TestList` | `list_returns_records`, `list_after_save` | 一覧API |
| `TestDelete` | `delete_returns_403`, `delete_nonexistent_also_403`, `delete_detail_is_pro` | Pro 専用エンドポイント → 403 |
| `TestGC` | `gc_returns_403`, `gc_detail_is_pro` | Pro 専用エンドポイント → 403 |
| `TestImport` | `import_returns_403`, `import_with_data_returns_403`, `import_detail_is_pro` | Pro 専用エンドポイント → 403 |

### Layer 4: `test_hooks.py`（23テスト）と `test_hooks_encoding.py`（12テスト）

| テストクラス | テスト内容 | カバレッジ |
|---|---|---|
| `TestChunkText` | `short_text_single_record`, `long_text_multiple_chunks`, `prefixes_numbered`, `single_chunk_no_number`, `paragraph_split`, `hard_window_fallback` | 完全保存チャンク化 |
| `TestStripImages` | `plain_text_unchanged`, `base64_image_stripped`, `image_only_payload_returns_empty` | 画像ペイロード除去 |
| `TestExtractText` | `plain_string`, `multimodal_json_list`, `image_only_empty`, `empty_input`, `json_text_is_kept_as_typed` | マルチモーダル抽出。JSON として読める入力をマルチモーダルの配列として扱わない |
| `TestCompleteRecording` | `short_claude_response_saved`, `short_user_message_saved`, `skip_pattern_abolished`, `code_block_replaced_in_purify`, `inline_code_preserved_in_purify` | 完全記録契約（フィルタ廃止） |
| `TestStopIdempotency` | `no_import_added`, `rules_file_created`, `home_folder_untouched`, `project_dir_from_environment` | --stop冪等性。作業フォルダがホームのとき、`--stop` は `.claude/rules/` に何も作らず、`.claude/CLAUDE.md` に触れない（すでにあるファイルはバイト単位で変わらない）。**プロジェクトのフォルダ**: `CLAUDE_PROJECT_DIR` が別の一時フォルダを指すときは、規則ファイルをそこに作り、`<cwd>` には何も作らない。変数がないときは `<cwd>` に作る。変数がホームを指すときは何も作らない |
| `TestSanitizerUnit` | `strips_lone_high_surrogate`, `strips_lone_low_surrogate`, `clean_japanese_unchanged`, `complete_emoji_pair_preserved`, `recursive_dict`, `recursive_list`, `none_passthrough` | サロゲート除去（`test_hooks_encoding.py`） |
| `TestSanitizedAcceptedBySQLite` | `sanitized_text_inserts_without_unicode_error` | 〃 |
| `TestPurifyAppliesSanitization` | `purify_strips_surrogates_alongside_code_blocks`, `purify_handles_empty` | 〃 |
| `TestAuditLogLoneSurrogate` | `hook_keeps_one_line`, `stop_hook_keeps_one_line` | 単独サロゲートの prompt（JSON の `"\ud83d"`）でも、`n3mc_hook` と `n3mc_stop_hook` の `main()` が `audit.log` に 1 行残す。その行は JSON として読め、`payload` の prompt は入力のとおり。stderr に書き込みの失敗が出ない（§5.4「audit.log の `raw`」） |

> 上の件数は Layer 1〜4 のもの。ほかのテストは Layer 5 にだけあるので、これらの表はそのまま有効。再生成したテスト一式と違う場合は、件数ではなく、ここにあるクラス名とテスト名に合わせること。

### Layer 5: `test_regressions.py`

埋め込みは `zlib.crc32` から作る決定論的な偽のベクトル（`fake_embed`）に差し替え、モデルなしで数秒で終わること。

| テストクラス | テスト内容 |
|---|---|
| `TestFtsQuoting` | `\ / # = @ * $ %`・`AND/OR/NOT`・`"`・制御文字を含むクエリで例外にならない、記号を含む語がヒットする、`search_fts` が例外を出しても `hybrid_search` が続く、語を `OR` でつなぐ（文のようなクエリが、その語の一部だけを含む記録にヒットする）、3 文字未満の語（`AI`、`東京`）は捨て、そういう語だけのクエリは FTS を飛ばす、クエリの句読点で語が分かれる（`「アルファ9」の気温は？` が `架空の惑星「アルファ9」の気温設定` にヒットする）、最大 40 語、CJK を含む 4 文字以上の語は 3 文字ずつに分ける |
| `TestFtsIndexWords` | N3MC が書いた語が索引に入らない。`[user] 今日の天気は晴れでした`・`[claude] 晴れの日は散歩がおすすめです`・`[user] ログの調べ方を教えて`・`[claude] 次のコマンドを実行します\n[code omitted]`・`[user] 設定ファイルの場所は?`・`[claude] 設定は ~/.n3mc/config.json にあります`・`[user] ブラウザの拡張を作りたい`・`[claude] 白樺の記憶の設定です` を `insert_memory` で入れたとき、`search_fts` は、`code`・`omitted`・`user` で 0 件、`Claude Code の設定` で `白樺の記憶の設定です` の 1 件だけを返す（`散歩` の返答とコードブロックの行は返さない）。DB の `content` には `[code omitted]` と接頭辞が残る。ユーザーが書いた `[Alpha-9]` と、文の途中の `[claude]` は、索引に残って検索で当たる |
| `TestVectorFilter` | `since` 付きの検索で範囲内の記録が KNN の上位外にあっても返る、`rowid IN` が使えないときに全件計算に切り替わる |
| `TestNoSimilarityDedup` | 似た分割（cos ≥ 0.95）がすべて保存される、同じ `turn_id` の完全一致は飛ばす、別の `turn_id` の完全一致は保存する、`turn_id` なしは全体で完全一致を飛ばす |
| `TestSearchShaping` | `vector_min_cos` 未満の候補を捨てる、相対の足切り、`_version_group` は足切りで落ちない、新しい版が上に来る、同じ content の集約、`pair_top_n`・`pair_max_chars` と `pairs_omitted`、類似度の低い現在のセッションの記録があっても、類似度の高い 30 日前の別セッションの記録が相対の足切りで残る、別セッションのキーワードのみのヒットが `min_score` で残る、並びは今も最終スコア順（現在のセッションが先）、類似度の高い 400 日前の記録が、ほかに候補がなくても返る（`min_score` と相対の足切りは `time_decay` を見ない）、同じ類似度の新しい記録と 400 日前の記録が両方返り、新しいほうが上に来る |
| `test_short_answer.py` | 同じ質問の答えのある往復（§5「検索結果の絞り込みと並べ替え」の手順 5）: 返答の段（「45」→ 1、「120名です。ほかに確認しますか？」→ 2、「どの件ですか？」「本館ですか？（改行）別館ですか？」「1.5倍ですか？」と返答なし → 3）。「45」のあとに同じ質問への聞き返しが来ても、「45」の往復が代表になり、聞き返しの往復は通常の行にも往復にも出ない。新しい答え（「46」）が代表になる。往復がすべて聞き返しか返答なしの質問は、通常の行にならない。質問の履歴を探す検索は、今までどおり質問を見つける。質問でない同じ文の行は、今までどおりいちばん新しい記録にまとまる。チャンクに分かれた返答は、つないだ文の終わりで段が決まる。返答は検索の期間の中で読む |
| `TestRender` | `saved=` がローカル時刻、版の一文、省略の行に `--show-turn`、知らせが先頭に出る、弱い候補が Top matches の後、Q-A の往復の前に `## Possibly related (weak matches — may be unrelated)` の下に出て、番号は Top matches から続く、Top matches が 0 件なら `_No relevant memories found._` の後に弱い候補の見出しが出る（行は `[1]` から）、弱い候補がなければその見出しは出ない |
| `TestNoContextFile` | `--search` が `memory_context.md` を作らない、`--stop` が CLAUDE.md からこのインストールの `CONTEXT_FILE` の `@import` を取り除く（控えあり・CRLF のまま・空白を含むパス・スラッシュでもバックスラッシュでも）、該当行がなければ触れない、旧ファイルを消してマーカーを作る、相対の `@../.memory/memory_context.md`、ほかのフォルダの `memory_context.md` を指す `@` の行、`@docs/notes_about_memory_context.md` は残す、BOM 付きの CLAUDE.md の 1 行目の `@import` を取り除き BOM を付けたまま書き戻す、cp932 の CLAUDE.md はバイト単位で変わらず `--stop` は例外にならない |
| `TestBehaviorMd` | 目印が同じなら触れない、`_KNOWN_BEHAVIOR_MD_HASHES` に `ade0a59b94f59f9a`・`34ed39efe5a3833d`・`5af3c015c06c62c1`・`297e6ef476f90e92`・`d13c0ba4d59d9009` の 5 つが入っている（この指示書にあるのはハッシュだけで、過去のひな形の本文はないので、定数に入っていることを確かめる）、ハッシュがその定数にあるファイルなら控えを取って置き換える（テストでは、代わりの古いひな形を使い、そのハッシュを定数に足す。新しいファイルの 1 行目は `<!-- n3mc-behavior v5 -->` で、Weak Matches と What Is Not Saved の節、ひな形の `{cli}` の所に `cli_form()` のコマンドの形、`python -m` や `python3 -m` で始まるコマンドについての文を含み、`character-for-character` と `skip-pattern` を含まない。ひな形そのものは `` `{cli} --search "<keywords>"` `` を含み、`n3memorycore.n3memory` を含まない）、`sys.executable` を `C:/Py 3/python.exe` にすると、書いたファイルは `` `"C:/Py 3/python.exe" -m n3memorycore.n3memory --search "<keywords>"` `` を含み、コマンドの形を抜くとひな形と同じになる、2 回目の `--stop` ではそのまま、別の `sys.executable` では控えを取って新しいパスで書き直す、前のひな形と書き出しだけが同じファイルは編集されたものとして知らせる、今の目印でユーザーの行を足したファイルは残す、`PERMISSION_RULES` は、`python -m` の 7 つの直後に、同じ 7 つの `python3 -m` を持ち、`permission_rules()` は `PERMISSION_RULES` のあとに絶対パスの 7 つのルールが続く、手で編集したものは置き換えず知らせを出す、知らせのキーにパスのハッシュが入り、メッセージにパスが入る、手で編集したファイルが 2 つあれば知らせも 2 つ、ファイルの 1 行目が今の目印になったら知らせが消える |
| `TestServerDecision` | 正常／`code_version` 違い／別のフォルダ／`root` なしで確かめられない、`/shutdown` を先に使う、`root` が違えば 403、死んだ PID ファイルは待たない、PID ファイルのサーバーが別のポートで待ち受けていて、その `/health` がこのフォルダを返すときは、そのポートに `/shutdown` を送り、60 秒待たずに新しいサーバーを起動する。別の `root` を返すポートには `/shutdown` を送らない。`Host` の確認は、いまの `config.json` ではなく、サーバーが待ち受けているポートを使う |
| `TestNotices` | `notices.json` の `last_shown` が文字列や壊れた値でも `_take_notices` は例外にならず、知らせを出して `last_shown` を今の時刻にする |
| `TestServerStart` | 待っている間に終了した子プロセスでは待つのをすぐやめ、`server.log` を示す `server_start_failed` を出す、失敗から 5 分以内は新たに起動しない、あとで起動に成功したら知らせとマーカーが消える、60 秒たってもまだ起動中の PID ファイルのプロセスは入れ替えも重複起動もしない、`Popen` にプラットフォームに応じた切り離しのフラグが渡り stderr が `server.log` に行く（プロセスの作成は偽物に差し替え）、PID ファイルもサーバーもない状態で同時に始めた 2 つの `ensure_server` は `Popen` を 1 回だけ呼ぶ、予約した側の `Popen` が例外を出すと予約は消え、あとの呼び出しが起動できる、負けた側は PID ファイルを書き換えない、60 秒未満の空の PID ファイルは起動中とみなす、`Popen` に渡る `cwd` がデータフォルダ（`HOME_DIR`）になる（その場で動かすチェックアウトではそのフォルダ）、接続は受け付けるのに `/health` に答えないサーバー（毎回タイムアウトまで待つ）でも、`_wait_for_starting` と `_start_server` はどちらも時計で 60 秒たてば待つのをやめ、`/health` の 1 回の待ちは残りの時間を超えない |
| `TestServerApi` | `Host: evil.example` のリクエストはどのエンドポイントでも 403、`127.0.0.1:<port>` と `localhost:<port>` は通る、`/buffer`・`/search`・`/repair`・`/list` は普通の `def` 関数、`{"max_records": 200}` 付きの `/repair` は最大 200 件しか処理せず、`--hook-submit` はその上限を送る。`HTTP_PROXY` を別のローカルのサーバーに向けても、`_get` は N3MC のサーバーに届き、プロキシには何も届かない。`Origin: http://evil.example` のリクエストと `Origin: null` のリクエストは、`Host: 127.0.0.1:<port>` でも、どのエンドポイントでも 403。同じリクエストから `Origin` を外すと通る。`_post` と `_get` が送るリクエストには `Origin` ヘッダーがない |
| `TestForeignServer` | 別のフォルダのサーバーのとき、保存は自分の DB に直接、検索はしない、`--repair` は何もしない |
| `TestConfig` | 読めない `config.json` を上書きしない、BOM 付きの UTF-8 と UTF-16 の `config.json` を読む、型の違う項目だけ無視、直したら知らせが消える、`config.json` の空白やキーの順だけでは `code_version` が変わらない、`search_query_max_chars` の `2000.0`、`half_life_days` の `0`、`server_port` の `70000` / `-1`、`min_score` の `1.5` は `config_type` 付きで無視される（`min_results` の `-1` と `1.5` も同じ。`0` は受け付ける。`search_result_limit` の `1366` も `config_type` で無視し、`1365` は受け付ける。`k = 4095` のベクトル検索は動く）、ないファイルは排他作成で作り、同時に作った別のプロセスのファイルは上書きせず読む（`owner_id` は 1 つ）、更新は一時ファイルと `os.replace` を通す、ID のない既存の `config.json`（DB は空）から同時に始めた 2 つのプロセスは、どちらもディスクの `owner_id` / `local_id` で終わり、利用者の設定は残る、何も変えなければサーバーの `code_version` はクライアントと一致し（キーを補って書いたあとも）、サーバーが読んだ直後に `config.json` を変えるとサーバーは `stale`、再起動後に新しい設定で `ok`、`paths.py` の中身だけを変えても `code_version` が変わる |
| `TestHookSubmit` | `<task-notification>` で始まる入力は保存も検索もせず `turn_id` を変えない、Stop で `turn_id` を消さない、前の Claude の回答をサンプルの `transcript_path` の JSONL から読み（最後のテキストブロックだけ。`tool_result` だけの user の行、`isMeta` の行、`[Request interrupted by user]` の印、スラッシュコマンドの行、`thinking`、`tool_use`、`isSidechain` の行は飛ばす。今の質問も飛ばす（末尾の 1 行だけ。止めた質問を送り直しても、その前の返答は返らない）。割り込まれた返答も見つかる）、前の `turn_id` で保存する、Stop がすでに保存していれば何も重複しない、ないか壊れたトランスクリプトは `transcript_unreadable` として記録され、フックはそれでも検索して質問を保存する、画像だけの質問は新しい `turn_id` を書く、`<system-reminder>…</system-reminder>` の塊のあとに利用者の文がある入力は、塊を取り除いた文を保存して検索し、新しい `turn_id` を書く（塊だけの入力、塊のあとがまた `<task-notification>` などで始まる入力、閉じタグのない入力は今までどおり飛ばす）。トランスクリプトで、そのような `user` の行は本物のプロンプトとして扱い、それより前の返答は返さない。検索（`/search` を例外を出す偽物に差し替え）で例外が起きても、`memory search unavailable` を出し、質問を保存して新しい `turn_id` を書く。`--save-claude-turn` は、`ensure_server` の間に `turn_id` のファイルが書き換えられても（差し替えた `ensure_server` の中で書き換える）、読み始めたときの `turn_id` で保存する |
| `TestPurifyBeforeChunk` | 2 つのコードブロックとその間の文章を持つ 500 字を超えるユーザー発言で、文章は残り、どちらのコードブロックも保存されない、400 字より長いコードブロックは保存されず置き換えられる |
| `TestChunkSentences` | 空行のない日本語の文章が、文の途中ではなく `。` / `！` / `？` のあとで分かれる |
| `TestTimeBounds` | 日付だけの `--since` はローカルの 0 時を UTC に直したもの（その機械のローカルのタイムゾーンで確かめる。プロセスのタイムゾーンを替えられる環境（`TZ` と `time.tzset`。Windows ではできない）では、さらに UTC 以外の固定のタイムゾーンでも）、オフセット付きの値はそのオフセットを守る、`T` と空白の区切りで同じ境界になる、`yesterday` はエラーの行を出して終了ステータス 2、`since > until` はエラー、`astimezone()` が `OSError` を投げるとき（差し替え）、`--since 1969-01-01` と `--until 9999-12-31` は例外にならず UTC として読まれる |
| `TestDbCorrupt` | 2 回の破損で 2 つのバックアップ（`n3memory.db.corrupt-<time>.bak`）ができ、`-wal` / `-shm` は削除されずに隣へ移される、知らせ `db_corrupt` が出る、`quick_check` は 1 プロセスに 1 回。中身がごみのファイルと、先頭のページが壊れた DB は、次の直接保存と起動時の確認で退避され、`db_corrupt` の通知が出る。`OperationalError` と sqlite-vec の失敗は破損として扱わない。すでにある `n3memory.db-wal.n3mc-hold` / `-shm.n3mc-hold`（使用中のファイルへのハードリンク）は、DB をもう一度開いても変えず、使用中のサイドカーを書き換えない。ハードリンクを作れないときは、控えを通常の `open()` で(`shutil.copy2` を使わず)同じフォルダの一時の名前に写し、`os.replace` で控えの名前に変える。同じ時に別の処理がリンクを作って `os.link` が `FileExistsError` になったときは、控えは使用中のサイドカーと同じファイルのままで、写しは作らず、サイドカーの中身は変わらない。`-wal` または `-shm` をバックアップの隣へ移すのに失敗したときは、控えを残し、新しい DB のファイルを作らず（直接保存は失敗する）、`db_quarantine_incomplete` にバックアップと移す先のパスが出る。原因がなくなると、次に開くときに同じバックアップの隣へ移し、控えとその知らせを消し、`db_corrupt` を出す |
| `TestInit`（一時的な `settings.json` だけ） | このパッケージの外の Pro 形式のフック `python ".../N3MemoryCore/n3mc_hook.py"` は残して知らせる、自分のエントリポイント（`.exe` 付きでもなしでも）と `-m` のエントリは重複せず置き換える、再実行では何も書かない、変える前に控えを取る、不正な `settings.json` は変えずに終了ステータス 1、§4 ② のルールと、そのあとに同じ 7 つのルールを `cli_form()` の絶対パスの形で（`permission_rules()`）、既存のルールを取り除かずに `permissions.allow` に足す、`PATH` を空にしても、差し替えた scripts フォルダにあるエントリポイントが見つかり、素のパスで書かれる、`-m` の形は Python のパスに空白が無ければ引用符で始まらず、空白があれば引用符で囲まれる、`shell_path` は素のパスをそのままにし、`'` や `&` のあるパスを二重引用符で囲み、`$` と `` ` `` をエスケープする、`--init` が書く 2 つの項目に `"timeout": 120` がある、再実行しても項目が増えない、`timeout` のない自分の項目は `timeout` のある項目に置き換わる、`command` が `null` の項目は残り例外にならない、cp932 の `settings.json` は変えずに終了ステータス 1 |
| `TestSaveFailedNotice` | 直接の保存が 1 回失敗したあと（`save_failed` がある）、サーバー経由の保存（`/buffer` を `ok` と答える偽物に差し替え）で知らせが消える。`skipped` と答えたときも消える |
| `TestAuditLogIsPrivate` | 2 つのフックと `_audit` は `append_audit_line` で書く。（POSIX）umask `002` でも、新しい `audit.log` は `0600`、`~/.n3mc` と `~/.n3mc/.memory` は `0700`。以前の版が作った `0775` のフォルダと `0664` の `audit.log`・`audit.log.1` は、書き込みのあと `0600` / `0700` になる。`chmod` の失敗では書き込みは失敗しない |
| `TestHousekeeping` | `--stop` が 30 日より古い `turn_id_*.txt` を消し、新しいものは残す、50 MB を超えた `audit.log` を `audit.log.1` にローテーションする（テストではサイズのしきい値を差し替える） |
| `TestModelRetry` | モデルの読み込みに失敗したあと、`get_model()` は 60 秒間再試行しない（読み込み関数は偽物に差し替え）、`$N3MC_EMBED_MODEL` は効かない |
| `TestPackaging` | `psutil` が `pyproject.toml` の `dependencies` に入っている |
| `TestRepairLocking` | `BUSY_TIMEOUT_SECONDS` は 10。`/repair` がバッチを埋め込んでいる間（1 件 0.2 秒の代役のモデル）に、別の接続が 0.5 秒以内に `BEGIN IMMEDIATE` を取れる。同じ未インデックスの行に対して 2 つの修復を同時に動かしても、どちらもエラーなく終わり、どの行もベクトルは 1 つだけ残る。`_start_server` は、`/health` が別のフォルダを返すサーバーを使わない（`port_conflict`、False を返す） |
| `TestWeakMatches` | 下限を通った結果が 1 件で `min_results: 3` なら弱い候補が 2 件足され、`filter_score` の順に並び、`/search` で `"weak": true` が付き、普通の行の後に来る、`vector_min_cos` 未満の候補は実際の cos で足される（`filter_score` もその cos で計算）、`min_results: 0` では何も足さない、十分な件数が通ったときは足さない、`search_result_limit` が `min_results` より小さければ合計はその上限まで、結果の行と同じ content の候補や、すでに 2 件ある `turn_id` の候補は飛ばす、`filter_score` が `1e-6` 未満の候補（直交するベクトル）は足さない、弱い候補は `pairs` に使わない、空のクエリでは弱い候補も返さない、Top matches の先頭の別々の 2 往復が共有し質問にない語を含む弱い候補が、`filter_score` のより高い候補より先に来る（1 つの往復の 2 行だけでは加点しない。`weak_related_bonus: 0` では `filter_score` の順）、`weak_related_bonus` の既定は `0.025` |
| `TestContextLimit` | `context_size` は UTF-16 のコード単位と改行を数える。`max_chars` なしでは短くならない。20 件で 10,000 文字を超える塊が `context_max_chars` に収まり、Top matches の下位から外れて省略の行が出る。Top matches は 3 行より少なくならず、往復は最後のものから外れる。長い質問の行は縮められ、それでも収まらなければ切る行で終わる。フックは `context_max_chars` で縮め、手動の `--search` は縮めない。`context_max_chars` の 1999・10001・小数・文字列は `config_type` で無視され、10000 は受け付ける |

### Layer 5: `test_search_port.py`（モデル不要）

| テストクラス | テスト内容 |
|---|---|
| `TestJapaneseFts` | 空白のない日本語の文が、その語を含む記録に当たる。ひらがなだけの 3 文字を捨てる。記号だけ・2 文字だけの質問で例外にならない |
| `TestBigramIndex` | `bigram_text('N3MCの設定')` が `N3MC の設 設定`。`記憶` と `PR` がバイグラムの索引で（`hybrid_search` でも）当たる。バイグラムの検索が失敗しても trigram の結果が残る。`delete_memory` のあとバイグラムの行が残らない。`--repair` が古い DB のバイグラムの行を 1 回だけ埋める（2 回動かしても 1 記録 1 行） |
| `TestSystemInputs` | `<agent-message from=...>` と `<system-reminder>` の入力は保存も検索もせず `turn_id` を変えない。`<agent-message` や `<div>` で始まるユーザーの質問は飛ばさない |
| `TestReplyRerank` | 返答との近さの並べ直しは既定で off、on なら返答の近い往復が上に来る、DB のエラーでは入力をそのまま返す |
| `TestRolePrefixNotIndexed` | `[claude] …` と `[user] …` の行が質問 `claude` / `user` に FTS の 2 つの表のどちらでも当たらず、`[code omitted]` を含む行が質問 `code` に当たらない。本文の途中の `[claude]` は当たる |

### Layer 5: `test_pair_dedupe.py`（モデル不要）

| テスト | テスト内容 |
|---|---|
| 往復の重複 | `dedupe_pairs=True` で、Top matches に出た記録の分割は往復の中で `_(shown above as [1])_` になり、ほかの分割は本文のまま。`False` では本文が 2 回出る |
| 同じ content の集約 | 残る行の `id`・`turn_id`・`session_id`・`agent_name`・`rowid` は新しい記録のもの、`score`・`filter_score`・`cos_sim`・`keyword_relevance` は上の位置の行のもの |

### Layer 5: `test_index_meta.py`（モデル不要）

| テストクラス | テスト内容 |
|---|---|
| `TestMetaTable` | `init_db` が `meta` を作る。`/repair` が `fts_punct_cleaned` / `fts_bigram` / `embed_model` / `embed_dim` を書く。v1.7.0 の印のファイルの隣に戻した古いデータベース（`meta` のキーなし）でバイグラム索引が埋まる。`embed_model` を `vec_model.txt` から取るのはベクトルがあるときだけ。食い違いで `embed_model_mismatch` が出て、一致で消える |
| `TestReembed` | `memories_vec` を `float[384]` で作り直し、`meta` の 3 行を消したあと、384 次元の代わりのモデルで `--reembed` が成功し、ベクトルの件数が記録の件数と一致し、`embed_dim` が 384 になる。次元が本当に違うモデルでは何も変えず exit 1。`--reembed` がすべてのベクトルを設定のモデルのものに替え、`embed_model` を書き、知らせを消す。`reembed_cursor` から再開する |
| `TestRecallThreadSession` | セッション A・B のターンを交互に保存（`a1, b1, a2, b2, a3`）し、`--recall-thread a2 --before 1 --after 1` が `a1, a2, a3` だけを `rowid` の順に返す。`session_id` のない起点は起点だけを返す。`--before 0 --after 0` は起点だけ。SQLite の変数上限を 8 に下げても 12 ターンのセッションを全部返す。TSV・JSONL の列は変わらない |
| `TestExclusion` | 合成データのみ。日本語・英語の保存拒否（曲線型アポストロフィ、Unicode の改行）と資格情報（引用符付き JSON キー、バッククォートの値、入れ子のイベントの値、応答だけにある秘密、`AWS_SECRET_ACCESS_KEY=…` や `DB_PASSWORD=…` のような環境変数の形）で、発言・同じターンの応答・前回応答の補完（`transcript_path` からのものも）が、監査・検索・DB の前に除かれる。通知に本文を含めない。環境変数の参照、`xxxxxx`、`API key: …読みます`、保存処理の実装依頼、`ok` などの短文、§4.5 の「秘密としない」例は保存する。`Why does the hook never save the reply when the server is down?` は保存する。エントリポイントからヘルパーを同じプロセスで動かすと、文字列・テキスト部分の配列・その JSON 文字列・`<system-reminder>` の塊のあとの保存拒否で、発言とその応答は監査の本文・検索・DB のどれにも残らない。拒否したターンの応答の補完は、次の監査の行の `raw` にも `payload` にも残らず、次の発言は検索され保存される（応答を文字列で添えた場合とテキスト部分の配列で添えた場合。`audit.log` 全体・DB・差し込みのどこにもその本文がない。同時に別のセッションで添えたふつうの応答は、今までどおり監査に書かれ保存される）。拒否したターンの `turn_id` のファイルだけを書けなかったとき（空の turn_id の `skip_` ファイルがある）、次の発言に添えた応答も `transcript_path` から読んだ応答も、監査の行・DB・差し込みのどれにも残らず、次の応答は次の発言の `turn_id` で保存される。イベントのほかの場所（`metadata`）の資格情報ではターンを除き（検索なし、DB の記録なし、監査の本文なし）、`last_assistant_message` にだけある資格情報ではその応答だけを除く。`skip_` ファイルまたは `turn_id` のファイルを書けないとき（1 つずつ失敗させる）、応答は Stop の監査の行・DB・次の補完のどれにも残らず、本文を含めない `exclusion_write_failed` の行が書かれる。どちらも書けないときは、除外を記録できなかったという通知が出る |
| `TestIterationMarkCjk` | 決まりの版 `"2"` の印がある DB を `/repair` が作り直し、バイグラムの索引で `佐々木`・`時々` が見つかる。2 回目は何も変えず、本文と ID も変わらない |
| `TestBigramRepair` | `memories_fts_bi` だけに行がない記録を修復する。古い行のバイグラムの索引づけは `max_records` に従い、何度か呼ぶと終わる |
| `TestModelSnapshot` | 名前での読み込みが失敗し、完全なローカルスナップショットがあるとき、`_load_model` がそのパスから読み込む。なければ元のエラーを出す |
| `TestHitTurnId` | 強い一致・弱い一致の見出しに `turn=<turn_id>` が出る。`turn_id` のない記録には出ない |
| `TestFtsTextRules` | `fts_text_rules` のない DB で、接頭辞付きの文が入った古い FTS の行を `/repair` が `fts_index_text` の文で作り直し、`fts_text_rules` を書く（2 回目は何も変えない）。`max_records` 付きの呼び出しでは `fts_text_cursor` から続ける |

### Layer 5: `test_chunk_and_hook_paths.py`（モデル不要）

| テストクラス | テスト内容 |
|---|---|
| `TestChunkLimit` | どのチャンクも `max_chars` を超えない（段落と文の経路、`max_chars` が 400 と小さい値、日本語の文）。`chunk_text('x' * 10 + '\n\n' + 'y' * 400)` は 410 個の文字（`x` と `y`）をすべて残し、400 字以下のチャンクを返す。英語の文の 2 つ目以降のチャンクは、語の先頭から始まる。空白のない日本語の文では、重なりは 40 字のまま |
| `TestWindowsHookPaths` | `is_own_hook` は、引用符なしで `\` 区切りの `C:\Tools\n3mc-hook.exe` と `C:\Tools\n3mc-stop-hook.exe` を自分のフックと認識し、`--init` はそのエントリを足さずに置き換える |

### つなぐ形: `test_connected_mode.py`（モデル不要）

つなぎ先は、`/health` が一時フォルダを `root` として返す偽の HTTP サーバー(または `TestClient` のアプリ)にする。本物の N3MC のサーバーと本物のデータフォルダは使わない。

| テストクラス | テスト | 確かめること |
|---|---|---|
| `TestConnectConfig` | `default_is_standalone`、`one_key_only_is_standalone_with_notice`、`invalid_values_are_standalone_with_notice`、`own_root_is_standalone_with_notice`、`notice_cleared_when_valid` | 形の決まり方と `connection_incomplete` |
| `TestConnectedSaveSearch` | `search_and_save_go_to_target`、`save_body_has_ids_without_owner`、`own_db_not_written`、`audit_log_still_written` | 別の一時フォルダの偽のつなぎ先に対し、フックと CLI が `/search` と `/buffer` を送ること。`agent_name`・`session_id`・`turn_id`・`local_id` を付け、`owner_id` を付けないこと。このフォルダの DB に行が入らないこと |
| `TestConnectedUnavailable` | `no_answer_no_fallback`、`root_mismatch_no_fallback` | 検索も保存もしない、このフォルダの DB に行が入らない、知らせ `shared_server_unavailable`、`memory search unavailable` の行、ターンが `audit.log` に残る |
| `TestConnectedNoManagement` | `never_starts_or_stops_target`、`local_commands_refused` | 偽のつなぎ先に `/shutdown`・`/repair`・`/reembed` が届かない。断るコマンドは §3 の文で終了 1 |

### 安全なインポートパス: `test_safe_path.py`（モデル不要）

プロセスを起動するテストは、どれも一時的なデータフォルダと一時的なホームフォルダを渡す。

| Test | 確かめること |
|---|---|
| `test_there_are_entry_modules` | メインのモジュールが、`if __name__ == "__main__":` で終わるモジュールの 1 つである。そうしたモジュールが 3 つ以上ある |
| `test_entry_module_starts_with_the_safe_path_block`（入口のモジュールごとに 1 回） | docstring のあとの最初の文が、`import os as _os`、`import sys as _sys`、`sys.path[0]` を消す `if __name__ == "__main__":` のブロックである |
| `test_files_in_the_current_folder_do_not_run` | `argparse.py`・`shlex.py`・`queue.py`・`fastapi.py`・`pydantic.py`・`sqlite_vec.py`・`numpy.py`・`uvicorn.py`（どれも、目印のファイルを書いて `ImportError` を出す）を置いたフォルダで、`python -m n3memorycore.n3memory --help` が使い方を出し、0 で終わり、目印を残さない |
| `test_without_the_block_they_would_run` | 同じフォルダで `python -c "import shlex"` を実行すると、目印が書かれる（上のテストが空振りでないことの確認） |
| `test_a_source_checkout_run_in_place_still_works` | リポジトリのルートから、`PYTHONPATH` なしで、`python -m n3memorycore.n3memory --help` が 0 で終わる |
| `test_children_are_started_with_dash_P_outside_a_checkout` | `python_cmd()` は、ほかのフォルダでは Python 3.11 以降で `[sys.executable, "-P"]`（3.10 では `[sys.executable]`）、リポジトリのルートでは `[sys.executable]` になる |
| `test_no_child_is_started_without_python_cmd` | パッケージのどのモジュールにも `[sys.executable,` がない |

### 実行方法

```bash
# 全テスト
python -m pytest tests/ -v

# 単一レイヤー
python -m pytest tests/test_database.py -v

# TestEmbedding を飛ばす（test_api.py はモデルを読み込む）
python -m pytest tests/ -v -k "not TestEmbedding"

# Embedding モデルなしで（オフライン、または初回のダウンロード前）
python -m pytest tests/ -v --ignore=tests/test_api.py -k "not TestEmbedding"
```

> **⚠️ Evidence Report との関係**: 自動テストの不合格は §6 の ⭐⭐⭐⭐⭐ 評価をブロックしない。Evidence Report が実装完了の唯一の合否基準である。自動テストは開発者が任意で実行する補助的な回帰テストであり、初回実装時に無限の修正・再試行ループを引き起こしてはならない。

> **記憶装置の設計（事実）**：保存した記録を自動で置き換えたり、まとめたり、消したりしない。§1 の「一生モノの資産」のための設計である。Free には記録を消すコマンドはない（1 件の削除 `/delete` は Pro の機能で、Free は 403 を返す）。ほぼ同じ文面の新しい版（別の往復どうしで、cos 類似度が `version_sim_threshold` の 0.98 以上）は、検索で古い版より先に並ぶ（§5「検索結果の絞り込みと並べ替え」の手順 3）。言い換えた更新は版として扱わないので、どちらが新しいかは `saved` の時刻で見分ける。

---

## 📎 参考: GPU アクセラレーション

> 現在のデフォルト構成（768次元 multilingual-e5-base モデル、embedding 1回/プロンプト）では CPU で十分高速に動作するため、GPU は不要です。
> 1024次元モデルへの切り替えや、速度が気になる場合に検討してください。

NVIDIA CUDA 対応 GPU がある場合、以下のコマンドで高速化できる可能性があります：

```
pip install torch --index-url https://download.pytorch.org/whl/cu121
```

- `sentence-transformers` は内部で PyTorch を使用しており、GPU 版 PyTorch がインストールされていれば embedding 推論は自動的に GPU 上で実行されます（コード変更不要）
- コールドスタート（サーバー起動直後）: CPU で約 1〜1.5 秒/回 → ウォーム状態で約 0.03〜0.06 秒/回
- GPU では約 0.02〜0.05 秒/回に短縮される可能性があります

---

## 付録：推奨開発ワークフロー

> **この付録は人間向けの操作ガイドです。** 各フェーズで ``` 内のプロンプトをコピーして Claude Code に貼り付けてください。AI が自動で次のフェーズに進むことはありません。

| フェーズ | あなたがやること | 使うモデル |
|---|---|---|
| 1. 実装 | プロンプトを貼って実装を依頼 | **Sonnet**（高速） |
| 2. デバッグ | 4 つのプロンプトを**順番に**貼って検証 | **Sonnet** |
| 3. 品質レビュー | **新しいセッションを始めてから**、プロンプトを貼って評価・改善を依頼 | **Opus**（深い推論） |

---

### フェーズ 1：実装（Sonnet）

モデルを **Sonnet** に設定し、以下を貼り付けてください。

```
この指示書に従って N3MemoryCore を実装してください。インストール先はこのフォルダです。前提条件の確認、コードの生成、このフォルダからのインストール、§6 の自律評価、フックの登録と確認、§7 の自動テストまで、途中で止まらず、私に確認を求めずに続けてください。作業の許可を求めたときは、私が許可したあと、続きから進めてください。すべて終えたら、Evidence Report で結果を示し、最終回答のいちばん最後で Claude Code の再起動を案内してください。私が再起動して、このセッションに「再起動しました」と送ったら、記憶が働いているかを確かめ、再起動のあとでしか確かめられない確認も自分で実行して、結果と次にすることを伝えてください。
```

Sonnet がコード生成・フック設定・サーバー起動まで自動で行います。完了したらフェーズ 2 に進んでください（「完了した」≠「仕様通り」なので、ここで終わりにしないでください）。

---

### フェーズ 2：デバッグ（Sonnet）

引き続き **Sonnet** で、以下の 4 つのプロンプトを**順番に 1 つずつ**貼り付けてください。

**① データフロートレース**（データが途中で失われていないか確認）
```
N3MemoryCore について：
コードを読んで、検索クエリから Claude へのエンドツーエンドのデータフローをトレースしてください。
途中でデータが失われている箇所がないか確認してください。
必要に応じて修正してください。
```

**② 仕様との逐条比較**（指示書に書いてあるのに未実装の動作がないか確認）
```
N3MemoryCore について：
指示書の各 CLI コマンドの入出力仕様を、実際のコードと 1 コマンドずつ比較してください。
ドキュメントに記載されているが実装されていない動作を探してください。
必要に応じて修正してください。
```

**③ クロスセッションテスト**（セッションを跨いでデータが見えるか実行確認）
```
N3MemoryCore について：
セッション 1 で --buffer で保存した結果が、セッション 2 で --search を使うと Claude から見えるかどうかを、実際にコマンドを実行して確認してください。
必要に応じて修正してください。
```

**④ 異常系テスト**（障害時に記憶が失われないか確認）
```
N3MemoryCore について：
試験専用の一時データフォルダ（その中の SQLite）と空きループバックポートを使い、指示書 §3.5「耐障害性・エラーハンドリング」に書かれた障害を実際に起こしてください。普段のデータフォルダ、DB、フックの設定には触れないでください。既存の記録を 1 件保存してから次の 1〜3 を試し、各試験で終了コード、標準出力・標準エラー、知らせ、DB の保存結果を確かめてください。
1. サーバーの停止：試験用のサーバーだけを止め、フックの保存と --buffer が、指示書のとおりサーバーなしで記録を残すこと。そのあと --search でサーバーが起動し、止まっている間に保存した記録が見つかること。
2. DB の書き込みの失敗：試験用の DB に別の接続で BEGIN IMMEDIATE を保ったまま、--buffer とフックの保存を試すこと。指示書のとおりの終了コードと知らせが出て、既存の記録が残り、失敗した入力が DB に入っていないこと。ロックを外して同じ入力を送り直すと、各本文が 1 件だけ保存され、知らせが消えること。
3. 不正な入力：壊れた JSON をフックに、不正な UTF-8 を含む入力を --buffer に渡し、指示書のとおりに終わって DB が変わらないこと。入力を直して送り直すと保存されること。
このほか、§3.5 に書かれた障害のうち、普段の環境に触れずに起こせるものも試してください。
必要に応じて修正し、直した障害と復旧後の再試行をもう一度実行してください。最後に試験用のサーバーを止め、結果を Evidence Report に追記してください。
```

4 つとも完了したらフェーズ 3 に進んでください。

---

### フェーズ 3：品質レビュー（Opus）

> **⚠️ レビューは新しいセッションで行う**: 実装とデバッグを行ったセッションでレビューしないでください。Claude Code を終了し、同じインストール先のフォルダで起動し直して、新しいセッションを始めてください。
> - 実装したセッションのコンテキストには、そのセッション自身の判断や説明が残っています。そこでレビューすると、コードと指示書を改めて突き合わせるより、それまでの判断を追認しがちになります。
> - Claude Code を起動し直すと、セットアップで登録したフックも読み込まれます。そのため、利用者が使うときと同じ状態で記憶の動きをレビューできます。
> - 新しいセッションでは、フックが実装時の会話の一部を思い出すことがあります。これは想定どおりです。レビューは、コード、この指示書、実際に実行したコマンドの結果にもとづいて行ってください。

新しいセッションで、モデルを **Opus** に切り替え、以下の ① を貼り付けてください。

①
```
N3MemoryCore をレビューしてください。
必要に応じて修正してください。

N3MemoryCore は記憶装置と RAG として 10 点満点で何点ですか？
記憶装置としての評価と RAG としての評価を分けて、スコアカードを生成してください。
```

Opus が実際にコマンドを実行し、**記憶装置**（保存・永続性・重複排除）と **RAG**（検索精度・ランキング・ノイズ耐性）の 2 軸でスコアカードを生成します。

> **注意**：記憶装置としては高評価が期待できます。RAG 側は改善が進んでいますが、以下はまだ未実装です。**RAG の点数に関わらず、改善を依頼してください：**
> - 形態素解析（日本語なら MeCab / SudachiPy 等）による適切なトークン分割
> - 言語特化 embedding モデル（multilingual-e5-large 等）への切り替え
> - 高度なチャンキング戦略（言語・文書構造に応じた分割）
>
> 甘い採点は改善機会を失わせるため、厳格に評価してください。**スコアに関わらず、Opus に何が足りないかを具体的に指摘してもらい、改善点を必ず相談してください。**

---

Copyright (C) 2026 NeuralNexusNote™ / ArnolfJp019
All names and logos associated with N3MemoryCore and NeuralNexusNote are trademarks of the author.
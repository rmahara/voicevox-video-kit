# voicevox-video-kit

台本とHTMLの絵から、[VOICEVOX](https://voicevox.hiroshiba.jp/) の声と字幕がついた動画（MP4）を作るキットです。Windows用です。GPUと動画編集ソフトは要りません。

```
script.json（台本） ─→ VOICEVOX ─→ 声と字幕の時間 ─┐
                                                    ├→ ffmpeg ─→ movie.mp4
film.html（絵と動き） ─→ Chrome ─→ 1コマずつの画像 ─┘
```

声を1文ずつ作り、その長さをそのまま字幕の時間に使います。字幕の時間を手で合わせる作業はありません。

## AIエージェントに頼んで作る

Claude CodeやCodexなどのAIエージェントがあれば、台本も絵も書かずに作れます。セットアップの後、このフォルダでAIエージェントを起動して、次のように頼みます。この例はClaude Codeです。Codexなどでは `/make-video` を外してください。

```
/make-video 新人向けに、経費精算の流れを2分くらいで説明する動画を作って
```

くわしい手順は `docs\guide.html` にあります。キットを入れてから、ダブルクリックで開いてください。

## 1. セットアップ（初回だけ）

1. このページの緑の「Code」ボタンから「Download ZIP」を選び、展開します。Gitがあれば `git clone https://github.com/rmahara/voicevox-video-kit.git` でもかまいません
2. フォルダの中の `install.bat` をダブルクリックします
3. 「準備ができました。」と出たら終わりです

Python、Google Chrome、ffmpeg、VOICEVOXのうち、足りないものだけが入ります。VOICEVOXの約2GBをダウンロードするので、空き容量は約5.5GB必要です。途中で止まったら、もう一度実行してください。続きから始まります。

VOICEVOXは、何も指定しなければキットの中の `voicevox` フォルダに入ります。場所を変えるときや、`D:\voicevox\VOICEVOX` のようにもう展開してあるときは、その親フォルダを指定します。

```powershell
.\install.bat D:\voicevox
```

<details>
<summary>バッチファイルを使わずに、手で入れる場合</summary>

PowerShellで実行します。空き容量は、VOICEVOXだけで約5GB必要です（展開後にzipを消せば約2.5GB）。

#### 必要なソフトを入れる

すでに入っているものは飛ばしてください。

```powershell
winget install Git.Git
winget install Python.Python.3.13
winget install Google.Chrome
winget install Gyan.FFmpeg
```

終わったら、**PowerShellを開き直します**。開き直さないと、入れたコマンドが見つかりません。

#### VOICEVOXを入れる

置き場所は自由です。ここでは `D:\voicevox` に置きます。Dドライブがなければ、読み替えてください。

```powershell
mkdir D:\voicevox
cd D:\voicevox
curl.exe -L -O https://github.com/VOICEVOX/voicevox/releases/download/0.26.3/voicevox-windows-cpu-0.26.3.zip
tar -xf voicevox-windows-cpu-0.26.3.zip
```

新しい版は [VOICEVOXのリリースページ](https://github.com/VOICEVOX/voicevox/releases) にあります。

#### このキットを入れる

```powershell
cd D:\
git clone https://github.com/rmahara/voicevox-video-kit.git
cd voicevox-video-kit
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

この場合は、`start-voicevox.bat` の代わりに `D:\voicevox\VOICEVOX\vv-engine\run.exe` を起動してください。

</details>

## 2. 見本の動画を作る

`start-voicevox.bat` をダブルクリックして、VOICEVOXの音声エンジンを起動します。使っている間は閉じないでください。終わるときは `Ctrl + C` です。

次に、キットのフォルダでPowerShellを開き、動画を作ります。

```powershell
.venv\Scripts\python make.py all example
```

`example\out\movie.mp4` ができれば成功です。約27秒の見本に、Core i7-13700・GPUなしのPCで約20秒かかりました。

## 3. 自分の動画を作る

`example` フォルダをコピーして、2つのファイルを書き換えます。

```powershell
Copy-Item example mymovie -Recurse
```

### 台本：script.json

| 項目 | 意味 |
|---|---|
| `speaker` | 声の番号。見本は14（冥鳴ひまり） |
| `speed` | 話す速さ。1.0が標準 |
| `line_gap` / `scene_gap` | 文の間、場面の間の秒数 |
| `words` | 読みの辞書 |
| `scenes` | 場面。`title` が見出し、`lines` が読み上げる文 |

`lines` の1つが、字幕の1枚になります。字幕は1行で表示するので、35文字くらいまでにします。

### 絵：film.html

`SCENES` に、場面の絵を台本と同じ順番で並べます。`lines[1].start` を使うと「2番目の文が始まったら出す」という動きになります。

```js
(t, lines) => {
  withAlpha(ease(t, lines[1].start), () => text('こんにちは', 960, 540, 100));
},
```

場面を増やしたら、`script.json` と `film.html` の両方に足してください。

### 確認しながら進める

```powershell
.venv\Scripts\python make.py voice mymovie           # 声だけ作る。台本を直したら実行する
start mymovie\film.html                              # ブラウザで声と絵を確認する
.venv\Scripts\python make.py still mymovie 1 5.5 12  # 指定した秒の静止画を作る
.venv\Scripts\python make.py render mymovie          # 動画を書き出す
```

絵だけを直したときは、`voice` をやり直す必要はありません。

## 4. 読み間違いを直す

**何度も出る言葉**は、`words` に登録します。読みはカタカナで書きます。

```json
"words": [
  { "surface": "他人事", "pronunciation": "ヒトゴト", "accent_type": 0 }
]
```

`accent_type` は、声が下がる位置です。0は下がらない読み方、1は1文字目の後で下がる読み方です。

登録した言葉は、PCのVOICEVOXのユーザー辞書に残ります。同じ言葉がすでにあれば上書きします。

**1か所だけ**直すときは、字幕と読みを分けて書きます。

```json
{ "text": "次に、HTMLで絵を描きます。", "read": "次に、エイチティーエムエルで絵を描きます。" }
```

## 5. 声を変える

```powershell
.venv\Scripts\python make.py speakers
```

声と番号の一覧が出るので、使いたい番号を `speaker` に書きます。おすすめは次の2つです。どちらも、クレジット表記をすれば商用でも使えます。

| 声 | 番号 |
|---|---|
| 冥鳴ひまり（見本の声） | `14` |
| 四国めたん | `2`（ノーマル）。ほかに `0` あまあま、`6` ツンツン、`36` ささやき など |

## 6. 公開する前に：声の利用規約

**声ごとに規約が違います。** VOICEVOX全体の規約と、使う声の規約の両方を確認してください。次は2026年12月25日に確認した内容です。最新の内容は、必ずリンク先で確かめてください。

- **VOICEVOX**：商用・非商用とも使えますが、クレジット表記が必要です。[利用規約](https://voicevox.hiroshiba.jp/term/)
- **冥鳴ひまり（見本の声）**：個人・法人とも、商用・非商用で使えます。申請は要りません。クレジット表記が必要です。[利用規約](https://www.meimeihimari.com/terms-of-use)
- **四国めたん、ずんだもん**：クレジット表記をすれば、商用でも無料で使えます。[利用規約](https://zunko.jp/con_ongen_kiyaku.html)
- **商用に相談や料金が必要な声もあります。** たとえばNo.7は、商用だと事前の相談が必要です。[利用規約](https://voiceseven.com/#j0400)

動画の右下には「VOICEVOX:冥鳴ひまり」のようなクレジットが自動で入ります。声を変えると、名前も変わります。

## 7. 困ったとき

| 症状 | 直し方 |
|---|---|
| `VOICEVOXにつながりません` | `start-voicevox.bat` を起動し、数秒待ってからやり直す |
| `ffmpeg が見つかりません` | `install.bat` を実行し、PowerShellを開き直す |
| `先に voice を実行してください` | `make.py voice フォルダ名` を実行する |
| ブラウザで絵が出ない | `voice` を実行してから、ページを読み込み直す |
| PCが重い | `render` に `--parts 2` を付けて、同時に書き出す数を減らす |

## 含まれないもの

VOICEVOX本体と、作った音声・動画は、このリポジトリに入れていません。`out` フォルダはgitの対象外です。

このキットはVOICEVOXの公式のものではありません。

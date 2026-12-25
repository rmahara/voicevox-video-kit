# 台本・絵・声の書き方

## 台本と絵の書き方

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

## 読み間違いを直す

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

## 声を変える

```powershell
.venv\Scripts\python make.py speakers
```

声と番号の一覧が出るので、使いたい番号を `speaker` に書きます。おすすめは次の2つです。どちらも、クレジット表記をすれば商用でも使えます。

| 声 | 番号 |
|---|---|
| 冥鳴ひまり（見本の声） | `14` |
| 四国めたん | `2`（ノーマル）。ほかに `0` あまあま、`6` ツンツン、`36` ささやき など |

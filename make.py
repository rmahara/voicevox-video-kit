"""台本(script.json)と絵(film.html)から、VOICEVOXの声つき動画を作る。

    python make.py voice  example          声と字幕の時間を作る
    python make.py still  example 1 5.5    指定した秒の静止画を作る
    python make.py render example          動画を書き出す
    python make.py all    example          voice と render を続けて行う
    python make.py speakers                使える声と番号の一覧を出す
"""
import argparse
import base64
import json
import shutil
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import wave
from pathlib import Path

FPS = 30
FRAMES_PER_CALL = 10
WIDTH, HEIGHT = 1920, 1080
DEFAULT_ENGINE = "http://127.0.0.1:50021"
DEFAULT_SPEAKER = 14  # 冥鳴ひまり(ノーマル)


class KitError(Exception):
    """使う人に直し方を伝えるためのエラー。"""


# ---- VOICEVOX ----

def call_engine(engine, method, path, params=None, body=None):
    query = "?" + urllib.parse.urlencode(params) if params else ""
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        engine + path + query, data=data, method=method,
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return response.read()
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")
        raise KitError(f"VOICEVOXがエラーを返しました: {path} {e.code} {detail}") from e
    except OSError as e:
        raise KitError(f"VOICEVOXにつながりません({engine})。VOICEVOXを起動してください。") from e


def print_speakers(engine):
    for person in json.loads(call_engine(engine, "GET", "/speakers")):
        styles = "  ".join(f"{style['id']}:{style['name']}" for style in person["styles"])
        print(f"{person['name']}  {styles}")


def find_speaker_name(engine, speaker):
    for person in json.loads(call_engine(engine, "GET", "/speakers")):
        if any(style["id"] == speaker for style in person["styles"]):
            return person["name"]
    raise KitError(f"speaker {speaker} が見つかりません。make.py speakers で番号を確認してください。")


def register_words(engine, words):
    """読みをVOICEVOXのユーザー辞書に登録する。同じ単語があれば上書きする。"""
    def normalize(text):
        return unicodedata.normalize("NFKC", text)

    current = json.loads(call_engine(engine, "GET", "/user_dict"))
    ids = {normalize(word["surface"]): key for key, word in current.items()}
    for word in words:
        params = {"surface": word["surface"], "pronunciation": word["pronunciation"],
                  "accent_type": word.get("accent_type", 0)}
        key = ids.get(normalize(word["surface"]))
        if key:
            call_engine(engine, "PUT", f"/user_dict_word/{key}", params)
        else:
            call_engine(engine, "POST", "/user_dict_word", params)


def synthesize(engine, script, text):
    speaker = script.get("speaker", DEFAULT_SPEAKER)
    query = json.loads(call_engine(engine, "POST", "/audio_query",
                                   {"text": text, "speaker": speaker}))
    settings = {**query, "speedScale": script.get("speed", 1.0), "outputStereo": False}
    return call_engine(engine, "POST", "/synthesis", {"speaker": speaker}, settings)


def read_script(project):
    path = project / "script.json"
    try:
        script = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as e:
        raise KitError(f"台本がありません: {path}") from e
    except json.JSONDecodeError as e:
        raise KitError(f"台本の書き方が違います: {path} {e.lineno}行目 {e.msg}") from e
    if not script.get("scenes") or not all(s.get("lines") for s in script["scenes"]):
        raise KitError("scenes と、その中の lines を1つ以上書いてください。")
    return script


def make_voice(project, engine):
    """1文ずつ声を作ってつなぐ。各文の長さを、そのまま字幕の時間にする。"""
    script = read_script(project)
    speaker_name = find_speaker_name(engine, script.get("speaker", DEFAULT_SPEAKER))
    register_words(engine, script.get("words", []))
    voice_dir = project / "out" / "voice"
    voice_dir.mkdir(parents=True, exist_ok=True)

    line_gap, scene_gap = script.get("line_gap", 0.3), script.get("scene_gap", 0.8)
    chunks, scenes, now, rate = [], [], 0.0, None

    def add(pcm):
        nonlocal now
        chunks.append(pcm)
        now += len(pcm) / 2 / rate

    def silence(seconds):
        return b"\0\0" * int(seconds * rate)

    for s, scene in enumerate(script["scenes"]):
        scene_start, lines, started = now, [], time.time()
        for n, line in enumerate(scene["lines"]):
            item = {"text": line} if isinstance(line, str) else line
            path = voice_dir / f"{s + 1:02d}_{n + 1:02d}.wav"
            path.write_bytes(synthesize(engine, script, item.get("read", item["text"])))
            with wave.open(str(path)) as f:
                rate, pcm = f.getframerate(), f.readframes(f.getnframes())
            if n == 0:
                add(silence(scene_gap / 2))
            start = now
            add(pcm)
            lines.append({"text": item["text"], "start": round(start, 3), "end": round(now, 3)})
            is_last = n == len(scene["lines"]) - 1
            add(silence(scene_gap / 2 if is_last else line_gap))
        scenes.append({"title": scene.get("title", ""), "start": round(scene_start, 3),
                       "end": round(now, 3), "lines": lines})
        print(f"場面{s + 1}: 声 {now - scene_start:.1f}秒 / 作成 {time.time() - started:.1f}秒")

    with wave.open(str(project / "out" / "narration.wav"), "wb") as f:
        f.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        f.writeframes(b"".join(chunks))
    timing = {"total": round(now, 3), "credit": f"VOICEVOX:{speaker_name}", "scenes": scenes}
    (project / "out" / "timing.js").write_text(
        "window.TIMING = " + json.dumps(timing, ensure_ascii=False, indent=1) + ";\n",
        encoding="utf-8")


# ---- 絵と動画 ----

def run_ffmpeg(args, **options):
    return subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True, **options)


class Film:
    """film.html をChromeで開き、指定した時刻の絵をJPEGで取り出す。"""

    def __init__(self, project):
        self.project = project

    def __enter__(self):
        from playwright.sync_api import sync_playwright
        self.errors = []
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(channel="chrome")
        self.page = self.browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.goto((self.project / "film.html").resolve().as_uri())
        self.page.wait_for_load_state("load")
        if self.errors:
            raise KitError("film.html でエラーが出ました: " + " / ".join(self.errors))
        return self

    def __exit__(self, *_):
        self.browser.close()
        self.playwright.stop()

    def frames(self, times):
        images = self.page.evaluate("""times => times.map(t => {
            draw(t);
            return document.querySelector('canvas').toDataURL('image/jpeg', 0.95).split(',')[1];
        })""", times)
        return [base64.b64decode(image) for image in images]


def check_ready(project):
    if not (project / "out" / "timing.js").exists():
        raise KitError("先に voice を実行してください。")


def make_stills(project, seconds):
    check_ready(project)
    with Film(project) as film:
        for second, image in zip(seconds, film.frames(seconds)):
            path = project / "out" / f"still_{second:06.1f}.jpg"
            path.write_bytes(image)
            print(path)


def render_part(project, part, parts):
    """動画をparts個に分けたうちの1つを書き出す。"""
    with Film(project) as film:
        total = round(film.page.evaluate("TIMING.total") * FPS)
        first, last = total * part // parts, total * (part + 1) // parts
        encoder = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS),
             "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-crf", "18", "-threads", "3",
             "-vf", "scale=out_range=tv", "-pix_fmt", "yuv420p",
             str(project / "out" / f"part{part}.mp4")],
            stdin=subprocess.PIPE)
        for start in range(first, last, FRAMES_PER_CALL):
            numbers = range(start, min(start + FRAMES_PER_CALL, last))
            for image in film.frames([n / FPS for n in numbers]):
                encoder.stdin.write(image)
        encoder.stdin.close()
        if encoder.wait() != 0:
            raise KitError(f"ffmpeg が失敗しました(part {part})。")


def render(project, parts):
    check_ready(project)
    if not shutil.which("ffmpeg"):
        raise KitError("ffmpeg が見つかりません。入れた後にターミナルを開き直してください。")
    out, started = project / "out", time.time()
    workers = [subprocess.Popen([sys.executable, __file__, "part", str(project), str(i), str(parts)])
               for i in range(parts)]
    if any([worker.wait() for worker in workers]):
        raise KitError("書き出しに失敗しました。上のエラーを確認してください。")
    (out / "parts.txt").write_text("".join(f"file 'part{i}.mp4'\n" for i in range(parts)),
                                   encoding="utf-8")
    run_ffmpeg(["-f", "concat", "-safe", "0", "-i", "parts.txt", "-i", "narration.wav",
                "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "movie.mp4"], cwd=out)
    for i in range(parts):
        (out / f"part{i}.mp4").unlink()
    (out / "parts.txt").unlink()
    print(f"できました: {out / 'movie.mp4'} (書き出し {time.time() - started:.0f}秒)")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["voice", "still", "render", "all", "speakers", "part"])
    parser.add_argument("project", nargs="?", type=Path, default=Path("example"),
                        help="script.json と film.html があるフォルダ")
    parser.add_argument("numbers", nargs="*", type=float, help="still で使う秒数")
    parser.add_argument("--engine", default=DEFAULT_ENGINE)
    parser.add_argument("--parts", type=int, default=4, help="同時に書き出す数(既定 4)")
    args = parser.parse_args()

    if args.command == "part":
        render_part(args.project, int(args.numbers[0]), int(args.numbers[1]))
        return
    if args.command == "speakers":
        print_speakers(args.engine)
        return
    if args.command == "still":
        make_stills(args.project, args.numbers or [1.0])
        return
    if args.command in ("voice", "all"):
        make_voice(args.project, args.engine)
    if args.command in ("render", "all"):
        render(args.project, max(1, args.parts))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    try:
        main()
    except KitError as error:
        sys.exit(f"エラー: {error}")

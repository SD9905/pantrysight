#!/usr/bin/env python3
"""Record a narrated demo video of the local PantrySight web app.

Needs: the app running (python -m pantrysight serve --port 8765), playwright,
edge-tts (on PATH, or set EDGE_TTS to its path) and ffmpeg.
Output: demo-video/pantrysight-demo.mp4 (1280x720, under 2 minutes).
"""
import json
import os
import shutil
import pathlib
import subprocess
import time

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
TTS = os.environ.get("EDGE_TTS") or shutil.which("edge-tts") or "edge-tts"
URL = "http://127.0.0.1:8765/"

SCENES = [
    ("01_intro", None, "PantrySight reads expiry dates from package photos for people who find small print hard to read. It runs fully on a normal computer with QVAC VisionPsy2, with no cloud and no cost."),
    ("02_clear", "01_oat_drink_clear.png", "VisionPsy2 transcribes the label, and PantrySight finds best before, the fourteenth of March 2027. The oat drink is good to keep, with 84 days left."),
    ("03_distractor", "02_yogurt_packed_and_use_by.png", "This yogurt shows two dates, packed on and use by. The app uses the use-by date, the twenty-sixth of December, and ignores the packed-on date."),
    ("04_expired", "05_milk_cap_no_year.png", "The milk cap says use by 18 December, with no year. PantrySight infers the year from the photo date and warns that the milk is past its date."),
    ("05_ambiguous", "04_jam_ambiguous_date.png", "A tricky case: EXP 03/04/27 could be the third of April or the fourth of March. Instead of guessing, the app asks a person to confirm."),
    ("06_corrected", "CORRECT", "The person checks the jar and confirms the third of April 2027. The correction is recorded next to the model's original reading."),
    ("07_cutoff", "08_juice_cutoff_blurry.png", "Another tricky case: the date is cut off by the edge of the photo, and the model reads only BEST BEFORE 09. PantrySight asks for another photo, or for the date to be typed in."),
    ("08_outro", None, "Across ten synthetic test photos, PantrySight reached a safe outcome every time. Setup steps, prompts and full results are in the repository. PantrySight, built with VisionPsy2."),
]


def tts(name, text):
    mp3 = HERE / f"{name}.mp3"
    for attempt in range(6):
        r = subprocess.run([TTS, "--text", text, "--voice", "en-US-AndrewNeural", "--rate=+4%", "--write-media", str(mp3)], capture_output=True)
        if r.returncode == 0 and mp3.exists() and mp3.stat().st_size > 1000:
            break
        time.sleep(3)
    return mp3, float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp3)], text=True))


def card(title, sub):
    return f"""<!doctype html><html><body style="margin:0;height:100vh;display:flex;flex-direction:column;justify-content:center;align-items:center;background:#f6f4ef;font-family:system-ui,sans-serif;color:#1f2a24">
    <div style="font-size:84px;font-weight:800;letter-spacing:-2px">Pantry<span style="color:#2e7d4f">Sight</span></div>
    <div style="font-size:32px;margin-top:18px;max-width:1000px;text-align:center">{title}</div>
    <div style="font-size:22px;margin-top:26px;color:#5f6b64">{sub}</div></body></html>"""


def main():
    durs = {}
    for name, _, text in SCENES:
        _, d = tts(name, text)
        durs[name] = d
        print(name, round(d, 2))
    raw_dir = HERE / "raw"
    raw_dir.mkdir(exist_ok=True)
    marks = []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        ctx = b.new_context(viewport={"width": 1280, "height": 720}, record_video_dir=str(raw_dir), record_video_size={"width": 1280, "height": 720})
        page = ctx.new_page()
        t0 = time.time()
        page.set_content(card("Read expiry dates from package photos, locally, with VisionPsy2", "VisionPsy Hackathon · Everyday apps track · Sara Dana"))
        marks.append(("01_intro", time.time() - t0))
        time.sleep(durs["01_intro"] + 0.8)

        page.goto(URL)
        page.wait_for_selector(".samples button")
        for name, action, _ in SCENES[1:-1]:
            marks.append((name, time.time() - t0))
            start = time.time()
            if action == "CORRECT":
                page.click("#corr")
                page.fill("#corr", "2027-04-03")
                page.eval_on_selector("#applyCorr", "el => el.click()")
                page.wait_for_function("window.pantrysight.last && window.pantrysight.last.correction !== null && !document.getElementById('scan').disabled", timeout=180000)
            else:
                page.evaluate("window.pantrysight.last = null")
                page.evaluate(f"window.pantrysight.selectSample('{action}')")
                page.eval_on_selector("#scan", "el => el.click()")
                page.wait_for_function("window.pantrysight.last !== null && !document.getElementById('scan').disabled", timeout=180000)
            page.evaluate('window.scrollTo(0, 0)')
            elapsed = time.time() - start
            time.sleep(max(1.0, durs[name] + 0.8 - elapsed))
        marks.append(("08_outro", time.time() - t0))
        page.set_content(card("10 / 10 safe outcomes on the test photos", "github.com/SD9905 · MIT license · runs locally, $0"))
        time.sleep(durs["08_outro"] + 1.0)
        video = page.video
        ctx.close()
        raw = pathlib.Path(video.path())
        b.close()

    # Build audio track aligned to scene marks, then mux.
    inputs, filters = [], []
    for i, (name, start) in enumerate(marks):
        inputs += ["-i", str(HERE / f"{name}.mp3")]
        delay = int((start + 0.3) * 1000)
        filters.append(f"[{i}:a]adelay={delay}|{delay}[a{i}]")
    mix = "".join(f"[a{i}]" for i in range(len(marks))) + f"amix=inputs={len(marks)}:normalize=0[aout]"
    audio = HERE / "narration.m4a"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(filters) + ";" + mix, "-map", "[aout]", "-c:a", "aac", "-b:a", "160k", str(audio)], check=True)
    out = HERE / "pantrysight-demo.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-i", str(audio), "-map", "0:v", "-map", "1:a",
                    "-vf", "scale=1280:720,fps=30,format=yuv420p", "-c:v", "libx264", "-crf", "20", "-c:a", "aac", "-shortest", str(out)], check=True)
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(out)], text=True))
    (HERE / "scenes.json").write_text(json.dumps({"scenes": SCENES, "marks": marks, "durations": durs}, indent=2))
    print("video", out, round(dur, 1), "s")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Minute Mystere: free automated vertical video renderer."""
import json
import os
import re
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORK = ROOT / ".video_work"
WORK.mkdir(exist_ok=True)
SCRIPT = ROOT / "script.txt"
LOGO = ROOT / "minute-mystere-logo.jpg"
OUTPUT = ROOT / "output.mp4"
USER_AGENT = "MinuteMystere-video/1.0 (Wikimedia Commons attribution)"
RUN_NUMBER = int(os.environ.get("GITHUB_RUN_NUMBER", "1"))
VOICE = "siwis" if RUN_NUMBER % 2 == 1 else "tom"
VOICE_NAME = f"fr_FR-{VOICE}-medium"
MODEL = WORK / f"{VOICE_NAME}.onnx"
MODEL_CONFIG = WORK / f"{VOICE_NAME}.onnx.json"
VOICE_URL = f"https://huggingface.co/rhasspy/piper-voices/resolve/main/fr/fr_FR/{VOICE}/medium/{VOICE_NAME}"


def run(command, **kwargs):
    subprocess.run(command, check=True, **kwargs)


def download(url):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=90) as response:
        return response.read()


def prepare_voice():
    for path, suffix in ((MODEL, ".onnx"), (MODEL_CONFIG, ".onnx.json")):
        if not path.exists() or path.stat().st_size < 1000:
            print("Téléchargement de la voix française Piper :", VOICE)
            path.write_bytes(download(VOICE_URL + suffix))


def read_sentences():
    if not SCRIPT.exists():
        raise SystemExit("Fichier script.txt introuvable.")
    text = SCRIPT.read_text(encoding="utf-8-sig")
    text = re.sub(r"(?m)^\s*#+\s*", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return [s.strip() for s in re.split(r"(?<=[.!?…])\s+", text) if s.strip()]


def make_voice(text, output_path):
    subprocess.run(
        ["piper", "--model", str(MODEL), "--config", str(MODEL_CONFIG), "--output_file", str(output_path)],
        input=text.encode("utf-8"), check=True
    )


def get_duration(path):
    value = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
         "default=noprint_wrappers=1:nokey=1", str(path)], text=True
    ).strip()
    return float(value)


def commons_search(query, limit=7):
    params = urllib.parse.urlencode({
        "action": "query", "generator": "search", "gsrsearch": "filetype:bitmap " + query,
        "gsrnamespace": 6, "gsrlimit": limit, "prop": "imageinfo",
        "iiprop": "url|extmetadata", "iiurlwidth": 1400, "format": "json"
    })
    data = json.loads(download("https://commons.wikimedia.org/w/api.php?" + params).decode("utf-8"))
    return data.get("query", {}).get("pages", {})


def fetch_story_images(count=7):
    queries = [
        "Hiroshima 1945 historical photograph",
        "Nagasaki 1945 historical photograph",
        "Tsutomu Yamaguchi",
        "Hiroshima atomic bombing archive",
        "Nagasaki atomic bombing archive",
    ]
    images, credits, seen = [], [], set()
    for query in queries:
        try:
            pages = commons_search(query)
        except Exception as exc:
            print("Wikimedia search warning:", exc)
            continue
        for page in pages.values():
            info = (page.get("imageinfo") or [{}])[0]
            url = info.get("thumburl") or info.get("url")
            if not url or url in seen or not re.search(r"\.(jpe?g|png|webp)(\?|$)", url, re.I):
                continue
            target = WORK / f"commons_{len(images):02d}.jpg"
            try:
                target.write_bytes(download(url))
                run(["ffmpeg", "-v", "error", "-y", "-i", str(target), "-frames:v", "1", str(WORK / "verify.jpg")])
                metadata = info.get("extmetadata", {})
                def meta(key, default):
                    value = metadata.get(key, {}).get("value", default)
                    return re.sub(r"<[^>]*>", "", str(value)).replace("\n", " ").strip()
                credits.append(
                    f"{page.get('title', 'Commons file')} | {meta('Artist', 'Author not listed')} | "
                    f"{meta('LicenseShortName', 'License not listed')} | {info.get('descriptionurl', '')}"
                )
                images.append(target)
                seen.add(url)
                if len(images) >= count:
                    break
            except Exception as exc:
                target.unlink(missing_ok=True)
                print("Skipping image:", exc)
        if len(images) >= count:
            break
    (ROOT / "credits.txt").write_text(
        "Wikimedia Commons images used in this video\n"
        "Keep these attribution details when reusing the images.\n\n"
        + ("\n".join(credits) if credits else "No Commons image downloaded; fallback background used.") + "\n",
        encoding="utf-8"
    )
    return images


def srt_time(seconds):
    milliseconds = int(round(seconds * 1000))
    hours, milliseconds = divmod(milliseconds, 3600000)
    minutes, milliseconds = divmod(milliseconds, 60000)
    secs, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{milliseconds:03}"


def caption_lines(sentence, max_chars=30):
    words, lines, current = sentence.split(), [], ""
    for word in words:
        candidate = (current + " " + word).strip()
        if len(candidate) > max_chars and current:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    if len(lines) > 2:
        lines = [lines[0], " ".join(lines[1:])]
    return "\n".join(lines)


def main():
    if not LOGO.exists():
        raise SystemExit("Logo manquant : minute-mystere-logo.jpg doit être à la racine du dépôt.")
    sentences = read_sentences()
    if not sentences:
        raise SystemExit("script.txt ne contient aucun texte.")
    prepare_voice()

    voice_files, voice_durations = [], []
    for index, sentence in enumerate(sentences):
        wav = WORK / f"voice_{index:03d}.wav"
        make_voice(sentence, wav)
        voice_files.append(wav)
        voice_durations.append(get_duration(wav))

    pause = WORK / "pause.wav"
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=22050:cl=mono",
         "-t", "0.22", str(pause)])
    audio_parts = []
    for index, wav in enumerate(voice_files):
        audio_parts.append(wav)
        if index < len(voice_files) - 1:
            audio_parts.append(pause)
    audio_concat = WORK / "audio_concat.txt"
    audio_concat.write_text("".join(f"file '{p.as_posix()}'\n" for p in audio_parts), encoding="utf-8")
    narration = WORK / "narration.wav"
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(audio_concat),
         "-ar", "44100", "-ac", "2", str(narration)])

    subtitles = WORK / "captions.srt"
    cursor = 0.0
    with subtitles.open("w", encoding="utf-8") as file:
        for index, (sentence, seconds) in enumerate(zip(sentences, voice_durations), 1):
            file.write(f"{index}\n{srt_time(cursor)} --> {srt_time(cursor + seconds)}\n")
            file.write(caption_lines(sentence) + "\n\n")
            cursor += seconds + (0.22 if index < len(sentences) else 0)

    images = fetch_story_images()
    if not images:
        fallback = WORK / "fallback.jpg"
        run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
             "color=c=0x101b2a:s=1080x1920:d=1", "-frames:v", "1", str(fallback)])
        images = [fallback]

    # One animated, slow-zoom image shot for each narration sentence.
    shots = []
    for index, seconds in enumerate(voice_durations):
        image = images[min(index * len(images) // len(sentences), len(images) - 1)]
        shot_duration = max(1.0, seconds + (0.22 if index < len(sentences) - 1 else 0))
        shot = WORK / f"shot_{index:03d}.mp4"
        frames = max(30, int(shot_duration * 30))
        run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", str(image), "-t", f"{shot_duration:.3f}",
             "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
             f"zoompan=z='min(1+0.0006*on,1.13)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps=30,"
             "setsar=1,eq=contrast=1.07:saturation=0.82,format=yuv420p",
             "-an", "-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", str(shot)])
        shots.append(shot)
    scenes_file = WORK / "scenes.txt"
    scenes_file.write_text("".join(f"file '{p.as_posix()}'\n" for p in shots), encoding="utf-8")
    base = WORK / "base.mp4"
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(scenes_file),
         "-c", "copy", str(base)])

    # Convert the user's existing JPG logo to transparent PNG for overlay.
    logo_small = WORK / "logo_small.png"
    logo_end = WORK / "logo_end.png"
    run(["ffmpeg", "-v", "error", "-y", "-i", str(LOGO), "-vf",
         "scale=190:190,colorkey=0x000000:0.18:0.10,format=rgba,colorchannelmixer=aa=0.78",
         "-frames:v", "1", str(logo_small)])
    run(["ffmpeg", "-v", "error", "-y", "-i", str(LOGO), "-vf",
         "scale=680:680,colorkey=0x000000:0.18:0.10,format=rgba,colorchannelmixer=aa=1",
         "-frames:v", "1", str(logo_end)])

    total = get_duration(base) + 2.5
    ambience = WORK / "ambience.wav"
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
         f"sine=frequency=48:sample_rate=44100:duration={total}",
         "-af", "volume=0.04,afade=t=in:st=0:d=1", str(ambience)])
    subtitle_path = str(subtitles).replace("\\", "/").replace(":", r"\:")
    filters = (
        f"[0:v]subtitles='{subtitle_path}':force_style='FontName=DejaVu Sans,FontSize=26,Bold=1,"
        "PrimaryColour=&H00FFFFFF,OutlineColour=&H00101828,BorderStyle=1,Outline=3,Shadow=1,"
        "Alignment=2,MarginL=110,MarginR=190,MarginV=330'[cap];"
        "[cap][3:v]overlay=x=(W-w)/2:y=90:eof_action=repeat[wm];"
        f"[wm][4:v]overlay=x=(W-w)/2:y=(H-h)/2:enable='gte(t,{max(0,total-2.5):.2f})':eof_action=repeat[v];"
        "[2:a]volume=0.25[amb];[1:a][amb]amix=inputs=2:duration=first:dropout_transition=2,"
        "loudnorm=I=-16:LRA=11:TP=-1.5[a]"
    )
    run(["ffmpeg", "-v", "error", "-y", "-i", str(base), "-i", str(narration), "-i", str(ambience),
         "-loop", "1", "-i", str(logo_small), "-loop", "1", "-i", str(logo_end),
         "-filter_complex", filters, "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(OUTPUT)])
    print(f"Video generated: {OUTPUT}; voice={VOICE}; credits=credits.txt")


if __name__ == "__main__":
    main()

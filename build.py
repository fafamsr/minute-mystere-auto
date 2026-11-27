#!/usr/bin/env python3
"""
Minute Mystere - free automatic narrated vertical video builder.
Needs: ffmpeg, espeak-ng, Python 3. Uses script.txt in the repository.
Creates output.mp4 (1080x1920, French TTS, timed sentence captions, simple branded motion background).
No paid API, stock footage, or external credentials.
"""
import re
import subprocess
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPT = ROOT / "script.txt"
OUT = ROOT / "output.mp4"
WORK = ROOT / ".video_work"
WORK.mkdir(exist_ok=True)

def run(cmd):
    subprocess.run(cmd, check=True)

def clean_text(text):
    text = re.sub(r"\s+", " ", text).strip()
    return text

def split_sentences(text):
    text = re.sub(r"(?m)^\s*#+\s*", "", text)
    text = clean_text(text)
    parts = re.split(r"(?<=[.!?…])\s+", text)
    return [p.strip() for p in parts if p.strip()]

def wav_duration(path):
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())

def main():
    if not SCRIPT.exists():
        raise SystemExit("Fichier script.txt introuvable.")
    text = SCRIPT.read_text(encoding="utf-8-sig")
    sentences = split_sentences(text)
    if not sentences:
        raise SystemExit("script.txt est vide.")

    # Use one of two free local French voices. Change VOICE to fr-fr if desired.
    # espeak-ng provides a free but synthetic voice; it is not Victoria/Nicolas.
    voice = "fr-fr"
    wavs = []
    for i, sentence in enumerate(sentences):
        wav_path = WORK / f"line_{i:03d}.wav"
        run(["espeak-ng", "-v", voice, "-s", "148", "-p", "42",
             "-w", str(wav_path), sentence])
        wavs.append(wav_path)

    # Concatenate WAV files and insert a short pause between sentences.
    audio_path = WORK / "narration.wav"
    with wave.open(str(wavs[0]), "rb") as first:
        params = first.getparams()
        nchannels, sampwidth, framerate = params.nchannels, params.sampwidth, params.framerate
    pause_frames = int(framerate * 0.22)
    silence = b"\x00" * pause_frames * nchannels * sampwidth
    caption_times = []
    current = 0.0
    with wave.open(str(audio_path), "wb") as out:
        out.setparams(params)
        for i, wav_path in enumerate(wavs):
            with wave.open(str(wav_path), "rb") as src:
                frames = src.readframes(src.getnframes())
                dur = len(frames) / (framerate * nchannels * sampwidth)
            caption_times.append((current, current + dur, sentences[i]))
            out.writeframes(frames)
            current += dur
            if i != len(wavs) - 1:
                out.writeframes(silence)
                current += 0.22

    duration = current + 1.0

    # Create SRT captions. FFmpeg's subtitles filter burns them into the video.
    def stamp(seconds):
        ms = int(round(seconds * 1000))
        h, ms = divmod(ms, 3600000)
        m, ms = divmod(ms, 60000)
        s, ms = divmod(ms, 1000)
        return f"{h:02}:{m:02}:{s:02},{ms:03}"

    srt_path = WORK / "captions.srt"
    with srt_path.open("w", encoding="utf-8") as srt:
        for i, (start, end, sentence) in enumerate(caption_times, 1):
            # Keep captions to 2 lines where possible.
            words = sentence.split()
            lines, line = [], ""
            for word in words:
                candidate = (line + " " + word).strip()
                if len(candidate) > 36 and line:
                    lines.append(line)
                    line = word
                else:
                    line = candidate
            if line:
                lines.append(line)
            caption = "\n".join(lines[:2])
            srt.write(f"{i}\n{stamp(start)} --> {stamp(end)}\n{caption}\n\n")

    # Brand title text used by drawtext. The centered watermark is deliberately subtle.
    title_file = WORK / "brand.txt"
    title_file.write_text("MINUTE MYSTERE", encoding="utf-8")
    font = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    font_bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    srt_escaped = str(srt_path).replace("\\\\", "/").replace(":", r"\\:")
    title_escaped = str(title_file).replace("\\\\", "/").replace(":", r"\\:")

    # Atmospheric blue-grey backdrop with restrained moving light bands.
    # This first free version uses designed motion graphics, not historical footage.
    vf = (
        "drawbox=x=0:y=0:w=iw:h=ih:color=0x0b1421@1:t=fill,"
        "drawbox=x='mod(t*75,iw)':y=0:w=180:h=ih:color=0x26394d@0.20:t=fill,"
        f"drawtext=fontfile={font_bold}:text='MINUTE MYSTERE':"
        "x=(w-text_w)/2:y=120:fontsize=48:fontcolor=0xc4d0dc@0.95,"
        f"drawtext=fontfile={font}:textfile={title_escaped}:"
        "x=(w-text_w)/2:y=(h-text_h)/2:fontsize=74:fontcolor=0x9aafc2@0.13,"
        f"subtitles='{srt_escaped}':force_style='FontName=DejaVu Sans,FontSize=18,"
        "PrimaryColour=&H00FFFFFF,OutlineColour=&H00101B2A,BorderStyle=1,Outline=2,"
        "Shadow=0,Alignment=2,MarginV=250'"
    )

    run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"color=c=0x101b2a:s=1080x1920:r=30:d={duration}",
        "-i", str(audio_path),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k",
        "-shortest", "-movflags", "+faststart",
        str(OUT)
    ])
    print(f"Video creee : {OUT}")

if __name__ == "__main__":
    main()

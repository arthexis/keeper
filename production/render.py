"""Render a local chronicle episode without importing legacy Keeper."""
import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile

HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Title,Arial,36,&H00E0D5B0,&H00000000,&H00101610,&H00000000,-1,0,0,0,100,100,0,0,1,1,0,8,40,40,55,1
Style: Reference,Arial,32,&H00E0D5B0,&H00000000,&H00101610,&H00000000,0,0,0,0,100,100,0,0,1,2,0,5,80,80,0,1
Style: Caption,Arial,30,&H00FFFFFF,&H00000000,&H00101610,&H00000000,0,0,0,0,100,100,0,0,1,2,1,2,80,80,55,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def timestamp(seconds):
    ticks = round(seconds * 100)
    hours, ticks = divmod(ticks, 360000)
    minutes, ticks = divmod(ticks, 6000)
    seconds, ticks = divmod(ticks, 100)
    return f"{hours}:{minutes:02}:{seconds:02}.{ticks:02}"


def literal(text):
    # Neutralize ASS override tags and escape sequences in user-provided text.
    return str(text).replace("\\", "／").replace("{", "（").replace("}", "）").replace("\r", "").replace("\n", r"\N")


def segments(path, transcript=False):
    if path is None:
        return []
    payload = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    rows = payload["segments"] if transcript else payload
    if not isinstance(rows, list):
        raise ValueError("Expected a list of timed segments")
    validated = []
    previous = 0.0
    for row in rows:
        start, end = float(row["start"]), float(row["end"])
        if not (math.isfinite(start) and math.isfinite(end) and 0 <= start < end and start >= previous):
            raise ValueError("Invalid or out-of-order segment timestamps")
        if not isinstance(row["text"], str) or not row["text"].strip():
            raise ValueError("Segment text must be nonempty")
        validated.append((start, end, row["text"]))
        previous = start
    return validated


def dialogue(start, end, style, text):
    return f"Dialogue: 0,{timestamp(start)},{timestamp(end)},{style},,0,0,0,,{literal(text)}\n"


def render(source, output, title, transcript=None, references=None, voice="storyteller"):
    source, output = Path(source).resolve(), Path(output).resolve()
    if not source.is_file():
        raise ValueError("Narration does not exist")
    if output.exists() or output == source or output.suffix.lower() != ".mp4":
        raise ValueError("Output must be a new MP4 file")
    captions = segments(transcript, transcript=True)
    cards = segments(references)
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise RuntimeError("FFmpeg and ffprobe must be on PATH")
    duration = float(subprocess.check_output([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(source)], text=True).strip())
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Invalid narration duration")
    if any(end > duration + .25 for _, end, _ in captions + cards):
        raise ValueError("Timed overlay extends beyond narration")
    ass = HEADER + dialogue(0, duration, "Title", title)
    for style, rows in (("Caption", captions), ("Reference", cards)):
        for start, end, text in rows:
            if start < duration:
                ass += dialogue(start, min(end, duration), style, text)
    effects = "highpass=f=75,acompressor=threshold=0.1:ratio=2:attack=10:release=150"
    if voice == "storyteller":
        effects += ",equalizer=f=180:t=q:w=1:g=2,aecho=0.8:0.9:45:0.12"
    effects += ",loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000"
    graph = (
        f"[0:a]{effects},asplit=2[a][wave];"
        "[wave]showwaves=s=1040x160:mode=line:rate=30:colors=0xB7C89A:scale=sqrt[w];"
        "[1:v][w]overlay=x=120:y=410:shortest=1,ass=episode.ass,format=yuv420p[v]"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    # Stage beside destination, so a failed render cannot leave a final MP4.
    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
        work = Path(directory)
        (work / "episode.ass").write_text(ass, encoding="utf-8")
        staged = work / "episode.mp4"
        subprocess.run([ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-n",
                        "-i", str(source), "-f", "lavfi", "-i", "color=c=0x101610:s=1280x720:r=30",
                        "-filter_complex", graph, "-map", "[v]", "-map", "[a]", "-t", str(duration),
                        "-c:v", "libx264", "-preset", "fast", "-crf", "21", "-c:a", "aac", "-b:a", "192k",
                        "-movflags", "+faststart", str(staged)], cwd=work, check=True)
        # Exclusive publication; refuse to replace an existing destination.
        import os
        os.link(staged, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("output")
    parser.add_argument("--title", default="Keeper / Chronicle")
    parser.add_argument("--transcript", help="Whisper JSON")
    parser.add_argument("--references", help="JSON list of timed reference cards")
    parser.add_argument("--voice", choices=["clean", "storyteller"], default="storyteller")
    args = parser.parse_args()
    render(args.source, args.output, args.title, args.transcript, args.references, args.voice)


if __name__ == "__main__":
    main()

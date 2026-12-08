"""Unified global audio & BGM preset synthesizer for pure-code video pipelines.

Provides one single implementation for TTS (edge-tts) + procedural BGM (ffmpeg)
controlled by global style presets, avoiding per-project ad-hoc audio scripts.
"""

from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys

AUDIO_PRESETS: dict[str, dict[str, str]] = {
    "tech-kinetic": {
        "voice": "zh-CN-YunxiNeural",
        "rate": "+14%",
        "bgm_expr": "0.20*sin(2*PI*55*t)*exp(-2.2*mod(t,0.5)) + 0.12*sin(2*PI*110*t)*exp(-3.5*mod(t+0.25,0.5))",
        "lowpass": "950",
        "volume": "0.35",
    },
    "art-warm": {
        "voice": "zh-CN-XiaoxiaoNeural",
        "rate": "-4%",
        "bgm_expr": "0.14*sin(2*PI*261.63*t)*exp(-1.5*mod(t,2)) + 0.12*sin(2*PI*329.63*t)*exp(-1.5*mod(t+1,2)) + 0.10*sin(2*PI*392.00*t)*exp(-2*mod(t+0.5,2))",
        "lowpass": "900",
        "volume": "0.30",
    },
    "editorial-vox": {
        "voice": "zh-CN-YunxiNeural",
        "rate": "+12%",
        "bgm_expr": "0.18*sin(2*PI*330*t)*exp(-6*mod(t,0.333)) + 0.14*sin(2*PI*440*t)*exp(-6*mod(t+0.166,0.333)) + 0.14*sin(2*PI*165*t)*exp(-4*mod(t,0.666))",
        "lowpass": "1400",
        "volume": "0.28",
    },
    "history-pentatonic": {
        "voice": "zh-CN-YunxiNeural",
        "rate": "+4%",
        "bgm_expr": "0.14*sin(2*PI*293.66*t)*exp(-2*mod(t,1.5)) + 0.12*sin(2*PI*329.63*t)*exp(-2*mod(t+0.5,1.5)) + 0.14*sin(2*PI*440*t)*exp(-2.5*mod(t+1.0,1.5)) + 0.10*sin(2*PI*146.83*t)",
        "lowpass": "1100",
        "volume": "0.30",
    },
}


def synthesize(preset_name: str, text: str, out_dir: pathlib.Path, pad_sec: float = 1.0) -> None:
    if preset_name not in AUDIO_PRESETS:
        raise SystemExit(f"Unknown preset '{preset_name}'. Available: {', '.join(AUDIO_PRESETS)}")

    preset = AUDIO_PRESETS[preset_name]
    out_dir.mkdir(parents=True, exist_ok=True)
    voice_mp3 = out_dir / "voice.mp3"
    voice_srt = out_dir / "voice.srt"
    bgm_mp3 = out_dir / "bgm.mp3"

    edge_tts_bin = pathlib.Path(sys.executable).parent / "edge-tts"
    cmd_tts = [
        str(edge_tts_bin),
        "--voice",
        preset["voice"],
        f"--rate={preset['rate']}",
        "--text",
        text,
        "--write-media",
        str(voice_mp3),
        "--write-subtitles",
        str(voice_srt),
    ]
    subprocess.run(cmd_tts, check=True)

    dur_str = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(voice_mp3),
        ],
        text=True,
    ).strip()
    voice_dur = float(dur_str)
    total_dur = round(voice_dur + pad_sec, 2)
    fade_out_st = max(0.0, total_dur - 1.8)

    cmd_bgm = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"aevalsrc='{preset['bgm_expr']}':s=44100:d={total_dur}",
        "-af",
        f"lowpass=f={preset['lowpass']},afade=t=in:st=0:d=0.8,afade=t=out:st={fade_out_st}:d=1.8,volume={preset['volume']}",
        str(bgm_mp3),
    ]
    subprocess.run(cmd_bgm, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"Preset={preset_name} | voice={voice_dur:.2f}s | total={total_dur:.2f}s | dir={out_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Global audio & BGM preset synthesizer")
    parser.add_argument("--preset", required=True, choices=list(AUDIO_PRESETS.keys()))
    parser.add_argument("--text", required=True)
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--pad", type=float, default=1.0)
    args = parser.parse_args()
    synthesize(args.preset, args.text, pathlib.Path(args.out_dir), args.pad)

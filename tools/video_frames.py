#!/usr/bin/env python3
"""FRAME GRAB: transcript + deduplicated keyframes from a YouTube URL or a local video, for AI video review.

    python3 tools/video_frames.py <url_or_video> [--out DIR] [--max-frames 24] [--scene 0.25]

CONTACTS: YouTube (or the site in the URL) through yt-dlp, only when given a URL. Local files contact nothing.
Needs ffmpeg; yt-dlp only for URLs (`brew install ffmpeg yt-dlp`). Writes only to --out (default: a temp folder).
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile


def require_bin(name: str, install_hint: str) -> str:
    path = shutil.which(name)
    if not path:
        sys.exit(f"Missing required tool `{name}`. Install it with:\n  {install_hint}")
    return path


def clean_vtt(vtt_path: str) -> str:
    """Convert WebVTT subtitles into clean, deduplicated timestamped text."""
    lines = []
    current_ts = ""
    last_text = ""
    ts_re = re.compile(r"^(\d{2}:\d{2}:\d{2})\.\d+\s+-->")
    tag_re = re.compile(r"<[^>]+>")

    with open(vtt_path, "r", encoding="utf-8", errors="replace") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("WEBVTT") or line.startswith("Kind:") or line.startswith("Language:"):
                continue
            m = ts_re.match(line)
            if m:
                current_ts = m.group(1)
                continue
            if line.isdigit():
                continue
            text = tag_re.sub("", line).replace("&nbsp;", " ").strip()
            if not text or text == last_text:
                continue
            # Avoid rolling-caption partial duplicates
            if last_text and text.startswith(last_text):
                if lines:
                    lines[-1] = f"[{current_ts}] {text}" if current_ts else text
                last_text = text
                continue
            lines.append(f"[{current_ts}] {text}" if current_ts else text)
            last_text = text
    return "\n".join(lines)


def get_duration(ffprobe: str, video_path: str) -> float:
    out = subprocess.run(
        [
            ffprobe,
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            video_path,
        ],
        capture_output=True,
        text=True,
    ).stdout.strip()
    try:
        return float(out)
    except ValueError:
        return 0.0


def extract_frames(ffmpeg: str, ffprobe: str, video_path: str, frames_dir: str, max_frames: int, scene_thresh: float) -> list[str]:
    os.makedirs(frames_dir, exist_ok=True)
    pattern = os.path.join(frames_dir, "frame_%03d.jpg")

    # Pass 1: scene-change keyframes
    subprocess.run(
        [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-i", video_path,
            "-vf", f"select='gt(scene,{scene_thresh})',scale='min(1280,iw)':-2",
            "-fps_mode", "vfr",
            "-strict", "unofficial",
            "-frames:v", str(max_frames),
            "-q:v", "3",
            pattern,
        ],
        check=True,
    )
    frames = sorted(glob.glob(os.path.join(frames_dir, "frame_*.jpg")))

    # Fallback: if scene detection caught too few frames (e.g., static screencast), sample evenly
    if len(frames) < 4:
        for old in frames:
            os.remove(old)
        duration = get_duration(ffprobe, video_path)
        interval = max(2.0, duration / max(1, min(max_frames, 12))) if duration > 0 else 10.0
        subprocess.run(
            [
                ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                "-i", video_path,
                "-vf", f"fps=1/{interval:.2f},scale='min(1280,iw)':-2",
                "-strict", "unofficial",
                "-frames:v", str(max_frames),
                "-q:v", "3",
                pattern,
            ],
            check=True,
        )
        frames = sorted(glob.glob(os.path.join(frames_dir, "frame_*.jpg")))
    return frames


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract transcript and deduplicated keyframes from a YouTube URL or local video."
    )
    parser.add_argument("source", help="YouTube URL or local video file path")
    parser.add_argument("--out", "-o", help="Output directory (default: temp dir)")
    parser.add_argument("--max-frames", type=int, default=24, help="Max keyframes to extract (default: 24)")
    parser.add_argument("--scene", type=float, default=0.25, help="ffmpeg scene change threshold (default: 0.25)")
    parser.add_argument("--keep-video", action="store_true", help="Keep downloaded MP4 video file")
    args = parser.parse_args()

    ffmpeg = require_bin("ffmpeg", "brew install ffmpeg")
    ffprobe = require_bin("ffprobe", "brew install ffmpeg")

    out_dir = os.path.abspath(args.out) if args.out else tempfile.mkdtemp(prefix="yt-frames-")
    os.makedirs(out_dir, exist_ok=True)
    frames_dir = os.path.join(out_dir, "frames")

    is_url = args.source.startswith(("http://", "https://"))
    meta = {"source": args.source}
    video_path = args.source
    downloaded = False

    if is_url:
        yt_dlp = require_bin("yt-dlp", "brew install yt-dlp")
        # Fetch metadata
        info_proc = subprocess.run(
            [yt_dlp, "--dump-single-json", "--no-warnings", args.source],
            capture_output=True,
            text=True,
            check=True,
        )
        info = json.loads(info_proc.stdout)
        meta.update({
            "id": info.get("id"),
            "title": info.get("title"),
            "uploader": info.get("uploader"),
            "duration": info.get("duration"),
            "webpage_url": info.get("webpage_url"),
        })
        with open(os.path.join(out_dir, "meta.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)

        # Download <=720p video + English subtitles/auto-captions
        vid_tmpl = os.path.join(out_dir, "video.%(ext)s")
        subprocess.run(
            [
                yt_dlp,
                "--no-warnings",
                "-f", "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best[height<=720]/best",
                "--merge-output-format", "mp4",
                "--write-subs", "--write-auto-subs",
                "--sub-langs", "en.*,en",
                "--sub-format", "vtt",
                "-o", vid_tmpl,
                args.source,
            ],
            check=True,
        )
        mp4s = glob.glob(os.path.join(out_dir, "video*.mp4")) + glob.glob(os.path.join(out_dir, "video*.mkv")) + glob.glob(os.path.join(out_dir, "video*.webm"))
        if not mp4s:
            sys.exit("yt-dlp finished but no video file was found.")
        video_path = mp4s[0]
        downloaded = True

        # Convert VTT to clean transcript
        vtts = sorted(glob.glob(os.path.join(out_dir, "*.vtt")))
        if vtts:
            transcript = clean_vtt(vtts[0])
            with open(os.path.join(out_dir, "transcript.txt"), "w", encoding="utf-8") as f:
                f.write(transcript + "\n")
    else:
        if not os.path.isfile(video_path):
            sys.exit(f"File not found: {video_path}")

    frames = extract_frames(ffmpeg, ffprobe, video_path, frames_dir, args.max_frames, args.scene)

    if downloaded and not args.keep_video and os.path.exists(video_path):
        os.remove(video_path)

    # Write manifest
    transcript_path = os.path.join(out_dir, "transcript.txt")
    manifest_lines = [
        f"# Video Extraction Manifest",
        f"- Source: {args.source}",
        f"- Title: {meta.get('title', os.path.basename(video_path))}",
        f"- Transcript: `{transcript_path}` ({'found' if os.path.exists(transcript_path) else 'none'})",
        f"- Frames ({len(frames)}): `{frames_dir}`",
        "",
        "## Frames",
    ]
    for fp in frames:
        manifest_lines.append(f"- `{fp}`")
    manifest_path = os.path.join(out_dir, "manifest.md")
    with open(manifest_path, "w", encoding="utf-8") as f:
        f.write("\n".join(manifest_lines) + "\n")

    print(json.dumps({
        "out_dir": out_dir,
        "manifest": manifest_path,
        "transcript": transcript_path if os.path.exists(transcript_path) else None,
        "frame_count": len(frames),
        "frames_dir": frames_dir,
    }, indent=2))


if __name__ == "__main__":
    main()

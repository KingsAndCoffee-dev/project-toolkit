# T70 — Frame Grab (`video_frames.py`)

> **Agents & rules** · Video transcript and frames · Risk: `safe` · Cartridge: `tk_video_frames`

FRAME GRAB: transcript + deduplicated keyframes from a YouTube URL or a local video, for AI video review.

**CLI examples:**
```bash
python3 tools/video_frames.py <url_or_video> [--out DIR] [--max-frames 24] [--scene 0.25]
Needs ffmpeg; yt-dlp only for URLs (`brew install ffmpeg yt-dlp`). Writes only to --out (default: a temp folder).
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T70 video_frames Video transcript and frames"`
- **Run once:** `icm-actuator run "run T70 video frames"`
- **Batch:** `icm-actuator batch "run T70 video frames"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T70 video frames", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/video_frames.py
```

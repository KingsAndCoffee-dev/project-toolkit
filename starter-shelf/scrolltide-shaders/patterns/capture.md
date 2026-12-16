# Capturing video and stills

The live component isn't the only deliverable. The shelf ships four takeaways per shader: the React
component, a looping MP4, a still image and the prompt. An MP4 goes where WebGL can't (email, social
posts, slides, Webflow), and a still is the poster frame and the no-WebGL fallback.

## Frames

`scripts/shadercheck.mjs` exports one exact loop: it pins the shader's progress to `k / N` for
each frame, so the last frame meets the first with no rounding.

```bash
# 300 frames of the "hero" shader's 10 s loop = 30 fps, at the canvas's size on the page
node <skill>/scripts/shadercheck.mjs http://localhost:5173 shots --only hero --frames 300
```

For a specific output size, give the shader its own capture page: a full-viewport canvas, nothing
else, and run the check with a viewport of that size (1920 × 1080 for a hero video).

## Encoding

```bash
# A looping MP4: H.264, crf 24, no audio, fast start. crf 24 is visually identical to the PNGs.
ffmpeg -framerate 30 -i shots/hero-frames/frame-%04d.png -c:v libx264 -crf 24 -preset slow \
  -pix_fmt yuv420p -movflags +faststart -an hero.mp4

# A smaller WebM for the web
ffmpeg -framerate 30 -i shots/hero-frames/frame-%04d.png -c:v libvpx-vp9 -b:v 0 -crf 34 -row-mt 1 -an hero.webm

# The still: one frame as WebP
ffmpeg -i shots/hero-frames/frame-0060.png -c:v libwebp -quality 85 hero.webp
```

- **Don't use `-tune grain`.** On dithered, grained output it roughly doubled file size for no
  visible gain in the shelf's own tests; spend bitrate with crf instead.
- **Dense grain, halftone, ASCII and 1-bit dither don't compress.** Expect larger files, or render
  those at crf 26–28 and check them at 100%.
- **Don't add a crossfade** to hide a seam. If the seam shows, the shader doesn't loop: fix the maths
  (`loops.md`). A crossfade ghosts the picture for its whole length.

## Using the MP4 on a page

`<video autoplay muted loop playsinline poster="hero.webp">` with the WebM first and the MP4
second. Fade it in once it can play, over the poster, so the first paint is never a black box.

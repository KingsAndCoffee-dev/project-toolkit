# The finish: palette, grain, banding

The difference between a shader that looks like a tech demo and one that looks like a photograph is
mostly in the last ten lines: how colours mix, how much grain, and whether gradients band.

## Five stops

Every shelf shader carries five palette colours (172 of 177; the rest four). They have roles:

| Stop | Role | Typical |
|---|---|---|
| `PAL_0` | The ground: the darkest value, what the page sits on | Near-black with a tint, or warm paper |
| `PAL_1` | The body's shadow side | A deep version of the main hue |
| `PAL_2` | The body | The main hue, mid-luminance, saturated |
| `PAL_3` | The accent | A second hue, or a lighter shift of the first |
| `PAL_4` | The highlight | Near-white, tinted toward the accent |

- **Mix in linear light** (`st_ramp` does). Mixing two saturated sRGB colours directly goes grey in
  the middle; in linear light it stays clean.
- **Mid-luminance saturated colours glow.** Very pale stops blow out to white where light adds up, and
  olive and khaki tones go muddy. When a palette looks dull, darken the body stops before brightening.
- **The ground equals the page.** Make `PAL_0` the page's own background colour and the shader's
  edges vanish into it.

## Grain

Grain hides banding, ties a shader to photography and video around it, and makes flat fills feel
like material. 172 of 177 shelf shaders carry some. `GRAIN` around **0.02–0.05**: past 0.06 it starts
to read as noise rather than texture. Grain must loop with the picture (`st_finish` picks it by frame
number within the loop), or a recorded MP4 flickers at the seam.

## Banding

An 8-bit display has 256 levels per channel. A slow dark gradient across 1,000 pixels steps one level
every few pixels, and those steps read as contour lines, worst in near-black skies and vignettes.
The fix is a **dither**: before the value is stored, add noise of about one 8-bit step (`st_finish`
adds a triangular dither of ±1/255) so the steps dissolve into texture the eye averages away.

`scripts/shadercheck.mjs` looks for long runs of identical pixels in a picture with a wide tonal
range: the signature of bands. Dithered output has runs of a few pixels.

For the deliberately **stylised dither** look (1-bit or 4-level, the Dither family on the shelf),
quantise on purpose with an ordered (Bayer) matrix built from integer maths: `(x ^ y)` style
indexing, never `y * y` on floats, which loses precision above about 1,000 pixels and flattens the
pattern into bands.

## Vignette and contrast

A gentle vignette (`VIGNETTE` 0.2–0.35) keeps the eye in the middle and gives copy a calmer edge to
sit on. Make it fade the right way round: `1.0 - smoothstep(inner, outer, r)`, because `smoothstep`
with its edges reversed is undefined in GLSL ES and some GPUs draw garbage.

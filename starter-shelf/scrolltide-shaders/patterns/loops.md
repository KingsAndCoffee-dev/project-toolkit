# Seamless loops

A background shader is seen in two ways: running live on a page, and recorded as an MP4 or GIF for
a hero, a social post or a poster. In both, the end of the loop meets its start. If anything is a
little off, the picture jumps once every loop, and a visitor's eye finds the jump within two cycles.

**Rule: everything that moves is a function of `u_progress`, and returns to its starting value at
progress 1.** The runtime wraps progress for you (`runtime.md`); your job is that the maths agrees.

## What closes and what doesn't

| Motion | Closes the loop | Breaks it |
|---|---|---|
| Noise | `st_fbm(p, u_progress, period, octaves)`: the z axis repeats | `noise(vec3(p, u_time * 0.2))`: drifts forever |
| Rotation, orbits | `angle = TAU * u_progress * k` with `k` a whole number | `angle = u_time * 0.7` |
| Pulses | `sin(TAU * u_progress * k)` | `sin(u_time * 2.0)` (0.2 Hz never lands on 10 s) |
| Offsets that each run on their own phase | `TAU * (u_progress + rand)` | `u_time + rand` |
| Scrolling textures | `offset = u_progress * distance` with the texture repeating every `distance` | Any scroll whose distance isn't a whole tile |
| Grain | chosen by frame number within the loop (`st_finish`) | `rand(frag + u_time)` |

`u_time` is safe only through the runtime, which sets it to `u_progress * u_period`: a term like
`sin(u_time * 0.37)` still has to complete a whole number of cycles in one period, and it doesn't.

## Choosing the period

Ten seconds is the shelf's default (102 of 177 shaders); 12 seconds for slower moods (45), 8 for
energetic ones (15), 20–30 for near-still ambient pieces (15). Longer loops make the repetition
harder to notice; shorter loops make an MP4 smaller.

How far the noise travels in one loop matters more than the period: `PERIOD_CELLS = 2` is a slow
drift, 3–4 is restless. Combine a long period with few cells for the calm look most backgrounds want.

## Checking it

Judge a seam against an ordinary frame step, never against zero. With grain and dithering, two
consecutive frames always differ by a little; a loop is seamless when the change across the seam is
about the same as the change between any two neighbouring frames. Judging by the largest single
pixel difference is wrong too: one pixel sitting on a dither boundary flips a whole level from
sub-step float noise, so a perfect loop can report a large maximum while its mean is zero.

`scripts/shadercheck.mjs` does this for you. It pins the shader's progress uniform to the frame just
before 1 and to 0, measures the change between them with grain averaged out, and compares it with an
ordinary step in the middle of the loop. It fails a seam more than twice an ordinary step.

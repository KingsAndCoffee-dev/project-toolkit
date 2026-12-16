# Layout: fluid first, poster when it earns it

Scrolltide's sections come in two builds. 13 of 31 are **fluid**: real layout that reflows from a
wide monitor to a phone. 18 are **posters**: a composition drawn on a fixed 1600 × 900 canvas and
scaled to the width of the page, height following from a 16:9 aspect ratio. Posters keep an
illustration-heavy design exactly as drawn, and they have one hard limit: scale a 1600-wide
canvas down to a 390px phone and 16px text lands at about 4px.

**Default to fluid.** Use a poster only when the composition itself is the point (a painted scene,
a hand-placed collage) and give it a separate phone layout.

## Fluid

- **The section's root is the container** (`container-type: inline-size`) and its internals respond
  to `@container`, not `@media`. The section then adapts to the slot it's dropped into, a narrow
  column or a full-bleed band, not to the window.
- **Sizes in container units with limits:** `clamp(30px, 4.6cqi, 52px)` for headings,
  `clamp(20px, 5cqi, 64px)` for side padding.
- **Heights from content,** not from the viewport. Where a section must fill the screen, use
  `min-height: 100svh`, never `100vh`: on phones `vh` includes the space under the address bar.
- **Line lengths capped** in `ch`: 34–60ch for body copy, 14–20ch for big statements.

## Poster

```tsx
// src/sections/lib/PosterFrame.tsx
'use client';

import { useEffect, useRef, useState, type ReactNode } from 'react';

export interface PosterFrameProps {
  /** The composition, laid out in pixels on a width × height canvas. */
  children: ReactNode;
  /** What phones get instead: a fluid layout of the same content. */
  phone: ReactNode;
  width?: number;
  height?: number;
  /** Below this container width, show `phone`. */
  phoneBelow?: number;
  className?: string;
}

/**
 * Scales a fixed-size composition to the width it's given, height following from the aspect ratio,
 * so it flows inline in a page like any block. Below `phoneBelow` it swaps to the phone layout,
 * because the canvas's text would be too small to read.
 */
export function PosterFrame({ children, phone, width = 1600, height = 900, phoneBelow = 640, className }: PosterFrameProps) {
  const root = useRef<HTMLDivElement>(null);
  const [box, setBox] = useState({ scale: 1, narrow: false });

  useEffect(() => {
    const el = root.current;
    if (!el) return;
    const ro = new ResizeObserver(([entry]) => {
      const w = entry.contentRect.width;
      setBox({ scale: w / width, narrow: w < phoneBelow });
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, [width, phoneBelow]);

  return (
    <div ref={root} className={className} style={{ position: 'relative', width: '100%' }}>
      {box.narrow ? (
        phone
      ) : (
        <div style={{ position: 'relative', width: '100%', aspectRatio: `${width} / ${height}`, overflow: 'hidden' }}>
          <div style={{ position: 'absolute', top: 0, left: 0, width, height, transformOrigin: '0 0', transform: `scale(${box.scale})` }}>
            {children}
          </div>
        </div>
      )}
    </div>
  );
}
```

- **Height comes from `aspect-ratio`,** not from `100vh` and not from the window: the section sits
  inline in a page that already exists. (A poster that sized itself to the viewport, with
  scroll-snap, was a slide deck, not a section.)
- **Smallest readable text** on the canvas is about 20px at 1600 wide: scaled to a 1024px laptop
  it's 13px. Anything smaller belongs in the phone layout only.
- **`scripts/sectioncheck.mjs` reports the smallest rendered text at 390px,** scale included, so a
  poster without a phone layout shows up immediately.

## Edges and seams

- **Check the edges at several widths.** Painted plates, masks and gradients that meet at a seam can
  open a hairline at one width only. One of our footers showed a 1px line on tall phones because an
  extension stopped at 3% while its mask faded to 4%.
- **The section's background reaches its own edges,** so it never shows the host's colour through a
  gap, and its first and last pixels match whatever the host puts above and below it, or you say in
  the notes what it expects.

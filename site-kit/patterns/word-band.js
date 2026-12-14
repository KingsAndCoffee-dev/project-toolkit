// WORD BAND — a big row of words (places, services…) that slides sideways as you scroll.
// It starts with the first word fully on screen and ends with the LAST word fully on screen,
// so no word is ever cut off, at any screen width. Needs GSAP + ScrollTrigger.
//
//   <div class="band"><div class="band-track" id="band">
//     <span>First</span><b>•</b><span>Second</span><b>•</b><span>Last</span>
//   </div></div>
//
//   .band{overflow:hidden}
//   .band-track{display:flex;align-items:center;gap:.6em;width:max-content;white-space:nowrap;will-change:transform}
//   @media (prefers-reduced-motion:reduce){.band-track{transform:none!important;flex-wrap:wrap;width:auto}}
//
export function wordBand(track, { pad = 32, start = 'top 85%', end = 'bottom 15%' } = {}) {
  const el = typeof track === 'string' ? document.querySelector(track) : track;
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const words = el.querySelectorAll('span'), last = words[words.length - 1];
  // measured fresh on every refresh, so resizing never cuts the last word
  const endX = () => -(last.offsetLeft + last.offsetWidth - innerWidth + pad);
  return gsap.fromTo(el, { x: pad }, { x: endX, ease: 'none',
    scrollTrigger: { trigger: el.parentElement, start, end, scrub: true, invalidateOnRefresh: true } });
}

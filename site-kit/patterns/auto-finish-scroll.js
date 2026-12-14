// AUTO-FINISH SCROLL — a scroll-driven animation that plays itself out if the visitor stops on it.
// Needs GSAP + ScrollTrigger. Scrolling drives `state.v` (0..1); after `idleMs` without scrolling, while the
// section is still in view, it tweens on to 1. Any new scroll takes control back. Optional pause points
// let the eye read a step (e.g. hold 0.4 s at the start of step 2).
//
//   autoFinish('#how', v => draw(v), { holds: [[0.39, 0.4]] });
//
export function autoFinish(trigger, render, { idleMs = 700, rate = 4, holds = [], start = 'top top', end = 'bottom bottom' } = {}) {
  const state = { v: 0 }; let tween = null, idle = null;
  const st = ScrollTrigger.create({
    trigger, start, end, scrub: 0.3,
    onUpdate(self) {
      if (tween) { tween.kill(); tween = null; }
      // going down never rewinds what auto-play already showed; going up follows the scroll
      state.v = self.direction < 0 ? self.progress : Math.max(state.v, self.progress); render(state.v);
      clearTimeout(idle);
      idle = setTimeout(() => {
        if (!self.isActive || state.v >= 1) return;
        tween = gsap.timeline({ onUpdate: () => render(state.v) });
        let from = state.v;
        for (const [at, secs] of holds) if (at > from) {
          tween.to(state, { v: at, duration: (at - from) * rate, ease: 'sine.inOut' }).to({}, { duration: secs }); from = at; }
        tween.to(state, { v: 1, duration: (1 - from) * rate, ease: 'sine.inOut' });
      }, idleMs);
    },
  });
  return { state, kill: () => { st.kill(); tween?.kill(); clearTimeout(idle); } };
}

import { Ascii } from './renderer.js';
import { heroScene } from './hero.js';
import { clamp, lerp, reduce } from './helpers.js';

export function mountHero(canvas) {
  const card = canvas.parentElement;
  const hero = new Ascii(canvas, heroScene, {
    cell: 11, base: 0.6, fps: 20, pointer: card,
    state: { lights: 0, groundY: (W, H) => H - (W < 640 ? 70 : H * 0.12) },
  });
  let raf, anim, gone = false;
  const loop = now => { hero.frame(now); if (!reduce) raf = requestAnimationFrame(loop); };
  raf = requestAnimationFrame(loop);
  document.fonts.ready.then(() => { if (!gone) hero.resize(); });
  return {
    setLights(on) {
      cancelAnimationFrame(anim);
      const from = hero.state.lights, t0 = performance.now(), dur = reduce ? 1 : 520;
      const step = now => {
        const k = clamp((now - t0) / dur);
        hero.state.lights = lerp(from, on ? 1 : 0, k);
        hero.draw();
        if (k < 1) anim = requestAnimationFrame(step);
      };
      anim = requestAnimationFrame(step);
    },
    stop() { gone = true; cancelAnimationFrame(raf); cancelAnimationFrame(anim); },
  };
}

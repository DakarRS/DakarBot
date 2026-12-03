import { DPR, RAMP, clamp, hash, reduce } from './helpers.js';

// ---------- ASCII renderer ----------
export class Ascii {
  constructor(canvas, scene, opts = {}) {
    this.c = canvas; this.ctx = canvas.getContext('2d');
    this.scene = scene;
    this.cell = opts.cell || 11;           // font px
    this.base = opts.base ?? 0.62;          // smooth gradient strength under glyphs
    this.fps = opts.fps || 18;
    this.low = document.createElement('canvas');
    this.lctx = this.low.getContext('2d', { willReadFrequently: true });
    this.hi = document.createElement('canvas');
    this.hctx = this.hi.getContext('2d');
    this.hiScale = opts.hiScale || 0.5;
    this.t = 0; this.last = 0; this.visible = true; this.mouse = null;
    this.state = opts.state || {};
    this.resize();
    new ResizeObserver(() => this.resize()).observe(canvas);
    new IntersectionObserver(([e]) => { this.visible = e.isIntersecting; }, { rootMargin: '80px' }).observe(canvas);
    if (opts.pointer) {
      const host = opts.pointer;
      host.addEventListener('pointermove', e => {
        const r = canvas.getBoundingClientRect();
        this.mouse = { x: e.clientX - r.left, y: e.clientY - r.top };
      });
      host.addEventListener('pointerleave', () => { this.mouse = null; });
    }
  }
  resize() {
    const r = this.c.getBoundingClientRect();
    this.W = Math.max(1, r.width); this.H = Math.max(1, r.height);
    this.c.width = Math.round(this.W * DPR); this.c.height = Math.round(this.H * DPR);
    this.ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    this.ctx.font = `500 ${this.cell}px "Geist Mono Variable", ui-monospace, monospace`;
    this.cw = Math.max(5, this.ctx.measureText('M').width + 0.6);
    this.ch = Math.round(this.cell * 1.18);
    this.cols = Math.ceil(this.W / this.cw); this.rows = Math.ceil(this.H / this.ch);
    this.low.width = this.cols; this.low.height = this.rows;
    this.hi.width = Math.ceil(this.W * this.hiScale); this.hi.height = Math.ceil(this.H * this.hiScale);
    this.draw();
  }
  frame(now) {
    if (this.visible && now - this.last > 1000 / this.fps) {
      this.t += reduce ? 0 : (now - (this.last || now)) / 1000;
      this.last = now;
      this.draw();
    }
  }
  draw() {
    const { ctx, lctx, W, H, cols, rows, cw, ch } = this;
    // 1. scene painted at cell resolution (one pixel = one glyph)
    lctx.setTransform(cols / W, 0, 0, rows / H, 0, 0);
    lctx.clearRect(0, 0, W, H);
    this.scene(lctx, W, H, this.t, this.state);
    const px = lctx.getImageData(0, 0, cols, rows).data;
    // 2. smooth gradient underneath
    ctx.clearRect(0, 0, W, H);
    ctx.imageSmoothingEnabled = true;
    ctx.globalAlpha = this.base;
    if (this.hiScale) {
      const hs = this.hiScale;
      this.hctx.setTransform(hs, 0, 0, hs, 0, 0);
      this.hctx.clearRect(0, 0, W, H);
      this.scene(this.hctx, W, H, this.t, this.state);
      ctx.drawImage(this.hi, 0, 0, W, H);
    } else ctx.drawImage(this.low, 0, 0, W, H);
    ctx.globalAlpha = 1;
    // 3. glyph layer
    ctx.font = `500 ${this.cell}px "Geist Mono Variable", ui-monospace, monospace`;
    ctx.textBaseline = 'top';
    const tick = Math.floor(this.t * 7);
    const m = this.mouse, mr = 150;
    for (let y = 0; y < rows; y++) {
      for (let x = 0; x < cols; x++) {
        const i = (y * cols + x) * 4;
        let r = px[i], g = px[i + 1], b = px[i + 2];
        let L = (0.3 * r + 0.55 * g + 0.15 * b) / 255;
        if (m) {
          const dx = x * cw - m.x, dy = y * ch - m.y, d = Math.sqrt(dx * dx + dy * dy);
          if (d < mr) { const k = 1 - d / mr; L += k * k * 0.35; r += k * 90; g += k * 70; b += k * 50; }
        }
        if (L < 0.07) continue;
        const n = hash(x, y, tick);
        let idx = Math.floor(clamp(L) * (RAMP.length - 1) + (n - 0.5) * 2.2);
        idx = Math.max(1, Math.min(RAMP.length - 1, idx));
        ctx.fillStyle = `rgba(${Math.min(255, r * 1.3 + 30) | 0},${Math.min(255, g * 1.3 + 22) | 0},${Math.min(255, b * 1.3 + 22) | 0},${0.55 + 0.4 * clamp(L)})`;
        ctx.fillText(RAMP[idx], x * cw, y * ch);
      }
    }
  }
}


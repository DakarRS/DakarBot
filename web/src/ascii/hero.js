import { ease, reduce } from './helpers.js';

// ---------- HERO SCENE: touge at sunset, NA roadster ----------
const sunLayer = document.createElement('canvas');
const sctx = sunLayer.getContext('2d');

function ridge(x, W, seed, amp, base) {
  const u = x / W;
  return base - amp * (
    0.55 * Math.sin(u * 5.1 + seed) +
    0.3 * Math.sin(u * 11.7 + seed * 2.3) +
    0.15 * Math.sin(u * 23.1 + seed * 0.7) + 0.6);
}

function drawCar(ctx, x0, gy, cw, k) {
  const s = cw / 100;
  ctx.save();
  ctx.translate(x0, gy - 24 * s);
  ctx.scale(s, s);
  // shadow
  const sh = ctx.createRadialGradient(50, 25, 2, 50, 25, 55);
  sh.addColorStop(0, 'rgba(0,0,0,.95)'); sh.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = sh; ctx.beginPath(); ctx.ellipse(50, 25, 56, 4.2, 0, 0, Math.PI * 2); ctx.fill();
  // headlight beam (drawn first, under the body)
  if (k > 0.55) {
    const a = (k - 0.55) / 0.45;
    const bm = ctx.createLinearGradient(7, 0, -150, 0);
    bm.addColorStop(0, `rgba(255,244,205,${0.85 * a})`);
    bm.addColorStop(0.4, `rgba(255,226,160,${0.35 * a})`);
    bm.addColorStop(1, 'rgba(255,210,140,0)');
    ctx.fillStyle = bm;
    ctx.beginPath(); ctx.moveTo(7, 10.5); ctx.lineTo(-150, -6); ctx.lineTo(-150, 34); ctx.lineTo(7, 14); ctx.closePath(); ctx.fill();
  }
  // body
  const body = new Path2D();
  body.moveTo(2, 21.5);
  body.bezierCurveTo(0.2, 21, 0.2, 17.6, 2.4, 16.4);
  body.lineTo(10, 14.4);
  body.bezierCurveTo(20, 13, 30, 12.4, 38.5, 12);
  body.lineTo(47, 5.6);
  body.bezierCurveTo(50, 4.4, 60, 4, 64, 5);
  body.bezierCurveTo(68, 6, 71, 9, 72, 11.4);
  body.lineTo(88, 11.8);
  body.bezierCurveTo(95, 12, 98, 13, 98.6, 15);
  body.lineTo(98.6, 21);
  body.bezierCurveTo(98.6, 23, 97, 24, 95, 24);
  body.lineTo(90.4, 24);
  body.arc(82, 24, 8.4, 0, Math.PI, true);
  body.lineTo(26.4, 24);
  body.arc(18, 24, 8.4, 0, Math.PI, true);
  body.lineTo(4, 24);
  body.bezierCurveTo(2.6, 24, 2, 23, 2, 21.5);
  body.closePath();
  const paint = ctx.createLinearGradient(0, 10, 0, 24);
  paint.addColorStop(0, '#ff5a66'); paint.addColorStop(0.25, '#ec1f35');
  paint.addColorStop(0.7, '#a50d1f'); paint.addColorStop(1, '#4c050c');
  ctx.fillStyle = paint; ctx.fill(body);
  // soft top + glass
  ctx.fillStyle = '#140708';
  ctx.beginPath(); ctx.moveTo(46.6, 6); ctx.bezierCurveTo(50, 4.6, 60, 4.2, 64, 5.2);
  ctx.bezierCurveTo(68, 6.2, 70.6, 9, 71.6, 11.4); ctx.lineTo(53.5, 11.8); ctx.closePath(); ctx.fill();
  ctx.fillStyle = '#2a1a22';
  ctx.beginPath(); ctx.moveTo(39.5, 12); ctx.lineTo(46.8, 6.2); ctx.lineTo(49.6, 6); ctx.lineTo(53.2, 11.9); ctx.closePath(); ctx.fill();
  // shoulder highlight (sun from behind/right)
  ctx.strokeStyle = 'rgba(255,190,150,.85)'; ctx.lineWidth = 0.7;
  ctx.beginPath(); ctx.moveTo(11, 14.6); ctx.bezierCurveTo(22, 13.3, 30, 12.7, 38.5, 12.3); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(72.4, 11.9); ctx.lineTo(88, 12.3); ctx.bezierCurveTo(94, 12.5, 97, 13.3, 97.8, 15); ctx.stroke();
  // door cut + side marker
  ctx.strokeStyle = 'rgba(40,0,6,.9)'; ctx.lineWidth = 0.45;
  ctx.beginPath(); ctx.moveTo(40, 13); ctx.lineTo(40.6, 22.5); ctx.moveTo(62, 12); ctx.lineTo(61, 22.5); ctx.stroke();
  ctx.fillStyle = '#ffb000'; ctx.fillRect(3.2, 18.6, 2.4, 1.1);
  // taillight
  ctx.fillStyle = '#ff2a2a'; ctx.fillRect(97.4, 14.6, 1.4, 3.6);
  // pop-up headlight pod
  const up = ease(k) * 4.4;
  ctx.fillStyle = '#d5172c';
  ctx.beginPath(); ctx.moveTo(6.4, 15.6); ctx.lineTo(13.6, 14.3); ctx.lineTo(13.6, 14.3 - up); ctx.lineTo(7.2, 15.4 - up * 0.98); ctx.closePath(); ctx.fill();
  if (k > 0.05) {
    ctx.fillStyle = k > 0.55 ? '#fff6d8' : '#6b5f58';
    ctx.fillRect(6.4, 15.3 - up * 0.98, 1.1, Math.max(0.3, up * 0.9));
  }
  // wheels
  for (const wx of [18, 82]) {
    ctx.fillStyle = '#060606'; ctx.beginPath(); ctx.arc(wx, 24, 6.9, 0, Math.PI * 2); ctx.fill();
    const rim = ctx.createRadialGradient(wx - 1, 23, 0.5, wx, 24, 4.4);
    rim.addColorStop(0, '#d9d9d9'); rim.addColorStop(1, '#5a5a5a');
    ctx.fillStyle = rim; ctx.beginPath(); ctx.arc(wx, 24, 4.2, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#1a1a1a'; ctx.beginPath(); ctx.arc(wx, 24, 1.1, 0, Math.PI * 2); ctx.fill();
  }
  ctx.restore();
}

export function heroScene(ctx, W, H, t, st) {
  const mobile = W < 640;
  // sky
  const sky = ctx.createLinearGradient(0, 0, 0, H);
  sky.addColorStop(0, '#12030a'); sky.addColorStop(0.3, '#3d0710');
  sky.addColorStop(0.55, '#a3121e'); sky.addColorStop(0.7, '#ff4e1f');
  sky.addColorStop(0.82, '#ffa13b'); sky.addColorStop(1, '#ffc56a');
  ctx.fillStyle = sky; ctx.fillRect(0, 0, W, H);
  // sun with scrolling bands
  const sx = mobile ? W * 0.62 : W * 0.7, sy = mobile ? H * 0.66 : H * 0.6;
  const sr = mobile ? Math.min(W * 0.42, H * 0.2) : Math.min(W, H) * 0.32;
  sunLayer.width = Math.ceil(W / 2); sunLayer.height = Math.ceil(H / 2);
  sctx.setTransform(0.5, 0, 0, 0.5, 0, 0);
  sctx.clearRect(0, 0, W, H);
  const sg = sctx.createLinearGradient(0, sy - sr, 0, sy + sr);
  sg.addColorStop(0, '#fff3c4'); sg.addColorStop(0.45, '#ffc163'); sg.addColorStop(1, '#ff4d24');
  sctx.fillStyle = sg; sctx.beginPath(); sctx.arc(sx, sy, sr, 0, Math.PI * 2); sctx.fill();
  sctx.globalCompositeOperation = 'destination-out';
  const band = sr * 0.16, off = (t * sr * 0.05) % band;
  for (let i = 0; i < 9; i++) {
    const y = sy + sr * 0.05 + i * band - off;
    const hgt = band * (0.12 + i * 0.07);
    if (y > sy) sctx.fillRect(sx - sr, y, sr * 2, hgt);
  }
  sctx.globalCompositeOperation = 'source-over';
  // glow
  const gl = ctx.createRadialGradient(sx, sy, sr * 0.6, sx, sy, sr * 2.2);
  gl.addColorStop(0, 'rgba(255,140,60,.55)'); gl.addColorStop(1, 'rgba(255,80,40,0)');
  ctx.fillStyle = gl; ctx.fillRect(0, 0, W, H);
  ctx.drawImage(sunLayer, 0, 0, W, H);
  // ridges
  const gy = st.groundY ? st.groundY(W, H) : H * 0.86;
  const layers = [
    { c: 'rgba(120,14,30,.85)', amp: H * 0.12, base: gy - H * 0.17, seed: 1.3 },
    { c: 'rgba(52,6,14,.95)', amp: H * 0.09, base: gy - H * 0.08, seed: 4.1 },
    { c: '#160306', amp: H * 0.05, base: gy - H * 0.015, seed: 7.7 }
  ];
  for (const l of layers) {
    ctx.fillStyle = l.c; ctx.beginPath(); ctx.moveTo(0, H);
    for (let i = 0; i <= 80; i++) { const x = W * i / 80; ctx.lineTo(x, ridge(x, W, l.seed, l.amp, l.base)); }
    ctx.lineTo(W, H); ctx.closePath(); ctx.fill();
  }
  // road
  ctx.fillStyle = '#0b0204'; ctx.fillRect(0, gy, W, H - gy);
  ctx.fillStyle = 'rgba(255,120,60,.35)'; ctx.fillRect(0, gy, W, Math.max(2, H * 0.004));
  const dashW = Math.max(60, W * 0.06), gap = dashW * 0.9, dy = gy + (H - gy) * 0.42;
  const doff = (t * dashW * 2.2) % (dashW + gap);
  ctx.fillStyle = '#ffb000';
  for (let x = -dashW + doff; x < W; x += dashW + gap) ctx.fillRect(x, dy, dashW, Math.max(3, H * 0.007));
  // car
  const cwid = mobile ? W * 0.8 : Math.min(W * 0.42, 720);
  const cx = mobile ? W * 0.12 : W * 0.53;
  const bob = reduce ? 0 : Math.sin(t * 9) * 0.6;
  drawCar(ctx, cx, gy + cwid * 0.014 + bob, cwid, st.lights || 0);
}


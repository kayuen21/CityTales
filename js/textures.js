/* ============================================================
 * CityTales — Procedural Offscreen Canvas Textures (zero external assets)
 * ============================================================ */
(function () {
  'use strict';

  function mulberry32(a) {
    return function () {
      a |= 0;
      a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function makeCanvas(size) {
    const c = document.createElement('canvas');
    c.width = size;
    c.height = size;
    return c;
  }

  /* Rich furrowed wood bark albedo + matching bump map */
  function createBarkTextures() {
    const size = 256;
    const albedoC = makeCanvas(size);
    const bumpC = makeCanvas(size);
    const aCtx = albedoC.getContext('2d');
    const bCtx = bumpC.getContext('2d');
    const rnd = mulberry32(9901);

    aCtx.fillStyle = '#473024';
    aCtx.fillRect(0, 0, size, size);
    bCtx.fillStyle = '#808080';
    bCtx.fillRect(0, 0, size, size);

    /* Deep organic vertical fissures */
    for (let i = 0; i < 88; i++) {
      const x = rnd() * size;
      const w = 2.5 + rnd() * 7.5;
      const dark = rnd() > 0.42;
      const gradA = aCtx.createLinearGradient(x - w, 0, x + w, 0);
      if (dark) {
        gradA.addColorStop(0, 'rgba(20,12,8,0)');
        gradA.addColorStop(0.5, 'rgba(18,10,7,0.68)');
        gradA.addColorStop(1, 'rgba(20,12,8,0)');
      } else {
        gradA.addColorStop(0, 'rgba(116,84,62,0)');
        gradA.addColorStop(0.5, 'rgba(112,80,58,0.44)');
        gradA.addColorStop(1, 'rgba(116,84,62,0)');
      }
      aCtx.fillStyle = gradA;
      aCtx.fillRect(x - w, 0, w * 2, size);

      const gradB = bCtx.createLinearGradient(x - w, 0, x + w, 0);
      gradB.addColorStop(0, 'rgba(128,128,128,0)');
      gradB.addColorStop(0.5, dark ? 'rgba(28,28,28,0.7)' : 'rgba(225,225,225,0.6)');
      gradB.addColorStop(1, 'rgba(128,128,128,0)');
      bCtx.fillStyle = gradB;
      bCtx.fillRect(x - w, 0, w * 2, size);
    }

    /* Fine horizontal bark plates & subtle coastal moss specks */
    for (let i = 0; i < 220; i++) {
      const x = rnd() * size;
      const y = rnd() * size;
      const lw = 6 + rnd() * 24;
      const lh = 1 + rnd() * 2.5;
      aCtx.fillStyle = rnd() > 0.90
        ? 'rgba(72,96,52,0.22)'
        : (rnd() > 0.45 ? 'rgba(16,9,6,0.42)' : 'rgba(122,90,68,0.18)');
      aCtx.fillRect(x, y, lw, lh);
      bCtx.fillStyle = rnd() > 0.5 ? 'rgba(38,38,38,0.34)' : 'rgba(210,210,210,0.24)';
      bCtx.fillRect(x, y, lw, lh);
    }

    const map = new THREE.CanvasTexture(albedoC);
    map.wrapS = map.wrapT = THREE.RepeatWrapping;
    map.repeat.set(2, 2);
    map.encoding = THREE.sRGBEncoding;

    const bumpMap = new THREE.CanvasTexture(bumpC);
    bumpMap.wrapS = bumpMap.wrapT = THREE.RepeatWrapping;
    bumpMap.repeat.set(2, 2);

    return { map, bumpMap };
  }

  /* Crisp botanical leaf with midrib */
  function drawLeaf(ctx, x, y, len, wid, angle, shade) {
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(angle);
    const v = Math.round(shade * 255);
    const hi = Math.min(255, Math.round((shade + 0.14) * 255));
    const lo = Math.round(v * 0.62);
    const grad = ctx.createLinearGradient(0, -len * 0.5, 0, len * 0.5);
    grad.addColorStop(0, `rgb(${hi},${hi},${hi})`);
    grad.addColorStop(1, `rgb(${lo},${lo},${lo})`);
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.moveTo(0, len * 0.54);
    ctx.bezierCurveTo(wid * 0.88, len * 0.16, wid * 0.82, -len * 0.28, 0, -len * 0.54);
    ctx.bezierCurveTo(-wid * 0.82, -len * 0.28, -wid * 0.88, len * 0.16, 0, len * 0.54);
    ctx.closePath();
    ctx.fill();

    ctx.strokeStyle = 'rgba(255,255,255,0.22)';
    ctx.lineWidth = Math.max(0.8, wid * 0.055);
    ctx.beginPath();
    ctx.moveTo(0, len * 0.44);
    ctx.lineTo(0, -len * 0.42);
    ctx.stroke();
    ctx.restore();
  }

  /* 5-petal blossom cluster (Bauhinia / Trumpet / Peach) */
  function drawBlossom(ctx, x, y, r, angle, shade) {
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(angle);
    const v = Math.round(shade * 255);
    const vDark = Math.round(shade * 165);
    for (let p = 0; p < 5; p++) {
      ctx.save();
      ctx.rotate((p * Math.PI * 2) / 5);
      const grad = ctx.createRadialGradient(0, -r * 0.12, r * 0.05, 0, -r * 0.48, r * 0.65);
      grad.addColorStop(0, `rgb(${Math.min(255, v + 22)},${Math.min(255, v + 22)},${Math.min(255, v + 22)})`);
      grad.addColorStop(1, `rgb(${vDark},${vDark},${vDark})`);
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.ellipse(0, -r * 0.46, r * 0.35, r * 0.54, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }
    ctx.fillStyle = 'rgba(255,246,205,0.92)';
    ctx.beginPath();
    ctx.arc(0, 0, r * 0.16, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  /* Pointed star-like maple/sweetgum leaf */
  function drawMapleLeaf(ctx, x, y, r, angle, shade) {
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(angle);
    const v = Math.round(shade * 255);
    const hi = Math.min(255, v + 26);
    const lo = Math.round(v * 0.62);
    const grad = ctx.createRadialGradient(0, 0, r * 0.1, 0, 0, r);
    grad.addColorStop(0, `rgb(${lo},${lo},${lo})`);
    grad.addColorStop(1, `rgb(${hi},${hi},${hi})`);
    ctx.fillStyle = grad;
    ctx.beginPath();
    const lobes = 5;
    for (let i = 0; i <= lobes * 2; i++) {
      const a = (i / (lobes * 2)) * Math.PI * 2 - Math.PI / 2;
      const isTip = i % 2 === 0;
      const rad = isTip ? r * (i === 0 ? 1.06 : 0.88) : r * 0.36;
      const px = Math.cos(a) * rad;
      const py = Math.sin(a) * rad;
      if (i === 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    }
    ctx.closePath();
    ctx.fill();
    ctx.restore();
  }

  /* High-density alpha-cutout botanical foliage card textures */
  function createFoliageTexture(leafType) {
    const size = 256;
    const c = makeCanvas(size);
    const ctx = c.getContext('2d');
    const rnd = mulberry32(leafType === 'blossom' ? 401 : leafType === 'maple' ? 709 : 211);
    ctx.clearRect(0, 0, size, size);

    const cx = size * 0.5;
    const cy = size * 0.5;
    const count = leafType === 'blossom' ? 60 : leafType === 'maple' ? 46 : 70;

    for (let i = 0; i < count; i++) {
      const frac = i / count;
      const ring = Math.sqrt(frac) * size * 0.36;
      const theta = rnd() * Math.PI * 2;
      const px = cx + Math.cos(theta) * ring;
      const py = cy + Math.sin(theta) * ring;
      const shade = 0.44 + frac * 0.56 * (0.85 + rnd() * 0.22);

      if (leafType === 'blossom') {
        if (rnd() > 0.24) {
          drawBlossom(ctx, px, py, 16 + rnd() * 14, rnd() * Math.PI * 2, shade);
        } else {
          drawLeaf(ctx, px, py, 34 + rnd() * 16, 18 + rnd() * 8, rnd() * Math.PI * 2, shade * 0.8);
        }
      } else if (leafType === 'maple') {
        drawMapleLeaf(ctx, px, py, 24 + rnd() * 16, rnd() * Math.PI * 2, shade);
      } else {
        drawLeaf(ctx, px, py, 36 + rnd() * 20, 18 + rnd() * 10, rnd() * Math.PI * 2, shade);
      }
    }

    const tex = new THREE.CanvasTexture(c);
    tex.encoding = THREE.sRGBEncoding;
    tex.anisotropy = 4;
    return tex;
  }

  /* Rock/granite texture for natural coastal boulders */
  function createRockTexture() {
    const size = 256;
    const c = makeCanvas(size);
    const ctx = c.getContext('2d');
    const rnd = mulberry32(5513);

    ctx.fillStyle = '#4c4340';
    ctx.fillRect(0, 0, size, size);

    for (let i = 0; i < 420; i++) {
      const x = rnd() * size;
      const y = rnd() * size;
      const r = 4 + rnd() * 22;
      const shade = 48 + Math.floor(rnd() * 68);
      ctx.fillStyle = `rgba(${shade + 10}, ${shade}, ${shade - 4}, ${0.14 + rnd() * 0.16})`;
      ctx.beginPath();
      ctx.ellipse(x, y, r, r * (0.45 + rnd() * 0.55), rnd() * Math.PI, 0, Math.PI * 2);
      ctx.fill();
    }
    /* Fine dark mineral cracks */
    ctx.strokeStyle = 'rgba(20,16,14,0.35)';
    ctx.lineWidth = 1.4;
    for (let i = 0; i < 28; i++) {
      let x = rnd() * size;
      let y = rnd() * size;
      ctx.beginPath();
      ctx.moveTo(x, y);
      for (let k = 0; k < 5; k++) {
        x += (rnd() - 0.5) * 36;
        y += (rnd() - 0.5) * 28;
        ctx.lineTo(x, y);
      }
      ctx.stroke();
    }
    const tex = new THREE.CanvasTexture(c);
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
    tex.encoding = THREE.sRGBEncoding;
    return tex;
  }

  /* Soft radial glow sprite */
  function createGlowTexture() {
    const size = 128;
    const c = makeCanvas(size);
    const ctx = c.getContext('2d');
    const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
    g.addColorStop(0, 'rgba(255,250,232,1)');
    g.addColorStop(0.24, 'rgba(255,212,130,0.72)');
    g.addColorStop(0.58, 'rgba(255,132,78,0.22)');
    g.addColorStop(1, 'rgba(255,100,60,0)');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, size, size);
    const tex = new THREE.CanvasTexture(c);
    tex.encoding = THREE.sRGBEncoding;
    return tex;
  }

  /* Warm dark teak plank texture for pier & sampan */
  function createWoodTexture() {
    const size = 128;
    const c = makeCanvas(size);
    const ctx = c.getContext('2d');
    const rnd = mulberry32(3105);
    ctx.fillStyle = '#5c3821';
    ctx.fillRect(0, 0, size, size);
    for (let y = 0; y < size; y += 16) {
      ctx.fillStyle = rnd() > 0.5 ? '#6b4228' : '#52301b';
      ctx.fillRect(0, y + 1, size, 14);
      ctx.fillStyle = 'rgba(18,9,4,0.52)';
      ctx.fillRect(0, y, size, 1);
      for (let k = 0; k < 10; k++) {
        ctx.fillStyle = 'rgba(30,16,8,0.2)';
        ctx.fillRect(rnd() * size, y + 2 + rnd() * 11, 16 + rnd() * 36, 1);
      }
    }
    const tex = new THREE.CanvasTexture(c);
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
    tex.encoding = THREE.sRGBEncoding;
    return tex;
  }

  function createAllTextures() {
    return {
      bark: createBarkTextures(),
      foliage: {
        blossom: createFoliageTexture('blossom'),
        broadleaf: createFoliageTexture('broadleaf'),
        maple: createFoliageTexture('maple')
      },
      rock: createRockTexture(),
      glow: createGlowTexture(),
      wood: createWoodTexture()
    };
  }

  window.CityTalesTextures = { createAllTextures };
})();

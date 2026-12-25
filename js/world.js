/* ============================================================
 * CityTales — Dramatic Realistic 3D World Engine (v2):
 *   • True-linear deep PBR terrain biomes (lush emerald, warm gold sand, dark granite)
 *   • Tapered 3-blade curved grass tufts (no square confetti!)
 *   • Seamless radial ocean disc melting into blazing sunset horizon
 *   • Dramatic sunset GLSL sky dome with glowing sun disc, rim-lit clouds & stars
 *   • High-detail textured boulders + curved teak sampan + wooden pier + lanterns
 *   • Unlimited dynamic island scaling + satellite archipelago islets (>38 trees)
 * ============================================================ */
(function () {
  'use strict';

  function hash2(ix, iz) {
    const n = Math.sin(ix * 127.1 + iz * 311.7) * 43758.5453123;
    return n - Math.floor(n);
  }
  function smoothstep(edge0, edge1, x) {
    const t = Math.max(0, Math.min(1, (x - edge0) / (edge1 - edge0)));
    return t * t * (3 - 2 * t);
  }
  function lerp(a, b, t) { return a + (b - a) * t; }
  function noise2D(x, z) {
    const ix = Math.floor(x);
    const iz = Math.floor(z);
    const fx = x - ix;
    const fz = z - iz;
    const ux = fx * fx * (3 - 2 * fx);
    const uz = fz * fz * (3 - 2 * fz);
    return lerp(
      lerp(hash2(ix, iz), hash2(ix + 1, iz), ux),
      lerp(hash2(ix, iz + 1), hash2(ix + 1, iz + 1), ux),
      uz
    );
  }
  function fbm2D(x, z, octaves) {
    let val = 0, amp = 0.5, freq = 1, norm = 0;
    for (let i = 0; i < (octaves || 4); i++) {
      val += amp * (noise2D(x * freq, z * freq) * 2 - 1);
      norm += amp;
      amp *= 0.5;
      freq *= 2.03;
    }
    return val / norm;
  }
  function ridge2D(x, z, octaves) {
    let val = 0, amp = 0.5, freq = 1, norm = 0;
    for (let i = 0; i < (octaves || 3); i++) {
      const n = 1 - Math.abs(noise2D(x * freq, z * freq) * 2 - 1);
      val += amp * n * n;
      norm += amp;
      amp *= 0.5;
      freq *= 2.08;
    }
    return val / norm;
  }
  function mulberry32(a) {
    return function () {
      a |= 0;
      a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  /* ---------------- Dynamic Unlimited-Scale Island Field ---------------- */
  function createIslandField(treeCount) {
    const n = Math.max(0, treeCount || 0);
    const islandRadius = Math.max(19.5, 13.8 + 2.55 * Math.sqrt(n));
    const maxRidgeHeight = Math.min(13.5, 5.2 + Math.sqrt(n) * 0.45);

    const islets = [];
    if (n > 38) {
      const extraIslets = Math.min(6, Math.floor((n - 30) / 14) + 1);
      const golden = 2.39996323;
      for (let i = 0; i < extraIslets; i++) {
        const ang = i * golden + 0.95;
        const adjAng = Math.abs(Math.atan2(Math.sin(ang - 2.35), Math.cos(ang - 2.35))) < 0.55
          ? ang + 0.95
          : ang;
        const r = Math.min(16, 8.2 + (i % 3) * 2.1 + Math.sqrt(n) * 0.25);
        const dist = islandRadius + r * 0.95 + 5.8 + (i % 2) * 3.5;
        islets.push({
          cx: Math.cos(adjAng) * dist,
          cz: Math.sin(adjAng) * dist,
          r,
          h: 4.2 + (i % 3) * 1.15
        });
      }
    }

    const maxIsletExtent = islets.reduce(
      (m, it) => Math.max(m, Math.hypot(it.cx, it.cz) + it.r),
      islandRadius
    );
    const worldExtent = maxIsletExtent + 16;

    const coveAngle = 2.32;
    const coveDirX = Math.cos(coveAngle);
    const coveDirZ = Math.sin(coveAngle);

    function mainIslandHeight(x, z) {
      const dist = Math.hypot(x, z);
      const ang = Math.atan2(z, x);

      const warp =
        Math.sin(ang * 2.0 + 0.6) * 0.08 +
        Math.cos(ang * 3.0 - 0.9) * 0.06 +
        fbm2D(x * 0.045 + 3.1, z * 0.045 - 1.7, 3) * 0.16;

      const coveAlign = Math.max(0, (x * coveDirX + z * coveDirZ) / (dist + 0.001));
      const coveCut = Math.pow(coveAlign, 5.0) * 0.23;

      const effR = islandRadius * (1.0 + warp - coveCut);
      const q = dist / effR;
      if (q > 1.75) return -5.5;

      const shelf = 1.0 - smoothstep(0.16, 1.06, q);
      const underwater = (1.0 - smoothstep(0.95, 1.65, q)) * 4.9 - 5.5;
      if (q >= 1.06) return underwater;

      const plateau = Math.pow(shelf, 0.72) * 3.05;

      const rx = x - (-islandRadius * 0.12);
      const rz = z - (-islandRadius * 0.24);
      const rDist = Math.hypot(rx, rz) / (islandRadius * 0.66);
      const ridgeMask = 1.0 - smoothstep(0.0, 1.15, rDist);
      const ridgeShape = Math.pow(ridgeMask, 1.55) * (maxRidgeHeight * 0.7) *
        (0.65 + 0.55 * ridge2D(x * 0.06 + 5.2, z * 0.06 + 2.4, 3));

      const hills = fbm2D(x * 0.065 + 11.4, z * 0.065 - 6.8, 4) * 1.35 * smoothstep(1.02, 0.35, q);
      const micro = fbm2D(x * 0.22, z * 0.22, 2) * 0.18 * smoothstep(1.02, 0.65, q);

      const coveBeachFlatten = 1.0 - Math.pow(coveAlign, 3.0) * smoothstep(0.98, 0.38, q) * 0.6;
      const land = (plateau + ridgeShape + hills + micro) * coveBeachFlatten;

      const backAlign = Math.max(0, -z / (dist + 0.001));
      const bluff = Math.pow(backAlign, 1.8) * smoothstep(0.98, 0.52, q) * 1.45;

      const edgeBlend = smoothstep(1.08, 0.76, q);
      return lerp(underwater, land + bluff, edgeBlend);
    }

    function sampleHeight(x, z) {
      let h = mainIslandHeight(x, z);
      for (let i = 0; i < islets.length; i++) {
        const it = islets[i];
        const dx = x - it.cx;
        const dz = z - it.cz;
        const q = Math.hypot(dx, dz) / (it.r * (1.0 + fbm2D(dx * 0.09 + i * 7, dz * 0.09, 2) * 0.14));
        if (q < 1.5) {
          const under = (1.0 - smoothstep(0.9, 1.45, q)) * 4.5 - 5.5;
          const dome = Math.pow(Math.max(0, 1.0 - smoothstep(0.1, 1.02, q)), 0.78) * it.h;
          const bump = fbm2D(x * 0.11 + 4, z * 0.11 - 2, 3) * 0.9 * smoothstep(1.0, 0.3, q);
          const ih = lerp(under, dome + bump, smoothstep(1.06, 0.75, q));
          if (ih > h) h = ih;
        }
      }
      return h;
    }

    function sampleSlope(x, z) {
      const e = 0.55;
      const dx = (sampleHeight(x + e, z) - sampleHeight(x - e, z)) / (2 * e);
      const dz = (sampleHeight(x, z + e) - sampleHeight(x, z - e)) / (2 * e);
      const ny = 1 / Math.sqrt(1 + dx * dx + dz * dz);
      return 1 - ny;
    }

    /* Bake 256×256 RGBA DataTexture heightmap for exact shoreline depth & foam */
    const mapSize = 256;
    const data = new Uint8Array(mapSize * mapSize * 4);
    for (let j = 0; j < mapSize; j++) {
      const v = j / (mapSize - 1);
      const z = (v * 2 - 1) * worldExtent;
      for (let i = 0; i < mapSize; i++) {
        const u = i / (mapSize - 1);
        const x = (u * 2 - 1) * worldExtent;
        const h = sampleHeight(x, z);
        const norm = Math.max(0, Math.min(1, (h + 6) / 20));
        const byte = Math.round(norm * 255);
        const idx = (j * mapSize + i) * 4;
        data[idx] = byte;
        data[idx + 1] = byte;
        data[idx + 2] = byte;
        data[idx + 3] = 255;
      }
    }
    const heightTexture = new THREE.DataTexture(data, mapSize, mapSize, THREE.RGBAFormat);
    heightTexture.minFilter = THREE.LinearFilter;
    heightTexture.magFilter = THREE.LinearFilter;
    heightTexture.wrapS = THREE.ClampToEdgeWrapping;
    heightTexture.wrapT = THREE.ClampToEdgeWrapping;
    heightTexture.needsUpdate = true;

    const pierAngle = coveAngle;
    let pierShoreR = islandRadius * 0.72;
    for (let r = islandRadius * 0.35; r < islandRadius * 1.1; r += 0.25) {
      if (sampleHeight(Math.cos(pierAngle) * r, Math.sin(pierAngle) * r) < 0.12) {
        pierShoreR = r;
        break;
      }
    }

    return {
      treeCount: n,
      islandRadius,
      maxRidgeHeight,
      worldExtent,
      coveAngle,
      pierShoreR,
      islets,
      sampleHeight,
      sampleSlope,
      heightTexture
    };
  }

  /* ---------------- Dramatic Sunset Sky Dome ---------------- */
  function buildSkyDome(sunDir) {
    const geo = new THREE.SphereGeometry(620, 48, 32);
    const mat = new THREE.ShaderMaterial({
      side: THREE.BackSide,
      depthWrite: false,
      fog: false,
      uniforms: {
        uSunDir: { value: sunDir.clone().normalize() },
        uTime: { value: 0 }
      },
      vertexShader: `
        varying vec3 vWorldDir;
        void main() {
          vec4 wp = modelMatrix * vec4(position, 1.0);
          vWorldDir = normalize(position);
          gl_Position = projectionMatrix * viewMatrix * wp;
        }
      `,
      fragmentShader: `
        uniform vec3 uSunDir;
        uniform float uTime;
        varying vec3 vWorldDir;

        float hash(vec2 p) {
          return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
        }
        float vnoise(vec2 p) {
          vec2 i = floor(p);
          vec2 f = fract(p);
          f = f * f * (3.0 - 2.0 * f);
          return mix(
            mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x),
            mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x),
            f.y
          );
        }
        float fbm(vec2 p) {
          float v = 0.0;
          float a = 0.5;
          mat2 m = mat2(0.8, 0.6, -0.6, 0.8);
          for (int i = 0; i < 5; i++) {
            v += a * vnoise(p);
            p = m * p * 2.05;
            a *= 0.5;
          }
          return v;
        }

        void main() {
          vec3 d = normalize(vWorldDir);
          float h = clamp(d.y, -0.2, 1.0);
          float sunDot = max(dot(d, normalize(uSunDir)), 0.0);

          /* Rich cinematic sunset in linear space */
          vec3 horizon = vec3(0.95, 0.34, 0.14);
          vec3 coral   = vec3(0.76, 0.16, 0.18);
          vec3 rose    = vec3(0.42, 0.06, 0.22);
          vec3 midSky  = vec3(0.09, 0.04, 0.22);
          vec3 zenith  = vec3(0.015, 0.02, 0.09);

          vec3 col = mix(horizon, coral, smoothstep(0.0, 0.085, h));
          col = mix(col, rose, smoothstep(0.06, 0.20, h));
          col = mix(col, midSky, smoothstep(0.16, 0.42, h));
          col = mix(col, zenith, smoothstep(0.36, 0.85, h));

          /* Solar atmospheric scatter + luminous glowing sun disc */
          col += vec3(1.0, 0.44, 0.10) * pow(sunDot, 4.0) * 0.72;
          col += vec3(1.2, 0.78, 0.36) * pow(sunDot, 22.0) * 0.85;
          float sunHalo = smoothstep(0.992, 0.999, dot(d, normalize(uSunDir)));
          col += vec3(1.4, 0.92, 0.42) * sunHalo * 0.9;
          float sunDisc = smoothstep(0.9982, 0.99925, dot(d, normalize(uSunDir)));
          col += vec3(2.8, 2.2, 1.25) * sunDisc;

          /* Twilight stars above clouds */
          if (d.y > 0.12) {
            vec2 starUv = floor(d.xz / (d.y + 0.16) * 185.0);
            float st = hash(starUv);
            if (st > 0.9935) {
              float tw = 0.5 + 0.5 * sin(uTime * 2.4 + st * 400.0);
              float vis = smoothstep(0.14, 0.48, d.y) * (1.0 - smoothstep(0.25, 0.8, sunDot));
              col += vec3(1.0, 0.92, 0.80) * tw * vis * 0.9;
            }
          }

          /* Dramatic sunset-lit layered clouds */
          if (d.y > 0.018) {
            vec2 uv = d.xz / (d.y + 0.16) * 1.1;
            uv.x += uTime * 0.009;
            uv.y -= uTime * 0.003;
            float c1 = fbm(uv);
            float c2 = fbm(uv * 2.15 - vec2(uTime * 0.008, 1.9));
            float density = smoothstep(0.42, 0.76, c1 * 0.72 + c2 * 0.28);
            float band = smoothstep(0.018, 0.09, d.y) * smoothstep(0.72, 0.22, d.y);
            density *= band;

            float rim = pow(sunDot, 2.0) * 0.95 + 0.18;
            vec3 cDark = mix(vec3(0.08, 0.03, 0.14), vec3(0.28, 0.07, 0.16), smoothstep(0.32, 0.04, d.y));
            vec3 cLit  = mix(vec3(0.95, 0.30, 0.16), vec3(1.35, 0.78, 0.32), pow(sunDot, 3.0));
            float edge = smoothstep(0.38, 0.65, c2) * 0.7 + pow(sunDot, 5.0) * 0.55;
            vec3 cCol = mix(cDark, cLit, clamp(edge * rim, 0.0, 1.0));
            col = mix(col, cCol, density * 0.82);
          }

          if (d.y < 0.0) {
            col = mix(horizon * 0.55, vec3(0.01, 0.04, 0.08), smoothstep(0.0, -0.25, d.y));
          }

          gl_FragColor = vec4(col, 1.0);
        }
      `
    });
    const mesh = new THREE.Mesh(geo, mat);
    mesh.renderOrder = -10;
    return { mesh, material: mat };
  }

  /* ---------------- Seamless Radial Gerstner Ocean ---------------- */
  function buildOcean(sunDir, islandField) {
    /* Circular disc with dense rings near island -> ZERO square corner edge! */
    const geo = new THREE.CircleGeometry(600, 96, 0, Math.PI * 2);
    /* Subdivide radially using a custom ring-plane hybrid for smooth waves near island */
    const radialSegs = 88;
    const rings = 72;
    const positions = [];
    const indices = [];
    positions.push(0, 0, 0);
    for (let rIdx = 1; rIdx <= rings; rIdx++) {
      const f = rIdx / rings;
      /* Quadratic spacing concentrates detail near the island & shoreline */
      const rad = f * f * 600;
      for (let aIdx = 0; aIdx < radialSegs; aIdx++) {
        const ang = (aIdx / radialSegs) * Math.PI * 2;
        positions.push(Math.cos(ang) * rad, 0, Math.sin(ang) * rad);
      }
    }
    for (let aIdx = 0; aIdx < radialSegs; aIdx++) {
      const next = (aIdx + 1) % radialSegs;
      indices.push(0, 1 + next, 1 + aIdx);
    }
    for (let rIdx = 1; rIdx < rings; rIdx++) {
      const rowA = 1 + (rIdx - 1) * radialSegs;
      const rowB = 1 + rIdx * radialSegs;
      for (let aIdx = 0; aIdx < radialSegs; aIdx++) {
        const next = (aIdx + 1) % radialSegs;
        indices.push(rowA + aIdx, rowA + next, rowB + next);
        indices.push(rowA + aIdx, rowB + next, rowB + aIdx);
      }
    }
    const oceanGeo = new THREE.BufferGeometry();
    oceanGeo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    oceanGeo.setIndex(indices);
    geo.dispose();

    const mat = new THREE.ShaderMaterial({
      uniforms: {
        uTime: { value: 0 },
        uSunDir: { value: sunDir.clone().normalize() },
        uHeightMap: { value: islandField.heightTexture },
        uWorldExtent: { value: islandField.worldExtent },
        /* Warm rose-amber horizon matching sky dome horizon blend */
        uHorizonColor: { value: new THREE.Color(0.86, 0.30, 0.16) }
      },
      vertexShader: `
        uniform float uTime;
        varying vec3 vWorldPos;
        varying float vWaveCrest;

        vec3 gerstner(vec2 pos, vec2 dir, float steep, float len, float speed) {
          float k = 6.283185 / len;
          float c = sqrt(9.8 / k) * speed;
          vec2 d = normalize(dir);
          float f = k * (dot(d, pos) - c * uTime);
          float a = steep / k;
          return vec3(d.x * a * cos(f), a * sin(f), d.y * a * cos(f));
        }

        void main() {
          vec3 p = position;
          float distFade = 1.0 - smoothstep(90.0, 320.0, length(p.xz));
          vec3 disp = vec3(0.0);
          disp += gerstner(p.xz, vec2(1.0, 0.35), 0.13, 20.0, 0.72);
          disp += gerstner(p.xz, vec2(-0.5, 0.85), 0.10, 12.5, 0.65);
          disp += gerstner(p.xz, vec2(0.32, -0.94), 0.08, 8.2, 0.78);
          disp += gerstner(p.xz, vec2(-0.82, -0.45), 0.06, 5.0, 0.86);
          p += disp * distFade;
          vWaveCrest = clamp(disp.y * 0.75 + 0.35, 0.0, 1.0);
          vec4 wp = modelMatrix * vec4(p, 1.0);
          vWorldPos = wp.xyz;
          gl_Position = projectionMatrix * viewMatrix * wp;
        }
      `,
      fragmentShader: `
        uniform float uTime;
        uniform vec3 uSunDir;
        uniform sampler2D uHeightMap;
        uniform float uWorldExtent;
        uniform vec3 uHorizonColor;
        varying vec3 vWorldPos;
        varying float vWaveCrest;

        float hash(vec2 p) {
          return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
        }
        float vnoise(vec2 p) {
          vec2 i = floor(p);
          vec2 f = fract(p);
          f = f * f * (3.0 - 2.0 * f);
          return mix(
            mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x),
            mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x),
            f.y
          );
        }
        float fbm(vec2 p) {
          float v = 0.0;
          float a = 0.5;
          for (int i = 0; i < 3; i++) {
            v += a * vnoise(p);
            p *= 2.1;
            a *= 0.5;
          }
          return v;
        }
        float sampleTerrainH(vec2 xz) {
          vec2 uv = xz / (uWorldExtent * 2.0) + 0.5;
          if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) return -6.0;
          return texture2D(uHeightMap, uv).r * 20.0 - 6.0;
        }

        void main() {
          vec2 xz = vWorldPos.xz;
          float camDist = length(cameraPosition - vWorldPos);
          float worldDist = length(xz);
          vec3 V = normalize(cameraPosition - vWorldPos);
          vec3 L = normalize(uSunDir);

          /* Crisp animated ripples */
          vec2 uv1 = xz * 0.28 + vec2(uTime * 0.28, -uTime * 0.14);
          vec2 uv2 = xz * 0.48 - vec2(uTime * 0.22, uTime * 0.24);
          float e = 0.16;
          float h0 = fbm(uv1) * 0.6 + fbm(uv2) * 0.4;
          float hx = fbm(uv1 + vec2(e, 0.0)) * 0.6 + fbm(uv2 + vec2(e, 0.0)) * 0.4;
          float hz = fbm(uv1 + vec2(0.0, e)) * 0.6 + fbm(uv2 + vec2(0.0, e)) * 0.4;
          float nStr = mix(1.05, 0.22, smoothstep(38.0, 240.0, camDist));
          vec3 N = normalize(vec3((h0 - hx) * nStr * 4.6, 1.0, (h0 - hz) * nStr * 4.6));

          float terrainH = sampleTerrainH(xz);
          float depth = max(0.0, -terrainH);

          /* Deep sapphire -> teal -> luminous tropical turquoise lagoon (linear RGB) */
          vec3 deepCol    = vec3(0.008, 0.048, 0.115);
          vec3 midCol     = vec3(0.015, 0.155, 0.22);
          vec3 shallowCol = vec3(0.04, 0.46, 0.44);
          vec3 waterCol = mix(shallowCol, midCol, smoothstep(0.0, 2.3, depth));
          waterCol = mix(waterCol, deepCol, smoothstep(1.6, 5.0, depth));

          /* Emerald wave-crest translucency */
          waterCol += vec3(0.03, 0.24, 0.22) * vWaveCrest * pow(max(dot(V, -L), 0.0), 2.0) * 0.55;

          /* Fresnel reflection of dramatic sunset sky */
          float fresnel = clamp(0.06 + pow(1.0 - max(dot(N, V), 0.0), 3.8) * 0.9, 0.0, 1.0);
          vec3 R = reflect(-V, N);
          vec3 skyRefl = mix(
            vec3(0.95, 0.38, 0.16),
            mix(vec3(0.46, 0.09, 0.24), vec3(0.04, 0.03, 0.14), smoothstep(0.14, 0.62, max(R.y, 0.0))),
            smoothstep(0.0, 0.20, max(R.y, 0.0))
          );
          vec3 col = mix(waterCol, skyRefl, fresnel * 0.85);

          /* Dual-lobe sparkling golden sun path */
          vec3 H = normalize(L + V);
          col += vec3(1.0, 0.56, 0.22) * pow(max(dot(N, H), 0.0), 24.0) * 0.55;
          col += vec3(2.0, 1.48, 0.82) * pow(max(dot(N, H), 0.0), 260.0) * 2.1;

          /* Delicate lacy shoreline surf foam */
          float fNoise = fbm(xz * 0.68 + vec2(uTime * 0.16, -uTime * 0.11));
          float lap = sin(depth * 5.8 - uTime * 2.2 + fNoise * 4.2) * 0.5 + 0.5;
          float inner = smoothstep(0.48, 0.0, depth + fNoise * 0.36 - 0.14);
          float outer = smoothstep(1.85, 0.1, depth) * smoothstep(0.56, 0.92, lap) * (0.4 + 0.6 * fNoise);
          float foam = clamp(inner * 0.9 + outer * 0.52, 0.0, 1.0);
          vec3 foamCol = mix(vec3(0.84, 0.92, 0.90), vec3(1.0, 0.72, 0.44), 0.46);
          col = mix(col, foamCol, foam * 0.86);

          /* Seamless radial horizon melt matching EXACT sky dome horizon scatter */
          float horizBlend = smoothstep(140.0, 560.0, worldDist);
          vec3 dirXZ = normalize(vec3(xz.x, 0.0, xz.y));
          vec3 sunXZ = normalize(vec3(L.x, 0.0, L.z));
          float sDot = max(dot(dirXZ, sunXZ), 0.0);
          vec3 skyHoriz = vec3(0.95, 0.34, 0.14);
          skyHoriz += vec3(1.0, 0.44, 0.10) * pow(sDot, 4.0) * 0.72;
          skyHoriz += vec3(1.2, 0.78, 0.36) * pow(sDot, 22.0) * 0.85;
          col = mix(col, skyHoriz, horizBlend);

          gl_FragColor = vec4(col, 1.0);
        }
      `
    });

    const mesh = new THREE.Mesh(oceanGeo, mat);
    mesh.position.y = 0;
    return { mesh, material: mat };
  }

  /* ---------------- Multi-Biome PBR Terrain (TRUE LINEAR RGB) ---------------- */
  function buildIslandTerrain(islandField) {
    const size = islandField.worldExtent * 2.05;
    const geo = new THREE.PlaneGeometry(size, size, 168, 168);
    geo.rotateX(-Math.PI / 2);

    const pos = geo.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      pos.setY(i, islandField.sampleHeight(pos.getX(i), pos.getZ(i)));
    }
    geo.computeVertexNormals();

    const mat = new THREE.MeshStandardMaterial({
      color: 0xffffff,
      roughness: 0.9,
      metalness: 0.02
    });

    mat.onBeforeCompile = (shader) => {
      shader.vertexShader = shader.vertexShader
        .replace(
          '#include <common>',
          `#include <common>
          varying vec3 vTerrainWorldPos;
          varying vec3 vTerrainWorldNormal;`
        )
        .replace(
          '#include <worldpos_vertex>',
          `#include <worldpos_vertex>
          vTerrainWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;
          vTerrainWorldNormal = normalize(mat3(modelMatrix) * objectNormal);`
        );

      shader.fragmentShader = shader.fragmentShader
        .replace(
          '#include <common>',
          `#include <common>
          varying vec3 vTerrainWorldPos;
          varying vec3 vTerrainWorldNormal;
          float ctHash(vec2 p) {
            return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
          }
          float ctNoise(vec2 p) {
            vec2 i = floor(p);
            vec2 f = fract(p);
            f = f * f * (3.0 - 2.0 * f);
            return mix(
              mix(ctHash(i), ctHash(i + vec2(1.0, 0.0)), f.x),
              mix(ctHash(i + vec2(0.0, 1.0)), ctHash(i + vec2(1.0, 1.0)), f.x),
              f.y
            );
          }
          float ctFbm(vec2 p) {
            float v = 0.0; float a = 0.5;
            for (int i = 0; i < 4; i++) {
              v += a * ctNoise(p);
              p *= 2.1;
              a *= 0.5;
            }
            return v;
          }`
        )
        .replace(
          '#include <color_fragment>',
          `#include <color_fragment>
          float tH = vTerrainWorldPos.y;
          float tSlope = 1.0 - clamp(vTerrainWorldNormal.y, 0.0, 1.0);
          vec2 tXZ = vTerrainWorldPos.xz;
          float n1 = ctFbm(tXZ * 0.16);
          float n2 = ctFbm(tXZ * 0.72 + 4.3);
          float nFine = ctNoise(tXZ * 2.8);

          /* True linear-space colors (rich, deep, saturated — NOT washed out!) */
          vec3 wetSand = vec3(0.16, 0.085, 0.042);
          vec3 drySand = mix(vec3(0.46, 0.30, 0.13), vec3(0.62, 0.42, 0.19), n2);

          vec3 grassLow  = vec3(0.022, 0.115, 0.028);
          vec3 grassMid  = vec3(0.052, 0.21, 0.032);
          vec3 grassHigh = vec3(0.12, 0.28, 0.048);
          vec3 grassCol = mix(grassLow, grassMid, smoothstep(0.24, 0.72, n1));
          grassCol = mix(grassCol, grassHigh, smoothstep(4.0, 9.2, tH) * 0.55 + n2 * 0.28);
          grassCol *= (0.78 + 0.42 * nFine);

          /* Subtle warm wildflower speckles */
          float fMask = smoothstep(0.86, 0.96, ctNoise(tXZ * 3.4)) * smoothstep(1.3, 2.5, tH) * (1.0 - smoothstep(0.18, 0.34, tSlope));
          vec3 fCol = mix(vec3(0.88, 0.56, 0.06), vec3(0.85, 0.18, 0.38), ctNoise(tXZ * 1.4));
          grassCol = mix(grassCol, fCol, fMask * 0.55);

          /* Coastal granite/basalt cliff rock with subtle strata */
          float strata = 0.78 + 0.26 * sin(tH * 4.2 + n1 * 4.0);
          vec3 rockDark = vec3(0.042, 0.034, 0.038);
          vec3 rockWarm = vec3(0.13, 0.092, 0.075);
          vec3 rockCol = mix(rockDark, rockWarm, n2) * strata;

          vec3 biome = mix(wetSand, drySand, smoothstep(0.14, 0.65, tH));
          float grassStart = 0.92 + (n1 - 0.5) * 0.45;
          biome = mix(biome, grassCol, smoothstep(grassStart, grassStart + 0.9, tH));

          float rockMask = smoothstep(0.32, 0.58, tSlope - (n2 - 0.5) * 0.1);
          float highRock = smoothstep(8.2, 12.2, tH) * 0.38;
          biome = mix(biome, rockCol, clamp(rockMask + highRock, 0.0, 1.0));

          diffuseColor.rgb = biome;`
        )
        .replace(
          '#include <roughnessmap_fragment>',
          `#include <roughnessmap_fragment>
          float wetMask = 1.0 - smoothstep(-0.1, 0.48, vTerrainWorldPos.y);
          roughnessFactor = mix(0.92, 0.15, wetMask);`
        );
    };

    const mesh = new THREE.Mesh(geo, mat);
    mesh.receiveShadow = true;
    mesh.castShadow = true;
    return { mesh, material: mat };
  }

  /* ---------------- Textured Coastal Boulders ---------------- */
  function buildBoulders(islandField, rockTex) {
    const group = new THREE.Group();
    const baseGeo = new THREE.IcosahedronGeometry(1, 3);
    const pos = baseGeo.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const vx = pos.getX(i);
      const vy = pos.getY(i);
      const vz = pos.getZ(i);
      const n = 0.78 + 0.34 * (fbm2D(vx * 1.4 + 2, vz * 1.4 - vy, 3) * 0.5 + 0.5);
      pos.setXYZ(i, vx * n * 1.2, vy * n * 0.74, vz * n * 1.08);
    }
    baseGeo.computeVertexNormals();

    const mat = new THREE.MeshStandardMaterial({
      map: rockTex,
      bumpMap: rockTex,
      bumpScale: 0.12,
      color: 0xffffff,
      roughness: 0.86,
      metalness: 0.05
    });

    const rnd = mulberry32(4409);
    const count = Math.min(48, 18 + Math.floor(islandField.islandRadius * 0.8));
    const mesh = new THREE.InstancedMesh(baseGeo, mat, count);
    mesh.castShadow = true;
    mesh.receiveShadow = true;

    const dummy = new THREE.Object3D();
    const col = new THREE.Color();
    let placed = 0;
    let tries = 0;
    while (placed < count && tries < 600) {
      tries++;
      const ang = rnd() * Math.PI * 2;
      if (Math.abs(Math.atan2(Math.sin(ang - islandField.coveAngle), Math.cos(ang - islandField.coveAngle))) < 0.28) {
        continue;
      }
      const r = islandField.islandRadius * (0.68 + rnd() * 0.36);
      const x = Math.cos(ang) * r;
      const z = Math.sin(ang) * r;
      const y = islandField.sampleHeight(x, z);
      if (y < -0.5 || y > 2.2) continue;

      const s = 0.75 + rnd() * 1.9;
      dummy.position.set(x, y - s * 0.22, z);
      dummy.rotation.set(rnd() * 0.5, rnd() * Math.PI * 2, rnd() * 0.5);
      dummy.scale.set(s * (0.9 + rnd() * 0.4), s * (0.65 + rnd() * 0.48), s * (0.85 + rnd() * 0.4));
      dummy.updateMatrix();
      mesh.setMatrixAt(placed, dummy.matrix);
      col.setHSL(0.06 + rnd() * 0.04, 0.12, 0.46 + rnd() * 0.22);
      mesh.setColorAt(placed, col);
      placed++;
    }
    mesh.count = placed;
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    group.add(mesh);
    return group;
  }

  /* ---------------- Wooden Pier + Curved Traditional Sampan Boat ---------------- */
  function buildPierAndBoat(islandField, woodTex) {
    const group = new THREE.Group();
    const ang = islandField.coveAngle;
    const shoreR = islandField.pierShoreR;
    const pierLen = 7.4;

    const pierGroup = new THREE.Group();
    pierGroup.position.set(Math.cos(ang) * (shoreR - 0.8), 0, Math.sin(ang) * (shoreR - 0.8));
    pierGroup.rotation.y = -ang + Math.PI / 2;

    const woodMat = new THREE.MeshStandardMaterial({
      map: woodTex,
      color: 0xa0704a,
      roughness: 0.86,
      metalness: 0.04
    });

    const deck = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.18, pierLen), woodMat);
    deck.position.set(0, 0.92, pierLen * 0.5);
    deck.castShadow = true;
    deck.receiveShadow = true;
    pierGroup.add(deck);

    const postGeo = new THREE.CylinderGeometry(0.11, 0.14, 2.7, 8);
    for (let z = 1.1; z <= pierLen - 0.3; z += 2.0) {
      [-0.9, 0.9].forEach((px) => {
        const post = new THREE.Mesh(postGeo, woodMat);
        post.position.set(px, 0.15, z);
        post.castShadow = true;
        post.receiveShadow = true;
        pierGroup.add(post);
      });
    }

    const lPost = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.08, 1.5, 6), woodMat);
    lPost.position.set(0.9, 1.65, pierLen - 0.35);
    pierGroup.add(lPost);

    const pLantern = new THREE.Mesh(new THREE.SphereGeometry(0.22, 12, 10), new THREE.MeshBasicMaterial({ color: 0xffdf88 }));
    pLantern.position.set(0.9, 2.42, pierLen - 0.35);
    pierGroup.add(pLantern);

    const pLight = new THREE.PointLight(0xffad48, 1.6, 16, 2);
    pLight.position.set(0.9, 2.42, pierLen - 0.35);
    pierGroup.add(pLight);

    group.add(pierGroup);

    /* Curved tapered wooden sampan boat */
    const boat = new THREE.Group();
    const hullMat = new THREE.MeshStandardMaterial({ color: 0x5c2f1b, roughness: 0.72, metalness: 0.08 });
    const trimMat = new THREE.MeshStandardMaterial({ color: 0xc93535, roughness: 0.55 });
    const awningMat = new THREE.MeshStandardMaterial({ color: 0xd9a86c, roughness: 0.85, side: THREE.DoubleSide });

    /* Tapered extruded hull profile */
    const hullShape = new THREE.Shape();
    hullShape.moveTo(0, 2.15);
    hullShape.quadraticCurveTo(0.86, 0.9, 0.78, -0.8);
    hullShape.quadraticCurveTo(0.65, -1.85, 0, -2.05);
    hullShape.quadraticCurveTo(-0.65, -1.85, -0.78, -0.8);
    hullShape.quadraticCurveTo(-0.86, 0.9, 0, 2.15);

    const hullGeo = new THREE.ExtrudeGeometry(hullShape, {
      depth: 0.48,
      bevelEnabled: true,
      bevelThickness: 0.14,
      bevelSize: 0.08,
      bevelSegments: 2
    });
    hullGeo.rotateX(Math.PI / 2);
    const hull = new THREE.Mesh(hullGeo, hullMat);
    hull.position.y = 0.48;
    hull.castShadow = true;
    boat.add(hull);

    /* Dark interior seat deck */
    const innerDeck = new THREE.Mesh(new THREE.BoxGeometry(1.18, 0.12, 2.8), trimMat);
    innerDeck.position.y = 0.45;
    boat.add(innerDeck);

    /* Curved bamboo sampan awning ribs */
    const awningGeo = new THREE.CylinderGeometry(0.68, 0.68, 1.55, 16, 1, true, 0, Math.PI);
    awningGeo.rotateZ(Math.PI / 2);
    awningGeo.rotateY(Math.PI / 2);
    const awning = new THREE.Mesh(awningGeo, awningMat);
    awning.position.set(0, 0.52, -0.15);
    awning.castShadow = true;
    boat.add(awning);

    /* Hanging glowing lantern on curved bow pole */
    const poleCurve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(0, 0.48, 1.3),
      new THREE.Vector3(0, 1.15, 1.85),
      new THREE.Vector3(0, 1.25, 2.2)
    ]);
    const pole = new THREE.Mesh(new THREE.TubeGeometry(poleCurve, 8, 0.035, 6, false), hullMat);
    boat.add(pole);

    const bowLantern = new THREE.Mesh(
      new THREE.SphereGeometry(0.18, 12, 10),
      new THREE.MeshBasicMaterial({ color: 0xffc864 })
    );
    bowLantern.position.set(0, 1.02, 2.2);
    boat.add(bowLantern);
    const bowLight = new THREE.PointLight(0xffa947, 1.4, 12, 2);
    bowLight.position.set(0, 1.02, 2.2);
    boat.add(bowLight);

    const boatR = shoreR + pierLen + 2.8;
    boat.position.set(Math.cos(ang + 0.18) * boatR, 0.05, Math.sin(ang + 0.18) * boatR);
    boat.rotation.y = ang + 1.05;
    group.add(boat);

    return { group, boat, boatBaseY: 0.05 };
  }

  /* ---------------- Tapered 3-Blade Curved Grass Tufts (NO flat squares!) ---------------- */
  function createGrassTuftGeo() {
    const pos = [];
    const norm = [];
    const idx = [];
    const blades = [
      { ang: 0.0, lean: 0.16, h: 0.62, w: 0.075 },
      { ang: 2.1, lean: 0.22, h: 0.48, w: 0.068 },
      { ang: 4.2, lean: 0.18, h: 0.54, w: 0.072 }
    ];
    blades.forEach((b) => {
      const base = pos.length / 3;
      const ca = Math.cos(b.ang);
      const sa = Math.sin(b.ang);
      const rx = -sa * b.w;
      const rz = ca * b.w;
      const midX = ca * b.lean * 0.42;
      const midZ = sa * b.lean * 0.42;
      const tipX = ca * b.lean;
      const tipZ = sa * b.lean;

      /* 5-vertex curved tapering blade */
      pos.push(
        -rx, 0, -rz,
        rx, 0, rz,
        midX - rx * 0.58, b.h * 0.52, midZ - rz * 0.58,
        midX + rx * 0.58, b.h * 0.52, midZ + rz * 0.58,
        tipX, b.h, tipZ
      );
      for (let i = 0; i < 5; i++) norm.push(ca * 0.3, 0.92, sa * 0.3);
      idx.push(base, base + 1, base + 3, base, base + 3, base + 2, base + 2, base + 3, base + 4);
    });
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(norm, 3));
    g.setIndex(idx);
    return g;
  }

  function buildGrassTufts(islandField) {
    const tuftGeo = createGrassTuftGeo();
    const mat = new THREE.MeshStandardMaterial({
      color: 0xffffff,
      roughness: 1.0,
      metalness: 0.0,
      side: THREE.DoubleSide
    });

    const rnd = mulberry32(8211);
    const target = Math.min(900, Math.floor(260 + islandField.islandRadius * 18));
    const mesh = new THREE.InstancedMesh(tuftGeo, mat, target);
    const dummy = new THREE.Object3D();
    const col = new THREE.Color();

    let placed = 0;
    let tries = 0;
    while (placed < target && tries < target * 8) {
      tries++;
      const r = Math.sqrt(rnd()) * islandField.islandRadius * 0.94;
      const a = rnd() * Math.PI * 2;
      const x = Math.cos(a) * r;
      const z = Math.sin(a) * r;
      const y = islandField.sampleHeight(x, z);
      const slope = islandField.sampleSlope(x, z);
      if (y < 1.38 || slope > 0.34) continue;

      const s = 0.65 + rnd() * 0.72;
      dummy.position.set(x, y - 0.04, z);
      dummy.rotation.set(0, rnd() * Math.PI * 2, 0);
      dummy.scale.set(s, s * (0.72 + rnd() * 0.62), s);
      dummy.updateMatrix();
      mesh.setMatrixAt(placed, dummy.matrix);
      /* Rich deep tropical emerald to warm olive (prevents sunlit whiteout) */
      col.setHSL(0.24 + rnd() * 0.06, 0.62 + rnd() * 0.18, 0.14 + rnd() * 0.11);
      mesh.setColorAt(placed, col);
      placed++;
    }
    mesh.count = placed;
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    return mesh;
  }

  /* ---------------- Floating Sky/Water Lanterns & Fireflies ---------------- */
  function buildAtmosphereParticles(islandField, glowTex) {
    const group = new THREE.Group();
    const rnd = mulberry32(6017);

    const lanternCount = 26;
    const lGeo = new THREE.BufferGeometry();
    const lPos = new Float32Array(lanternCount * 3);
    const lBase = [];
    for (let i = 0; i < lanternCount; i++) {
      const isSky = i < 12;
      const a = rnd() * Math.PI * 2;
      const r = isSky
        ? islandField.islandRadius * (0.55 + rnd() * 1.15)
        : islandField.islandRadius * (1.14 + rnd() * 0.9);
      const x = Math.cos(a) * r;
      const z = Math.sin(a) * r;
      const y = isSky ? (7 + rnd() * 14) : 0.45;
      lPos[i * 3] = x;
      lPos[i * 3 + 1] = y;
      lPos[i * 3 + 2] = z;
      lBase.push({ x, y, z, isSky, phase: rnd() * Math.PI * 2, speed: 0.35 + rnd() * 0.42 });
    }
    lGeo.setAttribute('position', new THREE.BufferAttribute(lPos, 3));
    const lMat = new THREE.PointsMaterial({
      map: glowTex,
      color: 0xffc668,
      size: 2.2,
      transparent: true,
      opacity: 0.88,
      blending: THREE.AdditiveBlending,
      depthWrite: false
    });
    group.add(new THREE.Points(lGeo, lMat));

    const flyCount = 72;
    const fGeo = new THREE.BufferGeometry();
    const fPos = new Float32Array(flyCount * 3);
    const fBase = [];
    for (let i = 0; i < flyCount; i++) {
      const a = rnd() * Math.PI * 2;
      const r = Math.sqrt(rnd()) * islandField.islandRadius * 0.92;
      const x = Math.cos(a) * r;
      const z = Math.sin(a) * r;
      const y = Math.max(1.6, islandField.sampleHeight(x, z)) + 1.4 + rnd() * 6.0;
      fPos[i * 3] = x;
      fPos[i * 3 + 1] = y;
      fPos[i * 3 + 2] = z;
      fBase.push({ x, y, z, phase: rnd() * Math.PI * 2, speed: 0.5 + rnd() * 0.7 });
    }
    fGeo.setAttribute('position', new THREE.BufferAttribute(fPos, 3));
    const fMat = new THREE.PointsMaterial({
      map: glowTex,
      color: 0xffe49a,
      size: 0.82,
      transparent: true,
      opacity: 0.72,
      blending: THREE.AdditiveBlending,
      depthWrite: false
    });
    group.add(new THREE.Points(fGeo, fMat));

    function update(t) {
      const lp = lGeo.attributes.position;
      for (let i = 0; i < lanternCount; i++) {
        const b = lBase[i];
        lp.setXYZ(
          i,
          b.x + Math.sin(t * 0.22 + b.phase) * (b.isSky ? 1.4 : 0.45),
          b.y + (b.isSky ? Math.sin(t * b.speed + b.phase) * 0.85 : Math.sin(t * 1.4 + b.phase) * 0.14),
          b.z
        );
      }
      lp.needsUpdate = true;

      const fp = fGeo.attributes.position;
      for (let i = 0; i < flyCount; i++) {
        const b = fBase[i];
        fp.setXYZ(
          i,
          b.x + Math.sin(t * b.speed + b.phase) * 0.85,
          b.y + Math.sin(t * b.speed * 1.2 + b.phase * 2) * 0.6,
          b.z + Math.cos(t * b.speed * 0.8 + b.phase) * 0.85
        );
      }
      fp.needsUpdate = true;
    }

    return { group, update };
  }

  /* ---------------- Soaring Seabirds ---------------- */
  function buildBirds(islandField) {
    const group = new THREE.Group();
    const mat = new THREE.MeshBasicMaterial({ color: 0x241028, side: THREE.DoubleSide });
    const birds = [];
    for (let i = 0; i < 6; i++) {
      const b = new THREE.Group();
      const wingGeo = new THREE.BufferGeometry();
      wingGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array([
        0, 0, 0.2,
        0.92, 0.08, -0.14,
        0, 0, -0.14
      ]), 3));
      const right = new THREE.Mesh(wingGeo, mat);
      const left = new THREE.Mesh(wingGeo, mat);
      left.scale.x = -1;
      b.add(left, right);
      b.scale.setScalar(0.65 + (i % 3) * 0.18);
      group.add(b);
      birds.push({
        group: b,
        left,
        right,
        radius: islandField.islandRadius * (0.95 + (i % 3) * 0.35),
        height: 13 + (i % 4) * 3.5,
        speed: 0.14 + (i % 3) * 0.045,
        phase: (i / 6) * Math.PI * 2,
        flapSpeed: 4.2 + (i % 3) * 0.8
      });
    }
    function update(t) {
      for (let i = 0; i < birds.length; i++) {
        const bd = birds[i];
        const a = bd.phase + t * bd.speed;
        bd.group.position.set(Math.cos(a) * bd.radius, bd.height + Math.sin(t * 0.9 + bd.phase) * 0.9, Math.sin(a) * bd.radius);
        bd.group.rotation.y = -a;
        const flap = Math.sin(t * bd.flapSpeed + bd.phase) * 0.4;
        bd.left.rotation.z = -flap;
        bd.right.rotation.z = flap;
      }
    }
    return { group, update };
  }

  /* ---------------- Full Dynamic World Assembly ---------------- */
  function createWorld(treeCount, sunDir, textures) {
    const islandField = createIslandField(treeCount);
    const group = new THREE.Group();

    const terrain = buildIslandTerrain(islandField);
    const ocean = buildOcean(sunDir, islandField);
    const boulders = buildBoulders(islandField, textures.rock);
    const pierBoat = buildPierAndBoat(islandField, textures.wood);
    const grass = buildGrassTufts(islandField);
    const particles = buildAtmosphereParticles(islandField, textures.glow);
    const birds = buildBirds(islandField);

    group.add(terrain.mesh, ocean.mesh, boulders, pierBoat.group, grass, particles.group, birds.group);

    function update(t) {
      ocean.material.uniforms.uTime.value = t;
      pierBoat.boat.position.y = pierBoat.boatBaseY + Math.sin(t * 1.35) * 0.13;
      pierBoat.boat.rotation.z = Math.sin(t * 1.1 + 0.6) * 0.042;
      pierBoat.boat.rotation.x = Math.cos(t * 0.95) * 0.022;
      particles.update(t);
      birds.update(t);
    }

    function dispose() {
      group.traverse((obj) => {
        if (obj.geometry) obj.geometry.dispose();
        if (obj.material) {
          const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
          mats.forEach((m) => m.dispose());
        }
      });
      if (islandField.heightTexture) islandField.heightTexture.dispose();
    }

    return { group, islandField, ocean, terrain, update, dispose };
  }

  window.CityTalesWorld = { createWorld, buildSkyDome, mulberry32 };
})();

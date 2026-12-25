/* ============================================================
 * CityTales — Unlimited Realistic 3D Forest Engine (v2)
 *   • Smooth flared trunks with clean bark normals (no pale band or stiff sticks!)
 *   • Rich deep saturated foliage ramps (crimson flame, electric jacaranda,
 *     tropical emerald banyan, golden trumpet, magenta bauhinia, fiery maple)
 *   • Golden-angle unlimited layout + glowing hover ring + hit proxies
 * ============================================================ */
(function () {
  'use strict';

  const GOLDEN_ANGLE = 2.399963229728653;

  function mulberry32(a) {
    return function () {
      a |= 0;
      a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function hashString(str) {
    let h = 2166136261;
    for (let i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return h >>> 0;
  }

  /* ---------------- Unlimited Deterministic Layout ---------------- */
  function layoutTrees(stories, islandField) {
    const count = stories.length;
    const baseScale = count <= 6
      ? 1.24
      : count <= 18
        ? 1.06
        : count <= 45
          ? 0.94
          : 0.86;

    const minDist = Math.max(2.6, 4.4 * baseScale * 0.85);
    const placements = [];
    const maxR = islandField.worldExtent - 3.5;

    for (let i = 0; i < count; i++) {
      const st = stories[i];
      const rnd = mulberry32(hashString(st.id || `story-${i}`) + 17);
      let placed = null;

      const startK = i === 0 ? 0.5 : i * 1.1;
      for (let step = 0; step < 320; step++) {
        const k = startK + step * 0.65;
        let r;
        let ang;
        if (count <= 6 && step < 40) {
          ang = -Math.PI * 0.78 + (i / Math.max(1, count)) * Math.PI * 1.62 + (step * 0.14);
          r = 5.4 + (i % 2) * 3.0 + step * 0.18;
        } else {
          ang = k * GOLDEN_ANGLE + (rnd() - 0.5) * 0.18;
          r = Math.sqrt(k + 0.6) * (baseScale * 3.85) + (step > 40 ? step * 0.08 : 0);
        }
        if (r > maxR) r = maxR * (0.25 + rnd() * 0.7);

        const x = Math.cos(ang) * r;
        const z = Math.sin(ang) * r;

        const aNorm = Math.atan2(Math.sin(ang - islandField.coveAngle), Math.cos(ang - islandField.coveAngle));
        if (Math.abs(aNorm) < 0.26 && r > islandField.pierShoreR - 4.0) continue;

        const y = islandField.sampleHeight(x, z);
        const slope = islandField.sampleSlope(x, z);
        if (y < 1.38 || slope > 0.36) continue;

        let clear = true;
        const reqDist = step < 120 ? minDist : minDist * 0.76;
        for (let j = 0; j < placements.length; j++) {
          if (Math.hypot(x - placements[j].x, z - placements[j].z) < reqDist) {
            clear = false;
            break;
          }
        }
        if (!clear) continue;

        placed = {
          story: st, x, y, z,
          scale: baseScale * (0.88 + rnd() * 0.24),
          yaw: rnd() * Math.PI * 2,
          seed: hashString(st.id || `s-${i}`)
        };
        break;
      }

      if (!placed) {
        const ang = i * GOLDEN_ANGLE;
        const r = Math.min(islandField.islandRadius * 0.72, 3.0 + (i % 7) * 1.9);
        const x = Math.cos(ang) * r;
        const z = Math.sin(ang) * r;
        placed = {
          story: st, x, y: Math.max(1.2, islandField.sampleHeight(x, z)), z,
          scale: baseScale * 0.85,
          yaw: rnd() * Math.PI * 2,
          seed: hashString(st.id || `s-${i}`)
        };
      }
      placements.push(placed);
    }
    return placements;
  }

  /* Smooth tapered curved tube with continuous root-flare option (zero pale band!) */
  function appendBranchTube(buffers, curve, rStart, rEnd, radialSegs, lengthSegs, flareRoot) {
    const baseVertex = buffers.positions.length / 3;
    const frames = curve.computeFrenetFrames(lengthSegs, false);
    const v = new THREE.Vector3();
    const n = new THREE.Vector3();

    for (let i = 0; i <= lengthSegs; i++) {
      const t = i / lengthSegs;
      const p = curve.getPointAt(t);
      let radius = rStart + (rEnd - rStart) * Math.pow(t, 0.85);
      /* Natural organic trunk base root flare */
      const flareAmt = flareRoot ? Math.pow(Math.max(0, 1 - t / 0.28), 2.2) : 0;
      const N = frames.normals[i];
      const B = frames.binormals[i];

      for (let j = 0; j <= radialSegs; j++) {
        const theta = (j / radialSegs) * Math.PI * 2;
        const flute = flareRoot ? (1 + flareAmt * (0.68 + 0.34 * Math.cos(theta * 5))) : 1;
        const sin = Math.sin(theta);
        const cos = Math.cos(theta);
        n.set(
          cos * N.x + sin * B.x,
          cos * N.y + sin * B.y,
          cos * N.z + sin * B.z
        ).normalize();
        v.copy(p).addScaledVector(n, radius * flute);
        buffers.positions.push(v.x, v.y, v.z);
        buffers.normals.push(n.x, n.y, n.z);
        buffers.uvs.push(j / radialSegs, t * 2.0);
      }
    }

    const row = radialSegs + 1;
    for (let i = 0; i < lengthSegs; i++) {
      for (let j = 0; j < radialSegs; j++) {
        const a = baseVertex + i * row + j;
        const b = baseVertex + (i + 1) * row + j;
        const c = baseVertex + (i + 1) * row + (j + 1);
        const d = baseVertex + i * row + (j + 1);
        buffers.indices.push(a, d, b, b, d, c);
      }
    }
  }

  /* Crossed curved botanical foliage card geometry */
  function createFoliageClusterGeo() {
    const g = new THREE.BufferGeometry();
    const pos = [], norm = [], uvs = [], idx = [];

    function addCard(yaw, pitch) {
      const base = pos.length / 3;
      const m = new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(pitch, yaw, 0));
      const p0 = [
        new THREE.Vector3(-0.56, -0.52, -0.06),
        new THREE.Vector3(0.56, -0.52, 0.06),
        new THREE.Vector3(0.56, 0.52, -0.06),
        new THREE.Vector3(-0.56, 0.52, 0.06)
      ];
      const u0 = [[0, 0], [1, 0], [1, 1], [0, 1]];
      const n0 = [
        new THREE.Vector3(-0.28, 0.35, 0.88).normalize(),
        new THREE.Vector3(0.28, 0.35, 0.88).normalize(),
        new THREE.Vector3(0.28, 0.65, 0.68).normalize(),
        new THREE.Vector3(-0.28, 0.65, 0.68).normalize()
      ];
      for (let i = 0; i < 4; i++) {
        p0[i].applyMatrix4(m);
        n0[i].applyMatrix4(m).normalize();
        pos.push(p0[i].x, p0[i].y, p0[i].z);
        norm.push(n0[i].x, n0[i].y, n0[i].z);
        uvs.push(u0[i][0], u0[i][1]);
      }
      idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
    }

    addCard(0, 0.14);
    addCard(Math.PI * 0.42, -0.1);
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(norm, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
    g.setIndex(idx);
    return g;
  }

  /* Push sRGB species colors richer/deeper so ACESFilmic sunset pops vividly */
  function boostColor(hex, satDelta, lightMul) {
    const c = new THREE.Color(hex);
    const hsl = { h: 0, s: 0, l: 0 };
    c.getHSL(hsl);
    c.setHSL(hsl.h, Math.min(1, hsl.s + satDelta), Math.max(0.06, Math.min(0.82, hsl.l * lightMul)));
    return c;
  }

  function buildForest(stories, islandField, textures) {
    const { TREE_SPECIES, SPECIES_LIST } = window.CityTalesData;
    const group = new THREE.Group();
    const placements = layoutTrees(stories, islandField);

    const barkBuffers = { positions: [], normals: [], uvs: [], indices: [] };
    const foliageBuckets = { blossom: [], broadleaf: [], maple: [] };
    const fruits = [];
    const hitProxies = [];
    const treeMeta = new Map();

    const cardsPerCrown = stories.length <= 16 ? 13 : stories.length <= 45 ? 9 : 6;

    placements.forEach((pl, idx) => {
      const st = pl.story;
      const spec = TREE_SPECIES[st.species] || TREE_SPECIES[SPECIES_LIST[idx % SPECIES_LIST.length]];
      const rnd = mulberry32(pl.seed + 313);
      const s = pl.scale;
      const trunkH = (3.4 + rnd() * 1.1) * spec.heightMul * s;
      const baseR = (0.44 + rnd() * 0.08) * s;
      const leanX = (rnd() - 0.5) * 0.48 * s;
      const leanZ = (rnd() - 0.5) * 0.48 * s;

      /* Single smooth fluted-root-flare curved trunk */
      const rootPos = new THREE.Vector3(pl.x, pl.y - 0.45, pl.z);
      const mid1 = new THREE.Vector3(pl.x + leanX * 0.35, pl.y + trunkH * 0.42, pl.z + leanZ * 0.35);
      const trunkTop = new THREE.Vector3(pl.x + leanX, pl.y + trunkH, pl.z + leanZ);
      const trunkCurve = new THREE.CatmullRomCurve3([rootPos, mid1, trunkTop]);
      appendBranchTube(barkBuffers, trunkCurve, baseR * 1.1, baseR * 0.44, 10, 7, true);

      /* Primary spreading limbs */
      const branchCount = 4 + (rnd() > 0.45 ? 1 : 0);
      const subCrowns = [
        {
          center: trunkTop.clone().add(new THREE.Vector3(0, 1.38 * spec.heightMul * s, 0)),
          radius: (2.0 + rnd() * 0.35) * spec.radiusMul * s
        }
      ];

      for (let b = 0; b < branchCount; b++) {
        const ba = pl.yaw + (b / branchCount) * Math.PI * 2 + (rnd() - 0.5) * 0.46;
        const spread = (1.75 + rnd() * 1.2) * spec.radiusMul * s;
        const rise = (spec.crownProfile === 'tall' ? 2.4 : spec.crownProfile === 'umbrella' ? 1.15 : 1.55) * (0.85 + rnd() * 0.35) * s;
        const bStart = trunkCurve.getPointAt(0.62 + rnd() * 0.3);
        const bMid = bStart.clone().add(new THREE.Vector3(Math.cos(ba) * spread * 0.52, rise * 0.62, Math.sin(ba) * spread * 0.52));
        const bEnd = bStart.clone().add(new THREE.Vector3(Math.cos(ba) * spread, rise, Math.sin(ba) * spread));
        appendBranchTube(barkBuffers, new THREE.CatmullRomCurve3([bStart, bMid, bEnd]), baseR * 0.34, baseR * 0.09, 6, 3, false);

        subCrowns.push({
          center: bEnd.clone().add(new THREE.Vector3(0, 0.35 * s, 0)),
          radius: (1.46 + rnd() * 0.48) * spec.radiusMul * s
        });

        /* Delicate banyan aerial roots */
        if (spec.aerialRoots && rnd() > 0.38) {
          const dropTop = bMid.clone();
          const dropBot = new THREE.Vector3(dropTop.x + (rnd() - 0.5) * 0.28, Math.max(pl.y - 0.25, islandField.sampleHeight(dropTop.x, dropTop.z) - 0.2), dropTop.z + (rnd() - 0.5) * 0.28);
          const dropMid = dropTop.clone().lerp(dropBot, 0.5).add(new THREE.Vector3((rnd() - 0.5) * 0.14, 0, (rnd() - 0.5) * 0.14));
          appendBranchTube(barkBuffers, new THREE.CatmullRomCurve3([dropTop, dropMid, dropBot]), 0.055 * s, 0.028 * s, 4, 2, false);
        }
      }

      /* Richly saturated colour ramp */
      const cDark = boostColor(spec.canopyDark, 0.18, 0.78);
      const cMid = boostColor(spec.canopyMid, 0.22, 0.88);
      const cLight = boostColor(spec.canopyLight, 0.16, 0.96);
      const cFruit = new THREE.Color(spec.fruitColor);
      const bucket = foliageBuckets[spec.leafType] || foliageBuckets.broadleaf;

      let crownMinY = Infinity, crownMaxY = -Infinity;
      const crownCenterAcc = new THREE.Vector3();

      subCrowns.forEach((sc, sIdx) => {
        crownCenterAcc.add(sc.center);
        crownMinY = Math.min(crownMinY, sc.center.y - sc.radius);
        crownMaxY = Math.max(crownMaxY, sc.center.y + sc.radius);

        for (let c = 0; c < cardsPerCrown; c++) {
          const phi = Math.acos(1 - 2 * rnd());
          const theta = rnd() * Math.PI * 2;
          const shellR = sc.radius * (0.25 + Math.pow(rnd(), 0.56) * 0.75);
          const ox = Math.sin(phi) * Math.cos(theta) * shellR;
          const oy = Math.cos(phi) * shellR * (spec.crownProfile === 'umbrella' ? 0.58 : 0.78);
          const oz = Math.sin(phi) * Math.sin(theta) * shellR;

          const cardPos = sc.center.clone().add(new THREE.Vector3(ox, oy, oz));
          const cardScale = (1.2 + rnd() * 0.68) * (sIdx === 0 ? 1.1 : 0.96) * s;
          const hFrac = Math.max(0, Math.min(1, (oy / (sc.radius * 0.78) + 1) * 0.5));
          const col = new THREE.Color();
          if (hFrac < 0.45) col.copy(cDark).lerp(cMid, hFrac / 0.45);
          else col.copy(cMid).lerp(cLight, (hFrac - 0.45) / 0.55);
          col.offsetHSL((rnd() - 0.5) * 0.025, 0, (rnd() - 0.5) * 0.06);

          bucket.push({
            pos: cardPos,
            quat: new THREE.Quaternion().setFromEuler(
              new THREE.Euler((rnd() - 0.5) * 1.1, rnd() * Math.PI * 2, (rnd() - 0.5) * 1.1)
            ),
            scale: cardScale,
            color: col
          });
        }
      });

      const fruitCount = stories.length <= 25 ? 5 : 3;
      const overallCenter = crownCenterAcc.divideScalar(subCrowns.length);
      for (let f = 0; f < fruitCount; f++) {
        const sc = subCrowns[f % subCrowns.length];
        const fa = rnd() * Math.PI * 2;
        const fr = sc.radius * (0.45 + rnd() * 0.35);
        fruits.push({
          pos: new THREE.Vector3(
            sc.center.x + Math.cos(fa) * fr,
            sc.center.y - rnd() * sc.radius * 0.3,
            sc.center.z + Math.sin(fa) * fr
          ),
          scale: (0.14 + rnd() * 0.06) * s,
          color: cFruit
        });
      }

      const hitRadius = Math.max(2.3, (crownMaxY - crownMinY) * 0.52);
      const hitMesh = new THREE.Mesh(
        new THREE.SphereGeometry(hitRadius, 10, 8),
        new THREE.MeshBasicMaterial({ visible: false })
      );
      hitMesh.position.set(overallCenter.x, (pl.y + crownMaxY) * 0.52, overallCenter.z);
      hitMesh.userData = { storyId: st.id };
      group.add(hitMesh);
      hitProxies.push(hitMesh);

      treeMeta.set(st.id, {
        story: st,
        species: spec,
        basePos: new THREE.Vector3(pl.x, pl.y, pl.z),
        focusPos: new THREE.Vector3(overallCenter.x, (pl.y + crownMaxY) * 0.54, overallCenter.z),
        scale: s,
        hitRadius
      });
    });

    /* Merged bark mesh with rich natural wood tones & zero UV banding */
    if (barkBuffers.positions.length > 0) {
      const barkGeo = new THREE.BufferGeometry();
      barkGeo.setAttribute('position', new THREE.Float32BufferAttribute(barkBuffers.positions, 3));
      barkGeo.setAttribute('normal', new THREE.Float32BufferAttribute(barkBuffers.normals, 3));
      barkGeo.setAttribute('uv', new THREE.Float32BufferAttribute(barkBuffers.uvs, 2));
      barkGeo.setIndex(barkBuffers.indices);
      const barkMat = new THREE.MeshStandardMaterial({
        map: textures.bark.map,
        bumpMap: textures.bark.bumpMap,
        bumpScale: 0.12,
        color: 0x5d4030,
        roughness: 1.0,
        metalness: 0.0
      });
      const barkMesh = new THREE.Mesh(barkGeo, barkMat);
      barkMesh.castShadow = true;
      barkMesh.receiveShadow = true;
      group.add(barkMesh);
    }

    const clusterGeo = createFoliageClusterGeo();
    const foliageUniforms = [];
    const dummy = new THREE.Object3D();

    ['blossom', 'broadleaf', 'maple'].forEach((leafType) => {
      const items = foliageBuckets[leafType];
      if (!items.length) return;

      const mat = new THREE.MeshStandardMaterial({
        map: textures.foliage[leafType],
        alphaTest: 0.36,
        side: THREE.DoubleSide,
        roughness: 0.76,
        metalness: 0.0
      });

      const uTimeObj = { value: 0 };
      foliageUniforms.push(uTimeObj);

      mat.onBeforeCompile = (shader) => {
        shader.uniforms.uTime = uTimeObj;
        shader.vertexShader = shader.vertexShader
          .replace('#include <common>', `#include <common>\nuniform float uTime;`)
          .replace(
            '#include <begin_vertex>',
            `#include <begin_vertex>
            #ifdef USE_INSTANCING
              vec3 iPos = vec3(instanceMatrix[3][0], instanceMatrix[3][1], instanceMatrix[3][2]);
              float swayPhase = iPos.x * 0.45 + iPos.z * 0.38 + iPos.y * 0.25;
              float swayAmt = 0.095 * (position.y + 0.55);
              transformed.x += sin(uTime * 1.45 + swayPhase) * swayAmt;
              transformed.z += cos(uTime * 1.15 + swayPhase * 1.3) * swayAmt * 0.75;
            #endif`
          );
      };

      const inst = new THREE.InstancedMesh(clusterGeo, mat, items.length);
      inst.castShadow = true;
      inst.receiveShadow = true;
      for (let i = 0; i < items.length; i++) {
        dummy.position.copy(items[i].pos);
        dummy.quaternion.copy(items[i].quat);
        dummy.scale.setScalar(items[i].scale);
        dummy.updateMatrix();
        inst.setMatrixAt(i, dummy.matrix);
        inst.setColorAt(i, items[i].color);
      }
      inst.instanceMatrix.needsUpdate = true;
      if (inst.instanceColor) inst.instanceColor.needsUpdate = true;
      group.add(inst);
    });

    if (fruits.length > 0) {
      const fruitMesh = new THREE.InstancedMesh(
        new THREE.SphereGeometry(1, 8, 8),
        new THREE.MeshBasicMaterial({ color: 0xffffff }),
        fruits.length
      );
      for (let i = 0; i < fruits.length; i++) {
        dummy.position.copy(fruits[i].pos);
        dummy.quaternion.identity();
        dummy.scale.setScalar(fruits[i].scale);
        dummy.updateMatrix();
        fruitMesh.setMatrixAt(i, dummy.matrix);
        fruitMesh.setColorAt(i, fruits[i].color);
      }
      fruitMesh.instanceMatrix.needsUpdate = true;
      if (fruitMesh.instanceColor) fruitMesh.instanceColor.needsUpdate = true;
      group.add(fruitMesh);
    }

    const ringGeo = new THREE.RingGeometry(1.18, 1.56, 48);
    ringGeo.rotateX(-Math.PI / 2);
    const ringMat = new THREE.MeshBasicMaterial({
      color: 0xffd970,
      transparent: true,
      opacity: 0,
      side: THREE.DoubleSide,
      depthWrite: false,
      blending: THREE.AdditiveBlending
    });
    const hoverRing = new THREE.Mesh(ringGeo, ringMat);
    group.add(hoverRing);

    let highlightId = null;

    function setHighlight(id) {
      highlightId = id;
      if (!id || !treeMeta.has(id)) {
        ringMat.opacity = 0;
        return;
      }
      const meta = treeMeta.get(id);
      hoverRing.position.set(meta.basePos.x, meta.basePos.y + 0.25, meta.basePos.z);
      hoverRing.scale.setScalar(meta.scale * 1.15);
      ringMat.opacity = 0.72;
    }

    function update(t) {
      for (let i = 0; i < foliageUniforms.length; i++) foliageUniforms[i].value = t;
      if (highlightId && treeMeta.has(highlightId)) {
        ringMat.opacity = 0.56 + Math.sin(t * 3.8) * 0.18;
      }
    }

    function dispose() {
      group.traverse((obj) => {
        if (obj.geometry) obj.geometry.dispose();
        if (obj.material) {
          const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
          mats.forEach((m) => m.dispose());
        }
      });
    }

    return { group, hitProxies, treeMeta, setHighlight, update, dispose };
  }

  window.CityTalesTrees = { buildForest };
})();

/* ============================================================
 * CityTales — Application Controller
 *   • WebGL bootstrap with unpkg fallback & graceful error state
 *   • Dynamic sunset lighting, OrbitControls, smooth camera glide
 *   • Click vs orbit drag guard, raycast hover tooltip & highlight
 *   • Unlimited story persistence (localStorage) + public API
 *   • 3-language UI (zh-TW default, zh-CN, en)
 * ============================================================ */
(function () {
  'use strict';

  const STORAGE_LANG = 'citytales.lang';
  const STORAGE_AGE = 'citytales.ageBand';
  const STORAGE_STORIES = 'citytales.stories.v1';

  const $ = (sel, root) => (root || document).querySelector(sel);
  const { I18N, TREE_SPECIES, SPECIES_LIST, DEFAULT_STORIES, DEMO_THEMES } = window.CityTalesData;

  /* ---------------- State ---------------- */
  const state = {
    lang: 'zh-TW',
    ageBand: '3-6',
    stories: [],
    selectedId: null,
    hoveredId: null,
    searchQuery: ''
  };

  /* ---------------- DOM refs ---------------- */
  const canvasWrap = $('#canvasWrap');
  const learnedCountEl = $('#learnedCount');
  const drawerCountEl = $('#drawerCount');
  const forestToggleBtn = $('#forestToggleBtn');
  const forestDrawer = $('#forestDrawer');
  const forestSearch = $('#forestSearch');
  const forestList = $('#forestList');
  const forestEmpty = $('#forestEmpty');
  const storyCard = $('#storyCard');
  const cardSwatch = $('#cardSwatch');
  const cardTitle = $('#cardTitle');
  const cardSpecies = $('#cardSpecies');
  const cardBadge = $('#cardBadge');
  const cardTags = $('#cardTags');
  const cardOpenBook = $('#cardOpenBook');
  const cardDeleteBtn = $('#cardDeleteBtn');
  const storyModal = $('#storyModal');
  const tooltip = $('#tooltip');
  const orbitHint = $('#orbitHint');
  const fallbackEl = $('#webglFallback');

  const t = (key) => (I18N[state.lang] && I18N[state.lang][key]) || I18N['zh-TW'][key] || key;
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

  let lastFocus = null;
  let hintDismissed = false;

  /* ---------------- Helpers ---------------- */
  function escapeHtml(str) {
    return String(str).replace(/[&<>"']/g, (c) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[c]));
  }

  function clamp(v, lo, hi) {
    return Math.min(Math.max(v, lo), hi);
  }

  function loadStories() {
    try {
      const raw = localStorage.getItem(STORAGE_STORIES);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed) && parsed.length > 0) return parsed;
      }
    } catch (err) { /* ignore storage errors */ }
    return DEFAULT_STORIES.map((s) => JSON.parse(JSON.stringify(s)));
  }

  function saveStories() {
    try {
      localStorage.setItem(STORAGE_STORIES, JSON.stringify(state.stories));
    } catch (err) { /* ignore storage errors */ }
  }

  function localizedText(field) {
    if (!field) return '';
    if (typeof field === 'string') return field;
    return field[state.lang] || field['zh-TW'] || field['en'] || field['zh-CN'] || field['pt'] || '';
  }

  function localizedTags(field) {
    if (!field) return [];
    if (Array.isArray(field)) return field;
    return field[state.lang] || field['zh-TW'] || field['en'] || field['zh-CN'] || field['pt'] || [];
  }

  function getSpecies(story) {
    return TREE_SPECIES[story.species] || TREE_SPECIES.bauhinia;
  }

  /* ---------------- Fallback loader for Three.js ---------------- */
  function loadScript(src) {
    return new Promise((resolve, reject) => {
      const s = document.createElement('script');
      s.src = src;
      s.async = true;
      s.onload = resolve;
      s.onerror = reject;
      document.head.appendChild(s);
    });
  }

  async function ensureThree() {
    if (window.THREE && window.THREE.OrbitControls) return true;
    try {
      if (!window.THREE) {
        await loadScript('https://unpkg.com/three@0.147.0/build/three.min.js');
      }
      if (!window.THREE.OrbitControls) {
        await loadScript('https://unpkg.com/three@0.147.0/examples/js/controls/OrbitControls.js');
      }
      return Boolean(window.THREE && window.THREE.OrbitControls);
    } catch (err) {
      return false;
    }
  }

  /* ---------------- 3D Engine State ---------------- */
  let renderer, scene, camera, controls, sunLight, sky, textures;
  let world = null;
  let forest = null;
  let raycaster, pointerNDC;
  let camAnim = null;
  let animFrame = 0;
  let clockStart = performance.now();
  let lastAspectBucket = window.innerWidth >= window.innerHeight ? 'landscape' : 'portrait';

  /* Sun positioned lower behind-right for heroic dramatic sunset sky + glistening path */
  const sunDirVec = { x: 0.54, y: 0.16, z: -0.82 };

  function initScene() {
    const sunDir = new THREE.Vector3(sunDirVec.x, sunDirVec.y, sunDirVec.z).normalize();

    renderer = new THREE.WebGLRenderer({
      antialias: true,
      powerPreference: 'high-performance'
    });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.outputEncoding = THREE.sRGBEncoding;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.14;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    canvasWrap.innerHTML = '';
    canvasWrap.appendChild(renderer.domElement);

    scene = new THREE.Scene();
    scene.fog = new THREE.FogExp2(0x9e3836, 0.0022);

    camera = new THREE.PerspectiveCamera(44, window.innerWidth / window.innerHeight, 0.5, 900);

    controls = new THREE.OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.065;
    controls.enablePan = true;
    controls.maxPolarAngle = Math.PI * 0.468;
    controls.minPolarAngle = 0.22;

    controls.addEventListener('start', () => {
      camAnim = null;
      dismissHint();
    });

    /* Lighting rig tuned for dramatic golden-hour contrast without blown-out highlights */
    const hemi = new THREE.HemisphereLight(0xffb4be, 0x163c42, 0.78);
    scene.add(hemi);

    sunLight = new THREE.DirectionalLight(0xffc77a, 2.05);
    sunLight.castShadow = true;
    sunLight.shadow.mapSize.set(2048, 2048);
    sunLight.shadow.bias = -0.0004;
    sunLight.shadow.normalBias = 0.12;
    scene.add(sunLight);

    /* Subtle cool twilight opposite fill for dramatic silhouette contrast */
    const fillLight = new THREE.DirectionalLight(0x6d9eff, 0.42);
    fillLight.position.set(-40, 26, 45);
    scene.add(fillLight);

    /* Sky dome */
    sky = window.CityTalesWorld.buildSkyDome(sunDir);
    scene.add(sky.mesh);

    /* Procedural textures built once & reused */
    textures = window.CityTalesTextures.createAllTextures();

    raycaster = new THREE.Raycaster();
    pointerNDC = new THREE.Vector2();

    rebuildWorldAndForest(true);
    wirePointerEvents();
    window.addEventListener('resize', onResize);

    clockStart = performance.now();
    animate();
  }

  function updateCameraBoundsAndReset(instant) {
    if (!world) return;
    const r = world.islandField.worldExtent - 10;
    const aspect = window.innerWidth / Math.max(1, window.innerHeight);
    const portraitZoom = aspect < 0.65 ? 1.62 : aspect < 0.95 ? 1.34 : aspect < 1.25 ? 1.16 : 1.0;
    controls.minDistance = Math.max(12, r * 0.34);
    controls.maxDistance = Math.max(110, r * 3.8 * portraitZoom);

    /* Lower heroic camera framing reveals dramatic sunset sky, sun disc & clouds! */
    const dist = Math.max(46, r * 2.18) * portraitZoom;
    const goalPos = new THREE.Vector3(-dist * 0.44, dist * 0.27, dist * 0.88);
    const goalTarget = new THREE.Vector3(0, Math.min(6.4, 3.6 + world.islandField.islandRadius * 0.06), 0);

    if (instant || reduceMotion.matches) {
      camera.position.copy(goalPos);
      controls.target.copy(goalTarget);
      controls.update();
      camAnim = null;
    } else {
      startCamGlide(goalPos, goalTarget);
    }
  }

  function rebuildWorldAndForest(resetCamera) {
    const sunDir = new THREE.Vector3(sunDirVec.x, sunDirVec.y, sunDirVec.z).normalize();

    if (world) {
      scene.remove(world.group);
      world.dispose();
    }
    if (forest) {
      scene.remove(forest.group);
      forest.dispose();
    }

    world = window.CityTalesWorld.createWorld(state.stories.length, sunDir, textures);
    scene.add(world.group);

    forest = window.CityTalesTrees.buildForest(state.stories, world.islandField, textures);
    scene.add(forest.group);

    /* Size shadow camera dynamically so every tree casts crisp shadows at any forest size */
    const shadowHalf = Math.max(28, world.islandField.worldExtent * 0.92);
    sunLight.position.copy(sunDir).multiplyScalar(shadowHalf * 2.2);
    sunLight.shadow.camera.left = -shadowHalf;
    sunLight.shadow.camera.right = shadowHalf;
    sunLight.shadow.camera.top = shadowHalf;
    sunLight.shadow.camera.bottom = -shadowHalf;
    sunLight.shadow.camera.near = 1;
    sunLight.shadow.camera.far = shadowHalf * 6;
    sunLight.shadow.camera.updateProjectionMatrix();

    if (state.selectedId && forest.treeMeta.has(state.selectedId)) {
      forest.setHighlight(state.selectedId);
    } else {
      state.selectedId = null;
      closeCard();
    }

    updateCountersAndDrawer();
    if (resetCamera) updateCameraBoundsAndReset(true);
  }

  function startCamGlide(goalPos, goalTarget) {
    if (reduceMotion.matches) {
      camera.position.copy(goalPos);
      controls.target.copy(goalTarget);
      controls.update();
      return;
    }
    camAnim = {
      startPos: camera.position.clone(),
      goalPos: goalPos.clone(),
      startTarget: controls.target.clone(),
      goalTarget: goalTarget.clone(),
      startTime: performance.now(),
      duration: 850
    };
  }

  function animate() {
    animFrame = requestAnimationFrame(animate);
    const now = performance.now();
    const t = reduceMotion.matches ? 0 : (now - clockStart) * 0.001;

    if (sky) sky.material.uniforms.uTime.value = t;
    if (world) world.update(t);
    if (forest) forest.update(t);

    if (camAnim) {
      const p = clamp((now - camAnim.startTime) / camAnim.duration, 0, 1);
      const ease = 1 - Math.pow(1 - p, 3);
      camera.position.lerpVectors(camAnim.startPos, camAnim.goalPos, ease);
      controls.target.lerpVectors(camAnim.startTarget, camAnim.goalTarget, ease);
      if (p >= 1) camAnim = null;
    }

    controls.update();
    renderer.render(scene, camera);
  }

  function onResize() {
    if (!renderer || !camera) return;
    camera.aspect = window.innerWidth / Math.max(1, window.innerHeight);
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
    const bucket = window.innerWidth >= window.innerHeight ? 'landscape' : 'portrait';
    if (bucket !== lastAspectBucket) {
      lastAspectBucket = bucket;
      if (!state.selectedId) {
        updateCameraBoundsAndReset(true);
      }
    }
  }

  /* ---------------- Raycasting & Click/Drag Guard ---------------- */
  let downX = 0;
  let downY = 0;
  let isDragging = false;

  function pickTree(clientX, clientY) {
    if (!forest || !camera) return null;
    const rect = renderer.domElement.getBoundingClientRect();
    pointerNDC.x = ((clientX - rect.left) / rect.width) * 2 - 1;
    pointerNDC.y = -((clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointerNDC, camera);
    const hits = raycaster.intersectObjects(forest.hitProxies, false);
    if (hits.length > 0) return hits[0].object.userData.storyId || null;
    return null;
  }

  function wirePointerEvents() {
    const dom = renderer.domElement;

    dom.addEventListener('pointerdown', (e) => {
      downX = e.clientX;
      downY = e.clientY;
      isDragging = false;
      canvasWrap.classList.add('is-grabbing');
    });

    dom.addEventListener('pointermove', (e) => {
      if (Math.hypot(e.clientX - downX, e.clientY - downY) > 6) {
        isDragging = true;
      }
      if (e.pointerType === 'touch' || isDragging && e.buttons > 0) {
        hideTip();
        return;
      }
      const id = pickTree(e.clientX, e.clientY);
      state.hoveredId = id;
      canvasWrap.classList.toggle('is-hovering-tree', Boolean(id));
      if (id && forest.treeMeta.has(id)) {
        const meta = forest.treeMeta.get(id);
        forest.setHighlight(id);
        showTip(localizedText(meta.story.title), e.clientX, e.clientY);
      } else {
        forest.setHighlight(state.selectedId);
        hideTip();
      }
    });

    dom.addEventListener('pointerleave', () => {
      state.hoveredId = null;
      canvasWrap.classList.remove('is-hovering-tree');
      if (forest) forest.setHighlight(state.selectedId);
      hideTip();
    });

    dom.addEventListener('pointerup', (e) => {
      canvasWrap.classList.remove('is-grabbing');
      const moved = Math.hypot(e.clientX - downX, e.clientY - downY);
      if (moved > 6) return;
      const id = pickTree(e.clientX, e.clientY);
      if (id) {
        focusStory(id);
      } else {
        closeCard();
      }
    });
  }

  function dismissHint() {
    if (hintDismissed) return;
    hintDismissed = true;
    orbitHint.classList.add('is-hidden');
  }

  /* ---------------- Tooltip ---------------- */
  function showTip(text, x, y) {
    tooltip.textContent = text;
    tooltip.style.left = clamp(x, 86, window.innerWidth - 86) + 'px';
    tooltip.style.top = clamp(y, 76, window.innerHeight - 24) + 'px';
    tooltip.classList.add('is-on');
    tooltip.setAttribute('aria-hidden', 'false');
  }

  function hideTip() {
    tooltip.classList.remove('is-on');
    tooltip.setAttribute('aria-hidden', 'true');
  }

  /* ---------------- Story Card ---------------- */
  function fillCard(story) {
    const spec = getSpecies(story);
    cardSwatch.style.background = `linear-gradient(90deg, ${spec.canopyLight}, ${spec.canopyMid}, ${spec.canopyDark})`;
    cardTitle.textContent = localizedText(story.title);
    cardSpecies.textContent = spec.name[state.lang] || spec.name['zh-TW'];
    const mastered = window.CityTalesReader && window.CityTalesReader.getMastered(story.id, state.ageBand);
    if (mastered && mastered.badge && mastered.badge.title) {
      const bTitle = localizedText(mastered.badge.title);
      cardBadge.textContent = `★ ${bTitle}`;
      cardBadge.hidden = false;
    } else {
      cardBadge.hidden = true;
    }
    const tags = localizedTags(story.tags);
    cardTags.innerHTML = tags.map((tag) => `<li>${escapeHtml(tag)}</li>`).join('');
    const hasBook = Boolean(window.CityTalesBooks && window.CityTalesBooks[story.id]);
    cardOpenBook.hidden = !hasBook;
    cardOpenBook.textContent = t('openBook');
    const cardExportGroup = $('#cardExportGroup');
    if (cardExportGroup) {
      cardExportGroup.hidden = !hasBook;
    }
    if (cardDeleteBtn) {
      const canDel = Boolean(story.custom && window.CityTalesStudio && window.CityTalesStudio.isOnline());
      cardDeleteBtn.hidden = !canDel;
      cardDeleteBtn.textContent = t('studioDeleteCustom');
    }
  }

  function openCard(story) {
    state.selectedId = story.id;
    fillCard(story);
    storyCard.hidden = false;
    storyCard.style.animation = 'none';
    void storyCard.offsetWidth;
    storyCard.style.animation = '';
    if (forest) forest.setHighlight(story.id);
    highlightDrawerItem();
    hideTip();
  }

  function closeCard(resetCamera) {
    storyCard.hidden = true;
    state.selectedId = null;
    if (forest) forest.setHighlight(state.hoveredId);
    highlightDrawerItem();
    if (resetCamera) updateCameraBoundsAndReset(false);
  }

  function focusStory(id) {
    const story = state.stories.find((s) => s.id === id);
    if (!story) return false;
    openCard(story);
    if (forest && forest.treeMeta.has(id) && camera && controls) {
      const meta = forest.treeMeta.get(id);
      const offsetDir = camera.position.clone().sub(controls.target);
      offsetDir.y = 0;
      if (offsetDir.lengthSq() < 0.01) offsetDir.set(-0.4, 0, 1);
      offsetDir.normalize();
      const sideRight = new THREE.Vector3().crossVectors(new THREE.Vector3(0, 1, 0), offsetDir).normalize();
      const dist = Math.max(18, meta.hitRadius * 5.6);
      /* Nudge look target slightly right on desktop/landscape so Story Card never overlaps the tree */
      const lookShift = (window.innerWidth > 720 && window.innerHeight > 540)
        ? sideRight.multiplyScalar(dist * 0.16)
        : new THREE.Vector3();
      const targetPt = meta.focusPos.clone().add(lookShift);
      const goalPos = targetPt.clone()
        .addScaledVector(offsetDir, dist)
        .add(new THREE.Vector3(0, dist * 0.24, 0));
      startCamGlide(goalPos, targetPt);
    }
    dismissHint();
    return true;
  }

  /* ---------------- Forest Drawer ---------------- */
  function highlightDrawerItem() {
    forestList.querySelectorAll('.forest-item').forEach((btn) => {
      btn.classList.toggle('is-selected', btn.dataset.id === state.selectedId);
    });
  }

  function updateCountersAndDrawer() {
    const countStr = String(state.stories.length);
    learnedCountEl.textContent = countStr;
    drawerCountEl.textContent = countStr;

    const q = state.searchQuery.trim().toLowerCase();
    const filtered = state.stories.filter((s) => {
      if (!q) return true;
      const all = [
        localizedText(s.title),
        s.title && s.title['zh-TW'],
        s.title && s.title['zh-CN'],
        s.title && s.title.en,
        s.title && s.title.pt
      ].filter(Boolean).join(' ').toLowerCase();
      return all.includes(q);
    });

    if (filtered.length === 0) {
      forestList.innerHTML = '';
      forestEmpty.hidden = false;
      return;
    }

    forestEmpty.hidden = true;
    forestList.innerHTML = filtered.map((s) => {
      const spec = getSpecies(s);
      const active = s.id === state.selectedId ? ' is-selected' : '';
      const mastered = window.CityTalesReader && window.CityTalesReader.getMastered(s.id, state.ageBand);
      const star = mastered ? `<span class="forest-item-badge" aria-label="${escapeHtml(t('mastered'))}">★</span>` : '';
      return `<li>
        <button class="forest-item${active}" type="button" data-id="${escapeHtml(s.id)}">
          <span class="forest-dot" style="background:${spec.canopyMid};color:${spec.canopyLight}"></span>
          <span class="forest-item-title">${escapeHtml(localizedText(s.title))}</span>
          ${star}
        </button>
      </li>`;
    }).join('');

    forestList.querySelectorAll('.forest-item').forEach((btn) => {
      btn.addEventListener('click', () => {
        focusStory(btn.dataset.id);
        if (window.innerWidth <= 720) toggleDrawer(false);
      });
    });
  }

  function toggleDrawer(force) {
    const open = typeof force === 'boolean' ? force : forestDrawer.hidden;
    forestDrawer.hidden = !open;
    forestToggleBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    if (open) {
      updateCountersAndDrawer();
    }
  }

  /* ---------------- New Story Modal ---------------- */
  function openModal() {
    lastFocus = document.activeElement;
    storyModal.hidden = false;
    hideTip();
    if (window.CityTalesStudio && typeof window.CityTalesStudio.onOpen === 'function') {
      window.CityTalesStudio.onOpen();
    }
    $('#modalClose').focus();
  }

  function closeModal() {
    if (storyModal.hidden) return;
    storyModal.hidden = true;
    if (lastFocus && typeof lastFocus.focus === 'function') lastFocus.focus();
    lastFocus = null;
  }

  /* ---------------- i18n ---------------- */
  function setLang(lang) {
    if (!I18N[lang]) lang = 'zh-TW';
    state.lang = lang;
    const dict = I18N[lang];
    try { localStorage.setItem(STORAGE_LANG, lang); } catch (err) { /* ignore */ }

    document.documentElement.lang = dict.htmlLang;
    document.title = dict.docTitle;
    canvasWrap.setAttribute('aria-label', dict.sceneLabel);

    document.querySelectorAll('[data-i18n]').forEach((el) => {
      const k = el.dataset.i18n;
      if (dict[k] != null) el.textContent = dict[k];
    });
    document.querySelectorAll('[data-i18n-aria]').forEach((el) => {
      const k = el.dataset.i18nAria;
      if (dict[k] != null) el.setAttribute('aria-label', dict[k]);
    });
    document.querySelectorAll('[data-i18n-placeholder]').forEach((el) => {
      const k = el.dataset.i18nPlaceholder;
      if (dict[k] != null) el.setAttribute('placeholder', dict[k]);
    });
    $('#resetViewBtn').setAttribute('title', dict.resetView);

    document.querySelectorAll('.lang-btn').forEach((btn) => {
      const on = btn.dataset.lang === lang;
      btn.classList.toggle('is-active', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    });

    if (state.selectedId && !storyCard.hidden) {
      const st = state.stories.find((s) => s.id === state.selectedId);
      if (st) fillCard(st);
    }
    updateCountersAndDrawer();
    if (window.CityTalesReader && window.CityTalesReader.isOpen()) {
      window.CityTalesReader.refresh();
    }
    if (window.CityTalesBGM && typeof window.CityTalesBGM.syncButtons === 'function') {
      window.CityTalesBGM.syncButtons();
    }
    if (window.CityTalesStudio && typeof window.CityTalesStudio.onLangChange === 'function') {
      window.CityTalesStudio.onLangChange();
    }
    hideTip();
  }

  function setAgeBand(band, fromReader) {
    const next = band === '7-10' ? '7-10' : '3-6';
    state.ageBand = next;
    try { localStorage.setItem(STORAGE_AGE, next); } catch (err) { /* ignore */ }

    document.querySelectorAll('.age-btn').forEach((btn) => {
      const on = btn.dataset.age === next;
      btn.classList.toggle('is-active', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    });

    if (state.selectedId && !storyCard.hidden) {
      const st = state.stories.find((s) => s.id === state.selectedId);
      if (st) fillCard(st);
    }
    updateCountersAndDrawer();
    if (window.CityTalesReader && window.CityTalesReader.isOpen() && !fromReader) {
      window.CityTalesReader.onAgeBandChanged(next);
    }
  }

  /* ---------------- Unlimited Extensibility API ---------------- */
  function addStory(storyObj, opts) {
    if (!storyObj || !storyObj.title) return null;
    const id = storyObj.id || `story-${Date.now()}-${Math.floor(Math.random() * 9999)}`;
    const species = TREE_SPECIES[storyObj.species]
      ? storyObj.species
      : SPECIES_LIST[state.stories.length % SPECIES_LIST.length];
    const clean = {
      id,
      species,
      title: typeof storyObj.title === 'string'
        ? { 'zh-TW': storyObj.title, 'zh-CN': storyObj.title, 'en': storyObj.title, 'pt': storyObj.title }
        : storyObj.title,
      tags: storyObj.tags || { 'zh-TW': ['故事'], 'zh-CN': ['故事'], 'en': ['Story'], 'pt': ['História'] },
      custom: Boolean(storyObj.custom)
    };
    const existingIdx = state.stories.findIndex((s) => s.id === id);
    if (existingIdx >= 0) {
      state.stories[existingIdx] = clean;
    } else {
      state.stories.push(clean);
    }
    saveStories();
    if (!(opts && opts.skipRebuild)) {
      rebuildWorldAndForest(false);
    }
    return clean;
  }

  function syncServerCustomStories(serverStories) {
    const keepNonCustom = state.stories.filter((s) => !s.custom);
    const seen = new Set(keepNonCustom.map((s) => s.id));
    const next = keepNonCustom.slice();
    (serverStories || []).forEach((st) => {
      if (!st || !st.id || seen.has(st.id)) return;
      seen.add(st.id);
      next.push({
        id: st.id,
        species: TREE_SPECIES[st.species] ? st.species : SPECIES_LIST[next.length % SPECIES_LIST.length],
        title: st.title,
        tags: st.tags || { 'zh-TW': ['自創'], 'zh-CN': ['自创'], 'en': ['Custom'], 'pt': ['Criado'] },
        custom: true
      });
    });
    const changed = JSON.stringify(state.stories) !== JSON.stringify(next);
    state.stories = next;
    saveStories();
    if (changed) {
      rebuildWorldAndForest(false);
    } else {
      updateCountersAndDrawer();
    }
  }

  function removeStory(id) {
    const prev = state.stories.length;
    state.stories = state.stories.filter((s) => s.id !== id);
    if (state.stories.length === prev) return false;
    saveStories();
    rebuildWorldAndForest(false);
    return true;
  }

  function seedDemoTrees(totalCount) {
    const target = Math.max(1, Math.floor(Number(totalCount) || 20));
    const list = DEFAULT_STORIES.map((s) => JSON.parse(JSON.stringify(s)));
    for (let i = list.length; i < target; i++) {
      const th = DEMO_THEMES[(i - list.length) % DEMO_THEMES.length];
      const round = Math.floor((i - list.length) / DEMO_THEMES.length);
      const suffix = round > 0 ? ` ${round + 1}` : '';
      list.push({
        id: `demo-${i + 1}`,
        species: SPECIES_LIST[i % SPECIES_LIST.length],
        title: {
          'zh-TW': `${th.tw}${suffix}`,
          'zh-CN': `${th.cn}${suffix}`,
          'en': `${th.en}${suffix}`
        },
        tags: {
          'zh-TW': th.tagsTw,
          'zh-CN': th.tagsCn,
          'en': th.tagsEn
        }
      });
    }
    state.stories = list.slice(0, target);
    saveStories();
    rebuildWorldAndForest(true);
    return state.stories.length;
  }

  function resetDemo() {
    state.stories = DEFAULT_STORIES.map((s) => JSON.parse(JSON.stringify(s)));
    saveStories();
    rebuildWorldAndForest(true);
    return state.stories.length;
  }

  window.CityTales = {
    getStories: () => state.stories.slice(),
    addStory,
    removeStory,
    seedDemoTrees,
    resetDemo,
    focusStory,
    openBook: (id) => (window.CityTalesReader ? window.CityTalesReader.open(id) : false),
    resetView: () => updateCameraBoundsAndReset(false),
    setLang,
    getLang: () => state.lang,
    setAgeBand,
    getAgeBand: () => state.ageBand,
    openModal,
    closeModal
  };

  /* ---------------- UI Event Wiring ---------------- */
  function wireUI() {
    document.querySelectorAll('.lang-btn').forEach((btn) => {
      btn.addEventListener('click', () => setLang(btn.dataset.lang));
    });
    document.querySelectorAll('#app .hud-top-controls .age-btn').forEach((btn) => {
      btn.addEventListener('click', () => setAgeBand(btn.dataset.age, false));
    });

    $('#newStoryBtn').addEventListener('click', openModal);
    $('#modalClose').addEventListener('click', closeModal);
    $('#modalBack').addEventListener('click', closeModal);
    storyModal.addEventListener('click', (e) => {
      if (e.target === storyModal) closeModal();
    });

    $('#cardClose').addEventListener('click', () => closeCard(true));
    cardOpenBook.addEventListener('click', () => {
      if (state.selectedId && window.CityTalesReader) {
        window.CityTalesReader.open(state.selectedId);
      }
    });
    [
      ['#cardExportBundle', 'bundle'],
      ['#cardExportEpub', 'epub'],
      ['#cardExportHtml5', 'html5']
    ].forEach(([sel, fmt]) => {
      const btn = $(sel);
      if (!btn) return;
      btn.addEventListener('click', () => {
        if (!state.selectedId || !window.CityTalesStudio) return;
        window.CityTalesStudio.exportStoryPackage(state.selectedId, fmt, state.lang, state.ageBand, btn);
      });
    });
    if (cardDeleteBtn) {
      cardDeleteBtn.addEventListener('click', async () => {
        const targetId = state.selectedId;
        if (!targetId || !window.CityTalesStudio) return;
        if (!window.confirm(t('studioDeleteConfirm'))) return;
        const ok = await window.CityTalesStudio.deleteCustomStory(targetId);
        if (ok) {
          closeCard(true);
          removeStory(targetId);
        }
      });
    }

    forestToggleBtn.addEventListener('click', () => toggleDrawer());
    $('#drawerClose').addEventListener('click', () => toggleDrawer(false));
    forestSearch.addEventListener('input', (e) => {
      state.searchQuery = e.target.value;
      updateCountersAndDrawer();
    });

    $('#resetViewBtn').addEventListener('click', () => {
      updateCameraBoundsAndReset(false);
    });

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' || e.key === 'Esc') {
        if (window.CityTalesReader && window.CityTalesReader.isOpen()) return;
        if (!storyModal.hidden) closeModal();
        else if (!forestDrawer.hidden) toggleDrawer(false);
        else if (!storyCard.hidden) closeCard(true);
      }
    });
  }

  /* ---------------- Bootstrap ---------------- */
  function buildDemoList(totalCount) {
    const target = Math.max(1, Math.floor(Number(totalCount) || 20));
    const list = DEFAULT_STORIES.map((s) => JSON.parse(JSON.stringify(s)));
    for (let i = list.length; i < target; i++) {
      const th = DEMO_THEMES[(i - list.length) % DEMO_THEMES.length];
      const round = Math.floor((i - list.length) / DEMO_THEMES.length);
      const suffix = round > 0 ? ` ${round + 1}` : '';
      list.push({
        id: `demo-${i + 1}`,
        species: SPECIES_LIST[i % SPECIES_LIST.length],
        title: { 'zh-TW': `${th.tw}${suffix}`, 'zh-CN': `${th.cn}${suffix}`, 'en': `${th.en}${suffix}` },
        tags: { 'zh-TW': th.tagsTw, 'zh-CN': th.tagsCn, 'en': th.tagsEn }
      });
    }
    return list.slice(0, target);
  }

  async function boot() {
    const params = new URLSearchParams(window.location.search);
    const demoCount = parseInt(params.get('demo') || '0', 10);
    state.stories = demoCount > 0 ? buildDemoList(demoCount) : loadStories();
    if (window.CityTalesReader) {
      window.CityTalesReader.init({
        getLang: () => state.lang,
        getAgeBand: () => state.ageBand,
        onLangChange: (lang) => setLang(lang),
        onAgeBandChange: (band) => setAgeBand(band, true),
        onMasteredChange: (storyId) => {
          updateCountersAndDrawer();
          if (state.selectedId === storyId && !storyCard.hidden) {
            const st = state.stories.find((s) => s.id === storyId);
            if (st) fillCard(st);
          }
        },
        onBackToIsland: () => closeCard(true)
      });
    }
    wireUI();

    let savedLang = null;
    try { savedLang = localStorage.getItem(STORAGE_LANG); } catch (err) { /* ignore */ }
    setLang(I18N[savedLang] ? savedLang : 'zh-TW');
    let savedAge = null;
    try { savedAge = localStorage.getItem(STORAGE_AGE); } catch (err) { /* ignore */ }
    setAgeBand(savedAge === '7-10' ? '7-10' : '3-6', true);
    if (window.CityTalesBGM && typeof window.CityTalesBGM.init === 'function') {
      window.CityTalesBGM.init({
        audioEl: $('#bgmAudioEl'),
        getTitle: () => t('bgmToggle')
      });
    }

    const ok = await ensureThree();
    if (!ok) {
      fallbackEl.hidden = false;
      return;
    }
    try {
      initScene();
    } catch (err) {
      console.error('CityTales WebGL init failed:', err);
      fallbackEl.hidden = false;
    }

    if (window.CityTalesStudio && typeof window.CityTalesStudio.init === 'function') {
      window.CityTalesStudio.init({
        getLang: () => state.lang,
        getAgeBand: () => state.ageBand,
        onStoriesSynced: (serverStories) => {
          syncServerCustomStories(serverStories);
        },
        onStoryCreated: (story) => {
          addStory(story);
          focusStory(story.id);
        },
        onOpenBook: (id) => {
          if (window.CityTalesReader) window.CityTalesReader.open(id);
        },
        onCloseModal: () => closeModal()
      });
    }
  }

  boot();
})();

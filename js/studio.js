/* ============================================================
 * CityTales — Live 4-MCP Multi-Agent Creation Studio
 *   • Connects `+ 新故事` modal to local orchestrator API
 *   • Streams 4-stage pipeline progress (`story` -> `pre-illustration`
 *     -> `illustration` -> `voice`) via background job polling
 *   • Persists custom stories & sprouts trees live on the 3D isle
 *   • Clean static/file:// fallback with zero console error noise
 * ============================================================ */
(function () {
  'use strict';

  const $ = (sel, root) => (root || document).querySelector(sel);
  const SUGGESTIONS = [
    { 'zh-TW': '天星小輪', 'zh-CN': '天星小轮', en: 'Star Ferry', pt: 'Star Ferry' },
    { 'zh-TW': '大坑舞火龍', 'zh-CN': '大坑舞火龙', en: 'Tai Hang Fire Dragon', pt: 'Dragão de Fogo' },
    { 'zh-TW': '澳門大三巴', 'zh-CN': '澳门大三巴', en: "Ruins of St. Paul's", pt: 'Ruínas de S. Paulo' },
    { 'zh-TW': '茶餐廳奶茶', 'zh-CN': '茶餐厅奶茶', en: 'HK Milk Tea', pt: 'Chá com Leite de HK' }
  ];
  const STAGE_ORDER = ['story', 'pre_illustration', 'illustration', 'voice'];

  let _getLang = () => 'zh-TW';
  let _onStoryCreated = null;
  let _onStoriesSynced = null;
  let _onOpenBook = null;
  let _onCloseModal = null;

  const state = {
    online: false,
    ageBand: 'both',
    species: 'auto',
    activeJobId: null,
    pollTimer: null,
    lastCreatedBookId: null,
    lastCreatedTitle: null,
    draftStories: null,
    draftCompliances: null,
    draftAgeBands: [],
    draftAgeBand: '3-6',
    draftLang: 'zh-TW',
    editingPageNo: null,
    draftTurn: 0,
    draftBusy: false,
    selectedPageNo: 1,
    lastRevisedPageNo: null
  };

  let els = {};

  function t(key) {
    const lang = _getLang();
    const dict = (window.CityTalesData && window.CityTalesData.I18N[lang]) || {};
    const fb = (window.CityTalesData && window.CityTalesData.I18N['zh-TW']) || {};
    return dict[key] || fb[key] || key;
  }

  function pick(obj) {
    if (!obj) return '';
    if (typeof obj === 'string') return obj;
    const lang = _getLang();
    return obj[lang] || obj['zh-TW'] || obj.en || obj['zh-CN'] || obj.pt || '';
  }

  function cacheDom() {
    els = {
      modal: $('#storyModal'),
      modalCard: $('.studio-modal-card'),
      offlineBox: $('#studioOfflineBox'),
      retryBtn: $('#studioRetryBtn'),
      formView: $('#studioFormView'),
      themeInput: $('#studioThemeInput'),
      chips: $('#studioSuggestionChips'),
      ageGroup: $('#studioAgeGroup'),
      speciesGrid: $('#studioSpeciesGrid'),
      formError: $('#studioFormError'),
      outlineBtn: $('#studioOutlineBtn'),
      submitBtn: $('#studioSubmitBtn'),
      draftView: $('#studioDraftView'),
      draftTitle: $('#studioDraftTitle'),
      draftTurnBadge: $('#studioDraftTurnBadge'),
      draftSafetyBadge: $('#studioDraftSafetyBadge'),
      draftAgeSwitch: $('#studioDraftAgeSwitch'),
      draftLangSwitch: $('#studioDraftLangSwitch'),
      draftPages: $('#studioDraftPages'),
      reviseChips: $('#studioReviseChips'),
      revisePageSelect: $('#studioRevisePageSelect'),
      reviseInput: $('#studioReviseInput'),
      reviseBtn: $('#studioReviseBtn'),
      draftNotice: $('#studioDraftNotice'),
      draftError: $('#studioDraftError'),
      draftBackBtn: $('#studioDraftBackBtn'),
      confirmDraftBtn: $('#studioConfirmDraftBtn'),
      progressView: $('#studioProgressView'),
      progressTheme: $('#studioProgressTheme'),
      progressPct: $('#studioProgressPct'),
      progressFill: $('#studioProgressFill'),
      stagesList: $('#studioStagesList'),
      progressError: $('#studioProgressError'),
      progressFailActions: $('#studioProgressFailActions'),
      backToFormBtn: $('#studioBackToFormBtn'),
      successView: $('#studioSuccessView'),
      successBookTitle: $('#studioSuccessBookTitle'),
      openNewBtn: $('#studioOpenNewBtn'),
      exportNewBtn: $('#studioExportNewBtn'),
      createAnotherBtn: $('#studioCreateAnotherBtn'),
      doneCloseBtn: $('#studioDoneCloseBtn')
    };
  }

  function renderSuggestions() {
    if (!els.chips) return;
    els.chips.innerHTML = SUGGESTIONS.map((item) => {
      const label = pick(item);
      return `<button class="studio-chip" type="button" data-theme="${label.replace(/"/g, '&quot;')}">${label}</button>`;
    }).join('');
    els.chips.querySelectorAll('.studio-chip').forEach((btn) => {
      btn.addEventListener('click', () => {
        if (els.themeInput) {
          els.themeInput.value = btn.dataset.theme || '';
          els.themeInput.focus();
        }
        hideFormError();
      });
    });
  }

  function renderSpeciesGrid() {
    if (!els.speciesGrid || !window.CityTalesData) return;
    const { TREE_SPECIES, SPECIES_LIST } = window.CityTalesData;
    const lang = _getLang();
    const autoBtn = `<button class="studio-species-btn${state.species === 'auto' ? ' is-active' : ''}" type="button" data-species="auto">
      <span class="studio-species-dot is-auto"></span>
      <span>${t('studioSpeciesAuto')}</span>
    </button>`;
    const items = SPECIES_LIST.map((id) => {
      const sp = TREE_SPECIES[id];
      const name = (sp.name && (sp.name[lang] || sp.name['zh-TW'])) || id;
      const active = state.species === id ? ' is-active' : '';
      return `<button class="studio-species-btn${active}" type="button" data-species="${id}">
        <span class="studio-species-dot" style="background:${sp.canopyMid};color:${sp.canopyLight}"></span>
        <span>${name}</span>
      </button>`;
    }).join('');
    els.speciesGrid.innerHTML = autoBtn + items;
    els.speciesGrid.querySelectorAll('.studio-species-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.species = btn.dataset.species || 'auto';
        els.speciesGrid.querySelectorAll('.studio-species-btn').forEach((b) => {
          b.classList.toggle('is-active', b.dataset.species === state.species);
        });
      });
    });
  }

  function syncAgeUI() {
    if (!els.ageGroup) return;
    els.ageGroup.querySelectorAll('.studio-seg-btn').forEach((btn) => {
      btn.classList.toggle('is-active', btn.dataset.ageOpt === state.ageBand);
    });
  }

  function syncConnUI() {
    if (els.offlineBox) {
      els.offlineBox.hidden = state.online;
    }
    const busy = Boolean(state.activeJobId) || state.draftBusy;
    if (els.submitBtn) {
      els.submitBtn.disabled = !state.online || busy;
    }
    if (els.outlineBtn) {
      els.outlineBtn.disabled = !state.online || busy;
    }
    if (els.reviseBtn) {
      els.reviseBtn.disabled = !state.online || busy;
    }
    if (els.confirmDraftBtn) {
      els.confirmDraftBtn.disabled = !state.online || busy;
    }
  }

  function showView(view) {
    if (!els.formView || !els.progressView || !els.successView) return;
    els.formView.hidden = view !== 'form';
    if (els.draftView) els.draftView.hidden = view !== 'draft';
    els.progressView.hidden = view !== 'progress';
    els.successView.hidden = view !== 'success';
    if (els.modalCard) {
      els.modalCard.classList.toggle('is-wide', view === 'draft');
    }
  }

  function escapeHtml(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function showDraftNotice(msg) {
    if (!els.draftNotice) return;
    els.draftNotice.textContent = msg;
    els.draftNotice.hidden = false;
  }

  function hideDraftNotice() {
    if (!els.draftNotice) return;
    els.draftNotice.hidden = true;
    els.draftNotice.textContent = '';
  }

  function showDraftError(msg) {
    if (!els.draftError) return;
    els.draftError.textContent = msg;
    els.draftError.hidden = false;
  }

  function hideDraftError() {
    if (!els.draftError) return;
    els.draftError.hidden = true;
    els.draftError.textContent = '';
  }

  function activeDraftStory() {
    if (!state.draftStories) return null;
    return state.draftStories[state.draftAgeBand] || state.draftStories[state.draftAgeBands[0]] || null;
  }

  function activeDraftCompliance() {
    if (!state.draftCompliances) return null;
    return state.draftCompliances[state.draftAgeBand] || null;
  }

  function pickDraft(obj) {
    if (!obj) return '';
    if (typeof obj === 'string') return obj;
    const lang = state.draftLang || _getLang();
    return obj[lang] || obj['zh-TW'] || obj.en || obj['zh-CN'] || obj.pt || '';
  }

  function resetDraftState() {
    state.draftStories = null;
    state.draftCompliances = null;
    state.draftAgeBands = [];
    state.draftAgeBand = '3-6';
    state.draftLang = _getLang();
    state.editingPageNo = null;
    state.draftTurn = 0;
    state.draftBusy = false;
    state.selectedPageNo = 1;
    state.lastRevisedPageNo = null;
    hideDraftNotice();
    hideDraftError();
    if (els.reviseInput) els.reviseInput.value = '';
  }

  function renderReviseChips() {
    if (!els.reviseChips) return;
    const keys = ['studioReviseQuick1', 'studioReviseQuick2', 'studioReviseQuick3'];
    els.reviseChips.innerHTML = keys.map((k) => {
      const label = t(k);
      return `<button class="studio-chip" type="button" data-revise-hint="${escapeHtml(label)}">${escapeHtml(label)}</button>`;
    }).join('');
    els.reviseChips.querySelectorAll('.studio-chip').forEach((btn) => {
      btn.addEventListener('click', () => {
        if (els.reviseInput) {
          els.reviseInput.value = btn.dataset.reviseHint || '';
          els.reviseInput.focus();
        }
        hideDraftError();
      });
    });
  }

  function highlightSelectedPageCard() {
    if (!els.draftPages) return;
    els.draftPages.querySelectorAll('.studio-draft-card').forEach((card) => {
      const pno = Number(card.dataset.pageNo || 0);
      card.classList.toggle('is-selected', pno === state.selectedPageNo);
    });
  }

  function renderDraftView() {
    const story = activeDraftStory();
    if (!story || !els.draftView) return;

    const pages = Array.isArray(story.pages) ? story.pages : [];
    const comp = activeDraftCompliance();
    if (els.draftTitle) {
      els.draftTitle.textContent = pickDraft(story.title) || story.theme || '';
    }
    if (els.draftTurnBadge) {
      els.draftTurnBadge.textContent = t('studioDraftKicker').replace('{n}', String(Math.max(1, state.draftTurn)));
    }
    if (els.draftSafetyBadge) {
      const safeOk = !(comp && comp.passed === false);
      els.draftSafetyBadge.textContent = safeOk ? `✓ ${t('studioDraftSafeOk')}` : `! ${t('studioDraftSafeWarn')}`;
      els.draftSafetyBadge.classList.toggle('is-safe', safeOk);
      els.draftSafetyBadge.classList.toggle('is-warn', !safeOk);
    }

    if (els.draftAgeSwitch) {
      els.draftAgeSwitch.hidden = state.draftAgeBands.length < 2;
      els.draftAgeSwitch.querySelectorAll('[data-draft-age]').forEach((btn) => {
        btn.classList.toggle('is-active', btn.dataset.draftAge === state.draftAgeBand);
      });
    }
    if (els.draftLangSwitch) {
      els.draftLangSwitch.querySelectorAll('[data-draft-lang]').forEach((btn) => {
        btn.classList.toggle('is-active', btn.dataset.draftLang === state.draftLang);
      });
    }

    if (els.revisePageSelect) {
      els.revisePageSelect.innerHTML = pages.map((p, idx) => {
        const pno = Number(p.page_no || idx + 1);
        const label = t('studioDraftPageLabel').replace('{n}', String(pno));
        const sel = pno === state.selectedPageNo ? ' selected' : '';
        return `<option value="${pno}"${sel}>${escapeHtml(label)}</option>`;
      }).join('');
    }

    if (els.draftPages) {
      els.draftPages.innerHTML = pages.map((p, idx) => {
        const pno = Number(p.page_no || idx + 1);
        const pageLabel = t('studioDraftPageLabel').replace('{n}', String(pno));
        const branchTag = p.branch_id
          ? `<span class="studio-draft-branch">${escapeHtml(p.branch_id === 'B' ? t('branchTagB') : t('branchTagA'))}</span>`
          : (p.choice ? `<span class="studio-draft-branch is-choice">${escapeHtml(t('choosePath'))}</span>` : '');
        const fullTxt = pickDraft(p.full_text);
        const imgTxt = pickDraft(p.image_text);
        const isEditing = state.editingPageNo === pno;
        const cls = [
          'studio-draft-card',
          pno === state.selectedPageNo ? 'is-selected' : '',
          pno === state.lastRevisedPageNo ? 'is-updated' : '',
          isEditing ? 'is-editing' : ''
        ].filter(Boolean).join(' ');

        if (isEditing) {
          return `<article class="${cls}" role="listitem" data-page-no="${pno}">
            <div class="studio-draft-card-head">
              <div class="studio-draft-card-meta">
                <strong>${escapeHtml(pageLabel)}</strong>
                ${branchTag}
                <span class="studio-draft-editing-tag">${escapeHtml(state.draftAgeBand)} · ${escapeHtml(state.draftLang)}</span>
              </div>
            </div>
            <div class="studio-manual-editor">
              <label class="studio-manual-label">${escapeHtml(t('studioDraftFullLabel'))}</label>
              <textarea class="studio-draft-textarea" rows="3" data-manual-full="${pno}">${escapeHtml(fullTxt)}</textarea>
              <label class="studio-manual-label">${escapeHtml(t('studioDraftCaptionLabel'))}</label>
              <input class="studio-input studio-draft-caption-input" type="text" data-manual-caption="${pno}" value="${escapeHtml(imgTxt)}" />
              <div class="studio-manual-actions">
                <button class="studio-draft-revise-btn" type="button" data-cancel-edit="${pno}">${escapeHtml(t('studioDraftCancelEdit'))}</button>
                <button class="studio-draft-save-btn" type="button" data-save-manual="${pno}">${escapeHtml(t('studioDraftSaveManual'))}</button>
              </div>
            </div>
          </article>`;
        }

        return `<article class="${cls}" role="listitem" data-page-no="${pno}">
          <div class="studio-draft-card-head">
            <div class="studio-draft-card-meta">
              <strong>${escapeHtml(pageLabel)}</strong>
              ${branchTag}
            </div>
            <div class="studio-draft-card-actions">
              <button class="studio-draft-revise-btn is-manual" type="button" data-edit-page="${pno}">${escapeHtml(t('studioDraftEditManual'))}</button>
              <button class="studio-draft-revise-btn" type="button" data-pick-page="${pno}">${escapeHtml(t('studioDraftAiRevise'))}</button>
            </div>
          </div>
          <p class="studio-draft-full">${escapeHtml(fullTxt)}</p>
          ${imgTxt ? `<p class="studio-draft-caption"><span>${escapeHtml(t('studioDraftCaptionPrefix'))}</span>${escapeHtml(imgTxt)}</p>` : ''}
        </article>`;
      }).join('');

      els.draftPages.querySelectorAll('[data-edit-page]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const pno = Number(btn.dataset.editPage || 1);
          state.selectedPageNo = pno;
          state.editingPageNo = pno;
          hideDraftError();
          hideDraftNotice();
          renderDraftView();
          const ta = els.draftPages.querySelector(`[data-manual-full="${pno}"]`);
          if (ta) ta.focus();
        });
      });

      els.draftPages.querySelectorAll('[data-cancel-edit]').forEach((btn) => {
        btn.addEventListener('click', () => {
          state.editingPageNo = null;
          hideDraftError();
          renderDraftView();
        });
      });

      els.draftPages.querySelectorAll('[data-save-manual]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const pno = Number(btn.dataset.saveManual || 1);
          const ta = els.draftPages.querySelector(`[data-manual-full="${pno}"]`);
          const cap = els.draftPages.querySelector(`[data-manual-caption="${pno}"]`);
          saveManualPageEdit(pno, ta ? ta.value : '', cap ? cap.value : '');
        });
      });

      els.draftPages.querySelectorAll('[data-pick-page]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const pno = Number(btn.dataset.pickPage || 1);
          state.selectedPageNo = pno;
          state.editingPageNo = null;
          if (els.revisePageSelect) els.revisePageSelect.value = String(pno);
          highlightSelectedPageCard();
          hideDraftError();
          if (els.reviseInput) els.reviseInput.focus();
        });
      });
    }

    renderReviseChips();
    syncConnUI();
  }

  async function saveManualPageEdit(pageNo, newFullText, newImageText) {
    const story = activeDraftStory();
    if (!story) return;
    const cleanFull = String(newFullText || '').trim();
    const cleanCap = String(newImageText || '').trim();
    if (!cleanFull) {
      showDraftError(t('studioDraftManualEmpty'));
      return;
    }

    const pages = Array.isArray(story.pages) ? story.pages : [];
    const target = pages.find((p, idx) => Number(p.page_no || idx + 1) === pageNo);
    if (!target) return;

    const lang = state.draftLang || _getLang();
    if (!target.full_text || typeof target.full_text !== 'object') {
      target.full_text = {};
    }
    if (!target.image_text || typeof target.image_text !== 'object') {
      target.image_text = {};
    }
    target.full_text[lang] = cleanFull;
    target.image_text[lang] = cleanCap;

    if (story.whole_story && typeof story.whole_story === 'object') {
      story.whole_story[lang] = pages.map((p) => (p.full_text && p.full_text[lang]) || '').filter(Boolean).join('\n\n');
    }
    if (story.image_texts && typeof story.image_texts === 'object' && Array.isArray(story.image_texts[lang])) {
      const idx = pages.indexOf(target);
      if (idx >= 0 && idx < story.image_texts[lang].length) {
        story.image_texts[lang][idx] = cleanCap;
      }
    }

    state.editingPageNo = null;
    state.draftTurn += 1;
    state.selectedPageNo = pageNo;
    state.lastRevisedPageNo = pageNo;
    hideDraftError();

    // Instant zero-API-cost Stage-1 safety re-validation
    try {
      const res = await fetch('/api/stories/draft/validate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ story })
      });
      if (res.ok) {
        const data = await res.json();
        if (data && data.ok && data.stage1_compliance) {
          state.draftCompliances = state.draftCompliances || {};
          state.draftCompliances[state.draftAgeBand] = data.stage1_compliance;
        }
      }
    } catch (e) { /* keep existing compliance status if offline */ }

    renderDraftView();
    showDraftNotice(t('studioDraftManualSaved').replace('{n}', String(pageNo)));
  }

  async function startCoCreationDraft() {
    if (!state.online || state.activeJobId || state.draftBusy) return;
    hideFormError();

    const theme = (els.themeInput && els.themeInput.value.trim()) || '';
    if (!theme) {
      showFormError(t('studioErrThemeEmpty'));
      if (els.themeInput) els.themeInput.focus();
      return;
    }

    state.draftBusy = true;
    const origOutlineTxt = els.outlineBtn ? els.outlineBtn.textContent : '';
    if (els.outlineBtn) els.outlineBtn.textContent = t('studioDraftBusy');
    syncConnUI();

    try {
      const res = await fetch('/api/stories/draft', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          theme,
          age_band: state.ageBand,
          languages: ['zh-TW', 'zh-CN', 'en', 'pt'],
          include_branch: true,
          mode: 'auto'
        })
      });
      const data = await res.json();
      if (!res.ok || !data || !data.ok || !data.story) {
        throw new Error((data && data.error) || t('studioErrGeneric'));
      }
      const primaryBand = data.primary_band || (state.ageBand === '7-10' ? '7-10' : '3-6');
      state.draftStories = data.stories && typeof data.stories === 'object'
        ? data.stories
        : { [primaryBand]: data.story };
      state.draftCompliances = data.stage1_compliance_by_band && typeof data.stage1_compliance_by_band === 'object'
        ? data.stage1_compliance_by_band
        : { [primaryBand]: data.stage1_compliance || null };
      state.draftAgeBands = Array.isArray(data.age_bands) && data.age_bands.length
        ? data.age_bands
        : Object.keys(state.draftStories);
      state.draftAgeBand = state.draftAgeBands[0] || primaryBand;
      state.draftLang = _getLang();
      state.editingPageNo = null;
      state.draftTurn = 1;
      state.selectedPageNo = Number((data.story.pages && data.story.pages[0] && data.story.pages[0].page_no) || 1);
      state.lastRevisedPageNo = null;
      hideDraftNotice();
      hideDraftError();
      renderDraftView();
      showView('draft');
    } catch (err) {
      showFormError((err && err.message) || t('studioErrGeneric'));
    } finally {
      state.draftBusy = false;
      if (els.outlineBtn) els.outlineBtn.textContent = origOutlineTxt || t('studioOutlineBtn');
      syncConnUI();
    }
  }

  async function submitPageRevision() {
    const story = activeDraftStory();
    if (!state.online || !story || state.draftBusy || state.activeJobId) return;
    hideDraftError();
    hideDraftNotice();

    const pageNo = Number((els.revisePageSelect && els.revisePageSelect.value) || state.selectedPageNo || 1);
    const instruction = (els.reviseInput && els.reviseInput.value.trim()) || '';
    if (!instruction) {
      showDraftError(t('studioReviseErrEmpty'));
      if (els.reviseInput) els.reviseInput.focus();
      return;
    }

    state.draftBusy = true;
    state.editingPageNo = null;
    const origBtnTxt = els.reviseBtn ? els.reviseBtn.textContent : '';
    if (els.reviseBtn) els.reviseBtn.textContent = t('studioReviseBusy');
    syncConnUI();

    try {
      const res = await fetch('/api/stories/draft/revise', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          story,
          page_no: pageNo,
          instruction,
          mode: 'auto'
        })
      });
      const data = await res.json();
      if (!res.ok || !data || !data.ok || !data.story) {
        throw new Error((data && data.error) || t('studioErrGeneric'));
      }
      state.draftStories[state.draftAgeBand] = data.story;
      if (data.stage1_compliance) {
        state.draftCompliances = state.draftCompliances || {};
        state.draftCompliances[state.draftAgeBand] = data.stage1_compliance;
      }
      state.draftTurn += 1;
      state.selectedPageNo = pageNo;
      state.lastRevisedPageNo = pageNo;
      if (els.reviseInput) els.reviseInput.value = '';
      renderDraftView();
      showDraftNotice(t('studioReviseDone').replace('{n}', String(pageNo)));
      const updatedCard = els.draftPages && els.draftPages.querySelector(`[data-page-no="${pageNo}"]`);
      if (updatedCard && typeof updatedCard.scrollIntoView === 'function') {
        updatedCard.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      }
    } catch (err) {
      showDraftError((err && err.message) || t('studioErrGeneric'));
    } finally {
      state.draftBusy = false;
      if (els.reviseBtn) els.reviseBtn.textContent = origBtnTxt || t('studioReviseSend');
      syncConnUI();
    }
  }

  async function confirmDraftAndGenerate() {
    const primary = activeDraftStory();
    if (!state.online || !state.draftStories || !primary || state.activeJobId || state.draftBusy) return;
    hideDraftError();

    const firstBand = state.draftAgeBands[0] || state.draftAgeBand;
    const approvedPrimary = state.draftStories[firstBand] || primary;
    const approvedStories = Object.assign({}, state.draftStories);
    const theme = String(approvedPrimary.theme || (els.themeInput && els.themeInput.value.trim()) || '').trim();
    if (!theme) {
      showDraftError(t('studioErrThemeEmpty'));
      return;
    }

    resetStagesUI();
    if (els.progressTheme) {
      els.progressTheme.textContent = theme;
    }
    showView('progress');
    state.draftBusy = true;
    syncConnUI();

    try {
      const res = await fetch('/api/stories/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          theme,
          age_band: state.ageBand,
          languages: ['zh-TW', 'zh-CN', 'en', 'pt'],
          species: state.species,
          mode: 'auto',
          include_branch: true,
          approved_story: approvedPrimary,
          approved_stories: approvedStories
        })
      });
      const data = await res.json();
      if (!res.ok || !data || !data.ok || !data.job_id) {
        throw new Error((data && data.error) || t('studioErrGeneric'));
      }
      resetDraftState();
      state.activeJobId = data.job_id;
      syncConnUI();
      pollJob(data.job_id);
    } catch (err) {
      state.draftBusy = false;
      showView('draft');
      showDraftError((err && err.message) || t('studioErrGeneric'));
      syncConnUI();
    }
  }

  function showFormError(msg) {
    if (!els.formError) return;
    els.formError.textContent = msg;
    els.formError.hidden = false;
  }

  function hideFormError() {
    if (!els.formError) return;
    els.formError.hidden = true;
    els.formError.textContent = '';
  }

  function resetStagesUI() {
    if (els.progressFill) els.progressFill.style.width = '0%';
    if (els.progressPct) els.progressPct.textContent = '0%';
    if (els.progressError) {
      els.progressError.hidden = true;
      els.progressError.textContent = '';
    }
    if (els.progressFailActions) els.progressFailActions.hidden = true;
    if (!els.stagesList) return;
    STAGE_ORDER.forEach((key) => {
      const li = els.stagesList.querySelector(`[data-stage="${key}"]`);
      if (!li) return;
      li.className = 'studio-stage-item';
      const detail = $('.studio-stage-detail', li);
      if (detail) detail.textContent = '';
    });
  }

  function updateStagesUI(job) {
    const pct = Math.max(0, Math.min(100, Number(job.progress_pct || 0)));
    if (els.progressFill) els.progressFill.style.width = `${pct}%`;
    if (els.progressPct) els.progressPct.textContent = `${pct}%`;
    if (els.stagesList && job.stages) {
      STAGE_ORDER.forEach((key) => {
        const li = els.stagesList.querySelector(`[data-stage="${key}"]`);
        const st = job.stages[key];
        if (!li || !st) return;
        li.className = `studio-stage-item is-${st.status || 'pending'}`;
        const detail = $('.studio-stage-detail', li);
        if (detail) detail.textContent = st.detail || '';
      });
    }
  }

  function stopPolling() {
    if (state.pollTimer !== null) {
      clearTimeout(state.pollTimer);
      state.pollTimer = null;
    }
  }

  async function checkHealthAndSync() {
    // Avoid console-error noise on pure file:// static viewing.
    if (window.location.protocol === 'file:') {
      state.online = false;
      syncConnUI();
      return false;
    }

    try {
      const res = await fetch('/api/health', { cache: 'no-store' });
      if (!res.ok) throw new Error('offline');
      const data = await res.json();
      if (!data || !data.ok) throw new Error('invalid');

      state.online = true;
      syncConnUI();

      // Sync persisted custom stories into window.CityTalesBooks + 3D Story Isle
      try {
        const sRes = await fetch('/api/stories', { cache: 'no-store' });
        if (sRes.ok) {
          const sData = await sRes.json();
          if (sData && sData.ok) {
            window.CityTalesBooks = window.CityTalesBooks || {};
            const booksMap = sData.books || {};
            Object.keys(booksMap).forEach((id) => {
              window.CityTalesBooks[id] = booksMap[id];
            });
            if (_onStoriesSynced) {
              _onStoriesSynced(Array.isArray(sData.stories) ? sData.stories : []);
            }
          }
        }
      } catch (e) { /* keep online even if stories fetch fails */ }

      return true;
    } catch (err) {
      state.online = false;
      syncConnUI();
      return false;
    }
  }

  async function pollJob(jobId) {
    try {
      const res = await fetch(`/api/jobs/${encodeURIComponent(jobId)}`, { cache: 'no-store' });
      if (!res.ok) throw new Error(t('studioErrGeneric'));
      const data = await res.json();
      const job = data && data.job;
      if (!job) throw new Error(t('studioErrGeneric'));

      updateStagesUI(job);

      if (job.status === 'completed' && job.result) {
        stopPolling();
        state.activeJobId = null;
        if (els.submitBtn) els.submitBtn.disabled = !state.online;
        const { story, book } = job.result;
        window.CityTalesBooks = window.CityTalesBooks || {};
        window.CityTalesBooks[book.id] = book;
        state.lastCreatedBookId = book.id;
        state.lastCreatedTitle = book.title;
        if (els.successBookTitle) {
          els.successBookTitle.textContent = pick(book.title);
        }
        if (_onStoryCreated) {
          _onStoryCreated(story, book);
        }
        showView('success');
        return;
      }

      if (job.status === 'failed') {
        stopPolling();
        state.activeJobId = null;
        if (els.submitBtn) els.submitBtn.disabled = !state.online;
        if (els.progressError) {
          els.progressError.textContent = job.error || t('studioErrGeneric');
          els.progressError.hidden = false;
        }
        if (els.progressFailActions) els.progressFailActions.hidden = false;
        return;
      }

      state.pollTimer = setTimeout(() => pollJob(jobId), 600);
    } catch (err) {
      stopPolling();
      state.activeJobId = null;
      if (els.submitBtn) els.submitBtn.disabled = !state.online;
      if (els.progressError) {
        els.progressError.textContent = (err && err.message) || t('studioErrGeneric');
        els.progressError.hidden = false;
      }
      if (els.progressFailActions) els.progressFailActions.hidden = false;
    }
  }

  async function submitForm(e) {
    if (e) e.preventDefault();
    if (!state.online || state.activeJobId) return;
    hideFormError();

    const theme = (els.themeInput && els.themeInput.value.trim()) || '';
    if (!theme) {
      showFormError(t('studioErrThemeEmpty'));
      if (els.themeInput) els.themeInput.focus();
      return;
    }

    resetStagesUI();
    if (els.progressTheme) {
      els.progressTheme.textContent = theme;
    }
    showView('progress');
    if (els.submitBtn) els.submitBtn.disabled = true;

    try {
      const res = await fetch('/api/stories/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          theme,
          age_band: state.ageBand,
          languages: ['zh-TW', 'zh-CN', 'en', 'pt'],
          species: state.species,
          mode: 'auto',
          include_branch: true
        })
      });
      const data = await res.json();
      if (!res.ok || !data || !data.ok || !data.job_id) {
        throw new Error((data && data.error) || t('studioErrGeneric'));
      }
      state.activeJobId = data.job_id;
      pollJob(data.job_id);
    } catch (err) {
      showView('form');
      if (els.submitBtn) els.submitBtn.disabled = !state.online;
      showFormError((err && err.message) || t('studioErrGeneric'));
    }
  }

  async function exportStoryPackage(storyId, fmt, lang, ageBand, triggerBtn) {
    if (!storyId) return false;
    const format = fmt || 'bundle';
    const useLang = lang || _getLang();
    const useAge = ageBand === '7-10' ? '7-10' : '3-6';
    const labelEl = (triggerBtn && triggerBtn.querySelector('.reader-export-label')) || triggerBtn;
    const origText = labelEl ? labelEl.textContent : '';

    if (triggerBtn) triggerBtn.disabled = true;
    if (labelEl) labelEl.textContent = t('exportBusy');

    try {
      const url = `/api/stories/${encodeURIComponent(storyId)}/export?format=${encodeURIComponent(format)}&lang=${encodeURIComponent(useLang)}&age_band=${encodeURIComponent(useAge)}`;
      const res = await fetch(url, { cache: 'no-store' });
      if (!res.ok) {
        let msg = t('exportOffline');
        try {
          const errData = await res.json();
          if (errData && errData.error) msg = errData.error;
        } catch (e) { /* ignore */ }
        throw new Error(msg);
      }
      const blob = await res.blob();
      const cd = res.headers.get('Content-Disposition') || '';
      const m = /filename="?([^";]+)"?/i.exec(cd);
      const ext = format === 'epub' ? 'epub' : 'zip';
      const filename = (m && m[1]) || `citytales_${storyId}_${format}.${ext}`;

      const objUrl = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = objUrl;
      a.download = filename;
      a.rel = 'noopener';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(objUrl), 1500);

      if (labelEl) labelEl.textContent = t('exportDone');
      setTimeout(() => {
        if (labelEl) labelEl.textContent = origText;
        if (triggerBtn) triggerBtn.disabled = false;
      }, 1600);
      return true;
    } catch (err) {
      if (labelEl) labelEl.textContent = origText;
      if (triggerBtn) triggerBtn.disabled = false;
      window.alert((err && err.message) || t('exportOffline'));
      return false;
    }
  }

  async function deleteCustomStory(storyId) {
    if (!state.online || !storyId) return false;
    const res = await fetch(`/api/stories/${encodeURIComponent(storyId)}`, {
      method: 'DELETE',
      cache: 'no-store'
    });
    if (!res.ok) return false;
    if (window.CityTalesBooks && window.CityTalesBooks[storyId]) {
      delete window.CityTalesBooks[storyId];
    }
    return true;
  }

  function wireEvents() {
    if (els.formView) els.formView.addEventListener('submit', submitForm);
    if (els.outlineBtn) els.outlineBtn.addEventListener('click', startCoCreationDraft);
    if (els.reviseBtn) els.reviseBtn.addEventListener('click', submitPageRevision);
    if (els.reviseInput) {
      els.reviseInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          submitPageRevision();
        }
      });
    }
    if (els.revisePageSelect) {
      els.revisePageSelect.addEventListener('change', () => {
        state.selectedPageNo = Number(els.revisePageSelect.value || 1);
        highlightSelectedPageCard();
      });
    }
    if (els.draftAgeSwitch) {
      els.draftAgeSwitch.querySelectorAll('[data-draft-age]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const nextBand = btn.dataset.draftAge;
          if (!nextBand || !state.draftStories || !state.draftStories[nextBand]) return;
          state.draftAgeBand = nextBand;
          state.editingPageNo = null;
          state.lastRevisedPageNo = null;
          hideDraftNotice();
          hideDraftError();
          renderDraftView();
        });
      });
    }
    if (els.draftLangSwitch) {
      els.draftLangSwitch.querySelectorAll('[data-draft-lang]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const nextLang = btn.dataset.draftLang;
          if (!nextLang) return;
          state.draftLang = nextLang;
          state.editingPageNo = null;
          hideDraftError();
          renderDraftView();
        });
      });
    }
    if (els.draftBackBtn) {
      els.draftBackBtn.addEventListener('click', () => {
        resetDraftState();
        showView('form');
        syncConnUI();
      });
    }
    if (els.confirmDraftBtn) {
      els.confirmDraftBtn.addEventListener('click', confirmDraftAndGenerate);
    }
    if (els.retryBtn) els.retryBtn.addEventListener('click', () => checkHealthAndSync());
    if (els.ageGroup) {
      els.ageGroup.querySelectorAll('.studio-seg-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          state.ageBand = btn.dataset.ageOpt || 'both';
          syncAgeUI();
        });
      });
    }
    if (els.backToFormBtn) {
      els.backToFormBtn.addEventListener('click', () => {
        showView('form');
        syncConnUI();
      });
    }
    if (els.openNewBtn) {
      els.openNewBtn.addEventListener('click', () => {
        const id = state.lastCreatedBookId;
        if (_onCloseModal) _onCloseModal();
        if (id && _onOpenBook) _onOpenBook(id);
      });
    }
    if (els.exportNewBtn) {
      els.exportNewBtn.addEventListener('click', () => {
        if (!state.lastCreatedBookId) return;
        const band = state.ageBand === '7-10' ? '7-10' : '3-6';
        exportStoryPackage(state.lastCreatedBookId, 'bundle', _getLang(), band, els.exportNewBtn);
      });
    }
    if (els.createAnotherBtn) {
      els.createAnotherBtn.addEventListener('click', () => {
        resetDraftState();
        if (els.themeInput) els.themeInput.value = '';
        hideFormError();
        showView('form');
        syncConnUI();
        if (els.themeInput) els.themeInput.focus();
      });
    }
    if (els.doneCloseBtn) {
      els.doneCloseBtn.addEventListener('click', () => {
        if (_onCloseModal) _onCloseModal();
      });
    }
  }

  function onOpen() {
    renderSuggestions();
    renderSpeciesGrid();
    syncAgeUI();
    syncConnUI();
    if (!state.activeJobId) {
      if (activeDraftStory()) {
        renderDraftView();
        showView('draft');
      } else {
        hideFormError();
        showView('form');
      }
      if (!state.online) {
        checkHealthAndSync();
      }
    }
  }

  function onLangChange() {
    renderSuggestions();
    renderSpeciesGrid();
    if (activeDraftStory()) {
      state.draftLang = _getLang();
      renderDraftView();
    }
    syncConnUI();
    if (state.lastCreatedTitle && els.successBookTitle) {
      els.successBookTitle.textContent = pick(state.lastCreatedTitle);
    }
  }

  function init(opts) {
    if (opts) {
      if (opts.getLang) _getLang = opts.getLang;
      if (opts.onStoryCreated) _onStoryCreated = opts.onStoryCreated;
      if (opts.onStoriesSynced) _onStoriesSynced = opts.onStoriesSynced;
      if (opts.onOpenBook) _onOpenBook = opts.onOpenBook;
      if (opts.onCloseModal) _onCloseModal = opts.onCloseModal;
    }
    cacheDom();
    renderSuggestions();
    renderSpeciesGrid();
    syncAgeUI();
    syncConnUI();
    wireEvents();
    checkHealthAndSync();
  }

  window.CityTalesStudio = {
    init,
    onOpen,
    onLangChange,
    isOnline: () => state.online,
    exportStoryPackage,
    deleteCustomStory,
    refreshHealth: checkHealthAndSync
  };
})();

/* ============================================================
 * CityTales — Interactive Storybook Reader & MCP Quiz Engine
 *   • 8-page 0.65:1 comic display with live language switching
 *   • Branch A / Branch B interactive routing on choice page
 *   • Synced MP3 narration (yue Cantonese / zh-CN Mandarin / en)
 *   • 3-question cultural quiz (from MCP: story) + badge unlock
 * ============================================================ */
(function () {
  'use strict';

  const STORAGE_MASTERED = 'citytales.mastered.v1';
  const AUTO_NEXT_SECONDS = 5;
  const $ = (sel, root) => (root || document).querySelector(sel);

  let _onLangChange = null;
  let _onAgeBandChange = null;
  let _onMasteredChange = null;
  let _onBackToIsland = null;
  let _getLang = () => 'zh-TW';
  let _getAgeBand = () => '3-6';
  let autoNextTimer = null;
  let autoNextRemaining = 0;
  let openAnimTimers = [];

  const state = {
    book: null,
    pageIndex: 0,      // index inside activeSequence()
    branch: null,      // null | 'A' | 'B'
    view: 'story',     // 'story' | 'quiz' | 'done'
    voiceLang: 'yue',  // 'yue' | 'zh-CN' (when UI is zh-TW)
    autoPlay: true,
    isOpening: false,
    quizIdx: 0,
    quizScore: 0,
    quizAnswered: false,
    quizFirstTryCorrect: true,
    mastered: loadMastered()
  };

  function loadMastered() {
    try {
      const raw = localStorage.getItem(STORAGE_MASTERED);
      if (raw) return JSON.parse(raw) || {};
    } catch (e) { /* ignore */ }
    return {};
  }

  function saveMastered() {
    try {
      localStorage.setItem(STORAGE_MASTERED, JSON.stringify(state.mastered));
    } catch (e) { /* ignore */ }
  }

  function t(key) {
    const lang = _getLang();
    const dict = (window.CityTalesData && window.CityTalesData.I18N[lang]) || {};
    const fallback = (window.CityTalesData && window.CityTalesData.I18N['zh-TW']) || {};
    return dict[key] || fallback[key] || key;
  }

  function pick(obj, lang) {
    if (!obj) return '';
    if (typeof obj === 'string') return obj;
    const l = lang || _getLang();
    return obj[l] || obj['zh-TW'] || obj.en || obj['zh-CN'] || '';
  }

  /* ---------------- DOM refs ---------------- */
  let els = {};
  function cacheDom() {
    els = {
      backdrop: $('#bookReader'),
      shell: $('.reader-shell', $('#bookReader')),
      pageFrame: $('#readerPageFrame'),
      openStage: $('#bookOpenStage'),
      openCover: $('#bookOpenCover'),
      openTitle: $('#bookOpenTitle'),
      openSub: $('#bookOpenSub'),
      openPreviewImg: $('#bookOpenPreviewImg'),
      title: $('#readerTitle'),
      pagePill: $('#readerPagePill'),
      exportBtn: $('#readerExportBtn'),
      doneExportBtn: $('#readerDoneExportBtn'),
      readerBgmBtn: $('#readerBgmBtn'),
      closeBtn: $('#readerClose'),
      image: $('#readerImage'),
      placeholder: $('#readerPlaceholder'),
      placeholderTag: $('#readerPlaceholderTag'),
      placeholderCaption: $('#readerPlaceholderCaption'),
      storyView: $('#readerStoryView'),
      quizView: $('#readerQuizView'),
      doneView: $('#readerDoneView'),
      metaRow: $('#readerMetaRow'),
      speaker: $('#readerSpeaker'),
      branchPill: $('#readerBranchPill'),
      storyText: $('#readerStoryText'),
      audioBar: $('#readerAudioBar'),
      audioBtn: $('#readerAudioBtn'),
      audioIcon: $('#readerAudioIcon'),
      audioLabel: $('#readerAudioLabel'),
      autoBtn: $('#readerAutoBtn'),
      countdown: $('#readerCountdown'),
      voiceToggle: $('#readerVoiceToggle'),
      audioNote: $('#readerAudioNote'),
      audioEl: $('#readerAudioEl'),
      factCard: $('#readerFactCard'),
      factTitle: $('#readerFactTitle'),
      factSource: $('#readerFactSource'),
      factBody: $('#readerFactBody'),
      choicesBox: $('#readerChoices'),
      choicePrompt: $('#readerChoicePrompt'),
      choicesGrid: $('#readerChoicesGrid'),
      choiceHint: $('#readerChoiceHint'),
      quizKicker: $('#quizKicker'),
      quizProgress: $('#quizProgress'),
      quizQuestion: $('#quizQuestion'),
      quizOptions: $('#quizOptions'),
      quizFeedback: $('#quizFeedback'),
      quizNextBtn: $('#quizNextBtn'),
      doneKicker: $('#doneKicker'),
      doneBadgeTitle: $('#doneBadgeTitle'),
      doneScore: $('#doneScore'),
      replayBtn: $('#readerReplayBtn'),
      backIsleBtn: $('#readerBackIsleBtn'),
      prevBtn: $('#readerPrevBtn'),
      nextBtn: $('#readerNextBtn'),
      dots: $('#readerDots')
    };
  }

  /* ---------------- Branch-Aware Page Sequence ---------------- */
  function activeVariant() {
    if (!state.book) return { pages: [], quiz: null };
    const band = _getAgeBand ? _getAgeBand() : '3-6';
    if (state.book.variants && state.book.variants[band]) {
      return state.book.variants[band];
    }
    return { pages: state.book.pages || [], quiz: state.book.quiz || null };
  }

  function activeSequence() {
    if (!state.book) return [];
    const pages = activeVariant().pages || [];
    if (!state.branch) {
      // Until a branch is picked, show pages up to the choice page (or all non-branched)
      const choiceIdx = pages.findIndex((p) => Boolean(p.choice));
      if (choiceIdx >= 0) {
        return pages.filter((p, i) => i === choiceIdx || (!p.branch_id && i < choiceIdx));
      }
      return pages.filter((p) => !p.branch_id);
    }
    return pages.filter((p) => !p.branch_id || p.branch_id === state.branch);
  }

  function currentPage() {
    const seq = activeSequence();
    return seq[Math.min(state.pageIndex, Math.max(0, seq.length - 1))] || null;
  }

  /* ---------------- Audio Player & Auto-Play ---------------- */
  function clearAutoNextTimer() {
    if (autoNextTimer !== null) {
      clearInterval(autoNextTimer);
      autoNextTimer = null;
    }
    autoNextRemaining = 0;
    if (els.countdown) {
      els.countdown.hidden = true;
      els.countdown.textContent = '';
    }
  }

  function syncAutoBtn() {
    if (!els.autoBtn) return;
    els.autoBtn.textContent = t('autoPlay');
    els.autoBtn.classList.toggle('is-active', state.autoPlay);
    els.autoBtn.setAttribute('aria-pressed', state.autoPlay ? 'true' : 'false');
  }

  function stopAudio() {
    clearAutoNextTimer();
    if (!els.audioEl) return;
    try {
      els.audioEl.pause();
      els.audioEl.currentTime = 0;
    } catch (e) { /* ignore */ }
    els.audioBar.classList.remove('is-playing');
    els.audioIcon.textContent = '▶';
    els.audioLabel.textContent = t('playAudio');
  }

  function playAudio(isAuto) {
    if (!els.audioEl || els.audioBtn.disabled || !els.audioEl.src) return;
    els.audioNote.hidden = true;
    const promise = els.audioEl.play();
    if (promise && typeof promise.then === 'function') {
      promise.then(() => {
        els.audioBar.classList.add('is-playing');
        els.audioIcon.textContent = '❚❚';
        els.audioLabel.textContent = t('pauseAudio');
      }).catch((err) => {
        els.audioBar.classList.remove('is-playing');
        els.audioIcon.textContent = '▶';
        els.audioLabel.textContent = t('playAudio');
        if (isAuto && err && err.name === 'NotAllowedError') {
          return;
        }
        els.audioNote.hidden = false;
        els.audioNote.textContent = t('audioUnavailable');
      });
    } else {
      els.audioBar.classList.add('is-playing');
      els.audioIcon.textContent = '❚❚';
      els.audioLabel.textContent = t('pauseAudio');
    }
  }

  function startAutoNextCountdown() {
    clearAutoNextTimer();
    if (!state.autoPlay || state.view !== 'story' || !isOpen()) return;
    const seq = activeSequence();
    const page = currentPage();
    if (page && page.choice && !state.branch) {
      if (els.countdown) {
        els.countdown.textContent = t('autoWaitChoice');
        els.countdown.hidden = false;
      }
      return;
    }
    const isLastPage = Boolean(state.branch || !(activeVariant().pages || []).some((p) => p.choice)) && state.pageIndex >= seq.length - 1;
    const template = isLastPage ? t('autoQuizCountdown') : t('autoNextCountdown');
    autoNextRemaining = AUTO_NEXT_SECONDS;
    if (els.countdown) {
      els.countdown.textContent = template.replace('{s}', String(autoNextRemaining));
      els.countdown.hidden = false;
    }
    autoNextTimer = setInterval(() => {
      if (!state.autoPlay || state.view !== 'story' || !isOpen()) {
        clearAutoNextTimer();
        return;
      }
      autoNextRemaining -= 1;
      if (autoNextRemaining > 0) {
        if (els.countdown) {
          els.countdown.textContent = template.replace('{s}', String(autoNextRemaining));
        }
      } else {
        clearAutoNextTimer();
        goNext();
      }
    }, 1000);
  }

  function resolveAudioSrc(page) {
    if (!page || !page.audio) return null;
    const lang = _getLang();
    if (lang === 'en') return page.audio.en || null;
    if (lang === 'zh-CN') return page.audio['zh-CN'] || null;
    if (lang === 'pt') return page.audio.pt || null;
    // zh-TW defaults to Cantonese (yue) with one-click Mandarin toggle
    return page.audio[state.voiceLang] || page.audio.yue || page.audio['zh-CN'] || null;
  }

  function updateAudioBar(page) {
    stopAudio();
    const lang = _getLang();
    els.voiceToggle.hidden = lang !== 'zh-TW' || !page || !page.audio || !page.audio.yue;
    els.voiceToggle.querySelectorAll('.voice-chip').forEach((btn) => {
      btn.classList.toggle('is-active', btn.dataset.voice === state.voiceLang);
      btn.textContent = btn.dataset.voice === 'yue' ? t('voiceCantonese') : t('voiceMandarin');
    });

    const src = resolveAudioSrc(page);
    if (!src) {
      els.audioBtn.disabled = true;
      els.audioNote.hidden = false;
      els.audioNote.textContent = t('audioUnavailable');
      els.audioEl.removeAttribute('src');
      return;
    }

    els.audioBtn.disabled = false;
    els.audioNote.hidden = true;
    els.audioEl.src = src;
  }

  function togglePlayAudio() {
    clearAutoNextTimer();
    if (!els.audioEl || els.audioBtn.disabled || !els.audioEl.src) return;
    if (els.audioEl.paused) {
      playAudio(false);
    } else {
      els.audioEl.pause();
      els.audioBar.classList.remove('is-playing');
      els.audioIcon.textContent = '▶';
      els.audioLabel.textContent = t('playAudio');
    }
  }

  /* ---------------- Rendering ---------------- */
  function syncLangButtons() {
    const lang = _getLang();
    const band = _getAgeBand ? _getAgeBand() : '3-6';
    els.backdrop.querySelectorAll('.reader-lang-btn').forEach((btn) => {
      const on = btn.dataset.lang === lang;
      btn.classList.toggle('is-active', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    els.backdrop.querySelectorAll('.reader-age-btn').forEach((btn) => {
      const on = btn.dataset.age === band;
      btn.classList.toggle('is-active', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    if (els.shell) {
      els.shell.classList.toggle('is-age-7-10', band === '7-10');
    }
  }

  function renderArtwork(page) {
    if (!page) return;
    const lang = _getLang();
    const imgSrc = page.images && (page.images[lang] || page.images['zh-TW']);
    if (imgSrc) {
      els.image.src = imgSrc;
      els.image.alt = pick(page.image_text, lang) || pick(state.book.title, lang);
      els.image.hidden = false;
      els.placeholder.hidden = true;
    } else {
      els.image.hidden = true;
      els.image.removeAttribute('src');
      els.placeholder.hidden = false;
      els.placeholderTag.textContent = t('artPreviewLabel');
      els.placeholderCaption.textContent = pick(page.image_text, lang) || pick(page.full_text, lang);
    }
  }

  function renderDots(seq) {
    if (state.view !== 'story') {
      els.dots.innerHTML = '';
      return;
    }
    els.dots.innerHTML = seq.map((_, i) =>
      `<span class="reader-dot${i === state.pageIndex ? ' is-active' : ''}"></span>`
    ).join('');
  }

  function syncBgmForView(isReadingStory) {
    if (window.CityTalesBGM && typeof window.CityTalesBGM.setStoryReading === 'function') {
      window.CityTalesBGM.setStoryReading(isReadingStory);
    }
    if (els.readerBgmBtn) {
      els.readerBgmBtn.hidden = isReadingStory;
    }
  }

  function renderStoryView() {
    const seq = activeSequence();
    const page = currentPage();
    if (!page) return;
    const lang = _getLang();

    syncBgmForView(true);
    els.storyView.hidden = false;
    els.quizView.hidden = true;
    els.doneView.hidden = true;

    const totalShown = state.branch ? seq.length : (activeVariant().pages || []).filter((p) => !p.branch_id).length + 1;
    els.pagePill.textContent = `${state.pageIndex + 1} / ${totalShown}`;

    renderArtwork(page);

    // Hide narrator badge; show meta row only when a branch pill is present
    if (els.speaker) {
      els.speaker.hidden = true;
      els.speaker.textContent = '';
    }
    if (page.branch_id) {
      if (els.metaRow) els.metaRow.hidden = false;
      els.branchPill.hidden = false;
      els.branchPill.textContent = page.branch_id === 'A' ? t('branchTagA') : t('branchTagB');
    } else {
      els.branchPill.hidden = true;
      if (els.metaRow) els.metaRow.hidden = true;
    }

    els.storyText.textContent = pick(page.full_text, lang);
    syncAutoBtn();
    updateAudioBar(page);
    if (state.autoPlay && !els.audioBtn.disabled && els.audioEl.src) {
      playAudio(true);
    }

    // Cultural Fact Card (7-10 primary school mode only, strictly matching current language)
    const band = _getAgeBand ? _getAgeBand() : '3-6';
    if (els.factCard) {
      const factText = (page.cultural_fact && page.cultural_fact.text && page.cultural_fact.text[lang]) || '';
      if (band === '7-10' && factText.trim()) {
        els.factCard.hidden = false;
        els.factTitle.textContent = t('factCardTitle');
        const srcName = pick(page.cultural_fact.source, lang);
        els.factSource.textContent = srcName ? t('factCardSource').replace('{src}', srcName) : '';
        els.factSource.hidden = !srcName;
        els.factBody.textContent = factText;
      } else {
        els.factCard.hidden = true;
      }
    }

    // Choices UI
    els.choiceHint.hidden = true;
    if (page.choice && page.choice.options) {
      els.choicesBox.hidden = false;
      els.choicePrompt.textContent = pick(page.choice.prompt, lang) || t('choosePath');
      els.choicesGrid.innerHTML = page.choice.options.map((opt) => {
        const picked = state.branch === opt.target_branch_id ? ' is-picked' : '';
        return `<button class="choice-btn${picked}" type="button" data-branch="${opt.target_branch_id}">${escapeHtml(pick(opt.label, lang))}</button>`;
      }).join('');
      els.choicesGrid.querySelectorAll('.choice-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          clearAutoNextTimer();
          state.branch = btn.dataset.branch;
          const nextSeq = activeSequence();
          const targetIdx = nextSeq.findIndex((p) => p.branch_id === state.branch);
          state.pageIndex = targetIdx >= 0 ? targetIdx : Math.min(state.pageIndex + 1, nextSeq.length - 1);
          render();
        });
      });
    } else {
      els.choicesBox.hidden = true;
    }

    // Footer buttons
    els.prevBtn.disabled = state.pageIndex === 0;
    els.prevBtn.textContent = t('prevPage');
    const isLastPage = Boolean(state.branch || !(activeVariant().pages || []).some((p) => p.choice)) && state.pageIndex >= seq.length - 1;
    els.nextBtn.disabled = false;
    els.nextBtn.textContent = isLastPage ? t('startQuiz') : t('nextPage');
    renderDots(seq);
  }

  function renderQuizView() {
    stopAudio();
    syncBgmForView(false);
    const quiz = activeVariant().quiz;
    const questions = (quiz && quiz.questions) || [];
    if (questions.length === 0) {
      renderDoneView();
      return;
    }
    const lang = _getLang();
    const q = questions[state.quizIdx];

    els.storyView.hidden = true;
    els.quizView.hidden = false;
    els.doneView.hidden = true;

    els.pagePill.textContent = t('quizTitle');
    els.quizKicker.textContent = t('quizTitle');
    els.quizProgress.textContent = t('quizProgress')
      .replace('{i}', String(state.quizIdx + 1))
      .replace('{n}', String(questions.length));
    els.quizQuestion.textContent = pick(q.question, lang);
    els.quizFeedback.hidden = true;
    els.quizFeedback.className = 'quiz-feedback';
    els.quizNextBtn.hidden = true;

    els.quizOptions.innerHTML = q.options.map((opt) =>
      `<button class="quiz-opt-btn" type="button" data-opt="${opt.id}">${escapeHtml(pick(opt.label, lang))}</button>`
    ).join('');

    els.quizOptions.querySelectorAll('.quiz-opt-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        if (state.quizAnswered) return;
        const picked = btn.dataset.opt;
        const isCorrect = picked === q.correct_option_id;
        if (isCorrect) {
          state.quizAnswered = true;
          if (state.quizFirstTryCorrect) state.quizScore += 1;
          btn.classList.add('is-correct');
          els.quizOptions.querySelectorAll('.quiz-opt-btn').forEach((b) => { b.disabled = true; });
          els.quizFeedback.className = 'quiz-feedback is-correct';
          els.quizFeedback.textContent = `${t('quizCorrect')} ${pick(q.explanation, lang)}`;
          els.quizFeedback.hidden = false;
          els.quizNextBtn.hidden = false;
          els.quizNextBtn.textContent = state.quizIdx + 1 < questions.length ? t('quizNextQ') : t('quizFinish');
        } else {
          state.quizFirstTryCorrect = false;
          btn.classList.add('is-wrong');
          btn.disabled = true;
          els.quizFeedback.className = 'quiz-feedback is-wrong';
          els.quizFeedback.textContent = t('quizTryAgain');
          els.quizFeedback.hidden = false;
        }
      });
    });

    els.prevBtn.disabled = false;
    els.prevBtn.textContent = t('prevPage');
    els.nextBtn.disabled = true;
    els.nextBtn.textContent = t('nextPage');
    els.dots.innerHTML = '';
  }

  function renderDoneView() {
    stopAudio();
    syncBgmForView(false);
    const lang = _getLang();
    const band = _getAgeBand ? _getAgeBand() : '3-6';
    const quiz = activeVariant().quiz;
    const total = (quiz && quiz.questions && quiz.questions.length) || 0;
    const badgeTitle = quiz && quiz.badge ? pick(quiz.badge.title, lang) : t('mastered');

    // Persist mastered badge per age band + backward-compatible story key
    const record = {
      ageBand: band,
      badge: quiz && quiz.badge ? quiz.badge : { id: 'badge_done', title: { 'zh-TW': badgeTitle, 'zh-CN': badgeTitle, en: badgeTitle } },
      score: state.quizScore,
      total,
      completedAt: new Date().toISOString()
    };
    state.mastered[`${state.book.id}:${band}`] = record;
    state.mastered[state.book.id] = record;
    saveMastered();
    if (_onMasteredChange) _onMasteredChange(state.book.id, state.mastered[state.book.id]);

    els.storyView.hidden = true;
    els.quizView.hidden = true;
    els.doneView.hidden = false;

    els.pagePill.textContent = t('mastered');
    els.doneKicker.textContent = t('quizBadgeUnlocked');
    els.doneBadgeTitle.textContent = badgeTitle;
    els.doneScore.textContent = t('quizScore')
      .replace('{s}', String(state.quizScore))
      .replace('{n}', String(total));
    els.replayBtn.textContent = t('replayStory');
    els.backIsleBtn.textContent = t('backToIsland');

    els.prevBtn.disabled = true;
    els.nextBtn.disabled = true;
    els.dots.innerHTML = '';
  }

  function render() {
    if (!state.book) return;
    syncLangButtons();
    els.title.textContent = pick(state.book.title, _getLang());
    if (state.view === 'story') renderStoryView();
    else if (state.view === 'quiz') renderQuizView();
    else renderDoneView();
  }

  function escapeHtml(str) {
    return String(str).replace(/[&<>"']/g, (c) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[c]));
  }

  function clearOpenTimers() {
    while (openAnimTimers.length > 0) {
      clearTimeout(openAnimTimers.pop());
    }
  }

  function cancelOpenAnimation() {
    clearOpenTimers();
    state.isOpening = false;
    if (els.openStage) {
      els.openStage.classList.remove('is-opening');
      els.openStage.hidden = true;
    }
    if (els.shell) {
      els.shell.classList.remove('is-blooming');
    }
  }

  function getBookPalette(storyId) {
    const data = window.CityTalesData || {};
    const stories = (window.CityTales && window.CityTales.getStories && window.CityTales.getStories()) || data.DEFAULT_STORIES || [];
    const story = stories.find((s) => s.id === storyId);
    const spec = (story && data.TREE_SPECIES && data.TREE_SPECIES[story.species]) || null;
    if (spec) {
      return { light: spec.canopyLight, mid: spec.canopyMid, dark: spec.canopyDark };
    }
    return { light: '#ffb366', mid: '#ea4335', dark: '#6e1726' };
  }

  function triggerPageFlip(dir) {
    if (!els.pageFrame) return;
    const cls = dir === 'prev' ? 'is-flip-prev' : 'is-flip-next';
    els.pageFrame.classList.remove('is-flip-next', 'is-flip-prev');
    void els.pageFrame.offsetWidth;
    els.pageFrame.classList.add(cls);
  }

  /* ---------------- Navigation ---------------- */
  function goPrev() {
    clearAutoNextTimer();
    if (state.view === 'quiz') {
      state.view = 'story';
      render();
      return;
    }
    if (state.pageIndex > 0) {
      state.pageIndex -= 1;
      render();
      triggerPageFlip('prev');
    }
  }

  function goNext() {
    clearAutoNextTimer();
    if (state.view !== 'story') return;
    const seq = activeSequence();
    const page = currentPage();
    if (page && page.choice && !state.branch) {
      els.choiceHint.hidden = false;
      els.choiceHint.textContent = t('pickChoiceHint');
      return;
    }
    if (state.pageIndex + 1 < seq.length) {
      state.pageIndex += 1;
      render();
      triggerPageFlip('next');
    } else {
      state.view = 'quiz';
      state.quizIdx = 0;
      state.quizScore = 0;
      state.quizAnswered = false;
      state.quizFirstTryCorrect = true;
      render();
    }
  }

  function open(storyId, opts) {
    if (state.isOpening) return false;
    const books = window.CityTalesBooks || {};
    const book = books[storyId];
    if (!book) return false;
    state.book = book;
    state.pageIndex = 0;
    state.branch = null;
    state.view = 'story';
    // Adaptive default: auto-play ON for 3-6 pre-readers, self-paced OFF for 7-10 primary readers
    state.autoPlay = (_getAgeBand ? _getAgeBand() : '3-6') === '3-6';
    state.quizIdx = 0;
    state.quizScore = 0;
    state.quizAnswered = false;
    state.quizFirstTryCorrect = true;

    // Fade out BGM right away as the storybook begins to open
    syncBgmForView(true);

    const skipAnim = Boolean((opts && opts.instant) || !els.openStage || !els.openCover);
    if (skipAnim) {
      els.backdrop.hidden = false;
      render();
      els.closeBtn.focus();
      return true;
    }

    const lang = _getLang();
    const pal = getBookPalette(storyId);
    els.openCover.style.setProperty('--book-light', pal.light);
    els.openCover.style.setProperty('--book-mid', pal.mid);
    els.openCover.style.setProperty('--book-dark', pal.dark);
    if (els.openTitle) els.openTitle.textContent = pick(book.title, lang);
    if (els.openSub) els.openSub.textContent = t('brand');
    const firstPage = (book.pages && book.pages[0]) || null;
    const previewSrc = firstPage && firstPage.images && (firstPage.images[lang] || firstPage.images['zh-TW']);
    if (els.openPreviewImg) {
      if (previewSrc) {
        els.openPreviewImg.src = previewSrc;
        els.openPreviewImg.hidden = false;
      } else {
        els.openPreviewImg.removeAttribute('src');
        els.openPreviewImg.hidden = true;
      }
    }

    state.isOpening = true;
    els.openStage.hidden = false;
    els.openStage.classList.remove('is-opening');
    void els.openStage.offsetWidth;
    els.openStage.classList.add('is-opening');

    openAnimTimers.push(setTimeout(() => {
      if (!state.book) return;
      els.backdrop.hidden = false;
      if (els.shell) {
        els.shell.classList.remove('is-blooming');
        void els.shell.offsetWidth;
        els.shell.classList.add('is-blooming');
      }
      render();
    }, 760));

    openAnimTimers.push(setTimeout(() => {
      cancelOpenAnimation();
      if (state.book && els.closeBtn) els.closeBtn.focus();
    }, 1180));

    return true;
  }

  function close(resetIsland) {
    cancelOpenAnimation();
    stopAudio();
    syncBgmForView(false);
    if (els.backdrop) els.backdrop.hidden = true;
    state.book = null;
    if (resetIsland && _onBackToIsland) _onBackToIsland();
  }

  function isOpen() {
    return Boolean(state.isOpening || (els.backdrop && !els.backdrop.hidden));
  }

  function getMastered(storyId, ageBand) {
    const band = ageBand || (_getAgeBand ? _getAgeBand() : '3-6');
    return state.mastered[`${storyId}:${band}`] || state.mastered[storyId] || null;
  }

  function onAgeBandChanged(band) {
    if (!isOpen()) return;
    clearAutoNextTimer();
    stopAudio();
    state.autoPlay = band === '3-6';
    state.quizIdx = 0;
    state.quizScore = 0;
    state.quizAnswered = false;
    state.quizFirstTryCorrect = true;
    render();
  }

  function init(opts) {
    cacheDom();
    if (opts && opts.getLang) _getLang = opts.getLang;
    if (opts && opts.getAgeBand) _getAgeBand = opts.getAgeBand;
    if (opts && opts.onLangChange) _onLangChange = opts.onLangChange;
    if (opts && opts.onAgeBandChange) _onAgeBandChange = opts.onAgeBandChange;
    if (opts && opts.onMasteredChange) _onMasteredChange = opts.onMasteredChange;
    if (opts && opts.onBackToIsland) _onBackToIsland = opts.onBackToIsland;

    els.closeBtn.addEventListener('click', () => close(true));
    els.backIsleBtn.addEventListener('click', () => close(true));
    if (els.exportBtn) {
      els.exportBtn.addEventListener('click', () => {
        if (!state.book || !window.CityTalesStudio) return;
        window.CityTalesStudio.exportStoryPackage(state.book.id, 'bundle', _getLang(), _getAgeBand(), els.exportBtn);
      });
    }
    if (els.doneExportBtn) {
      els.doneExportBtn.addEventListener('click', () => {
        if (!state.book || !window.CityTalesStudio) return;
        window.CityTalesStudio.exportStoryPackage(state.book.id, 'bundle', _getLang(), _getAgeBand(), els.doneExportBtn);
      });
    }
    els.backdrop.addEventListener('click', (e) => {
      if (e.target === els.backdrop) close(true);
    });
    els.prevBtn.addEventListener('click', goPrev);
    els.nextBtn.addEventListener('click', goNext);
    els.audioBtn.addEventListener('click', togglePlayAudio);
    els.audioEl.addEventListener('ended', () => {
      els.audioBar.classList.remove('is-playing');
      els.audioIcon.textContent = '▶';
      els.audioLabel.textContent = t('playAudio');
      startAutoNextCountdown();
    });

    if (els.autoBtn) {
      els.autoBtn.addEventListener('click', () => {
        state.autoPlay = !state.autoPlay;
        syncAutoBtn();
        if (!state.autoPlay) {
          clearAutoNextTimer();
        } else if (state.view === 'story' && els.audioEl.paused && els.audioEl.currentTime === 0 && !els.audioBtn.disabled && els.audioEl.src) {
          playAudio(false);
        }
      });
    }

    els.voiceToggle.querySelectorAll('.voice-chip').forEach((btn) => {
      btn.addEventListener('click', () => {
        clearAutoNextTimer();
        state.voiceLang = btn.dataset.voice;
        updateAudioBar(currentPage());
        if (state.autoPlay && !els.audioBtn.disabled && els.audioEl.src) {
          playAudio(false);
        }
      });
    });

    els.backdrop.querySelectorAll('.reader-lang-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        clearAutoNextTimer();
        if (_onLangChange) _onLangChange(btn.dataset.lang);
        else render();
      });
    });

    els.backdrop.querySelectorAll('.reader-age-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const nextBand = btn.dataset.age === '7-10' ? '7-10' : '3-6';
        if (_onAgeBandChange) _onAgeBandChange(nextBand);
        onAgeBandChanged(nextBand);
      });
    });

    els.quizNextBtn.addEventListener('click', () => {
      const total = ((activeVariant().quiz && activeVariant().quiz.questions) || []).length;
      if (state.quizIdx + 1 < total) {
        state.quizIdx += 1;
        state.quizAnswered = false;
        state.quizFirstTryCorrect = true;
        render();
      } else {
        state.view = 'done';
        render();
      }
    });

    els.replayBtn.addEventListener('click', () => {
      state.pageIndex = 0;
      state.branch = null;
      state.view = 'story';
      render();
    });

    document.addEventListener('keydown', (e) => {
      if (!isOpen()) return;
      if (e.key === 'Escape' || e.key === 'Esc') close(true);
      else if (e.key === 'ArrowRight' && state.view === 'story') goNext();
      else if (e.key === 'ArrowLeft' && state.view === 'story') goPrev();
    });
  }

  window.CityTalesReader = {
    init,
    open,
    close,
    isOpen,
    refresh: () => { if (isOpen()) render(); },
    onAgeBandChanged,
    getMastered
  };
})();

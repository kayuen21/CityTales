/* ============================================================
 * CityTales — Background Music Controller
 *   • Plays cheerful storybook island music across the Island,
 *     Forest Drawer, Story Card, New Story Modal, Quiz & Badge views.
 *   • Automatically fades out & pauses during Story Reading pages
 *     so narration stays 100% clear and undisturbed.
 * ============================================================ */
(function () {
  'use strict';

  const STORAGE_BGM_MUTED = 'citytales.bgm.muted.v1';
  const TARGET_VOLUME = 0.36;
  const FADE_IN_MS = 550;
  const FADE_OUT_MS = 300;

  let _audioEl = null;
  let _getTitle = () => 'Background music';
  let _userMuted = false;
  let _storyReading = false;
  let _pendingGesture = false;
  let _fadeRaf = 0;

  function loadMuted() {
    try {
      return localStorage.getItem(STORAGE_BGM_MUTED) === 'true';
    } catch (e) {
      return false;
    }
  }

  function saveMuted() {
    try {
      localStorage.setItem(STORAGE_BGM_MUTED, _userMuted ? 'true' : 'false');
    } catch (e) { /* ignore */ }
  }

  function cancelFade() {
    if (_fadeRaf) {
      cancelAnimationFrame(_fadeRaf);
      _fadeRaf = 0;
    }
  }

  function fadeTo(targetVol, durationMs, onComplete) {
    cancelFade();
    if (!_audioEl) {
      if (onComplete) onComplete();
      return;
    }
    const startVol = Number.isFinite(_audioEl.volume) ? _audioEl.volume : 0;
    const clampedTarget = Math.max(0, Math.min(1, targetVol));
    if (durationMs <= 0 || Math.abs(clampedTarget - startVol) < 0.005) {
      _audioEl.volume = clampedTarget;
      if (onComplete) onComplete();
      return;
    }
    const startTime = performance.now();
    function step(now) {
      const p = Math.min(1, (now - startTime) / durationMs);
      const ease = 1 - Math.pow(1 - p, 2);
      _audioEl.volume = Math.max(0, Math.min(1, startVol + (clampedTarget - startVol) * ease));
      if (p < 1) {
        _fadeRaf = requestAnimationFrame(step);
      } else {
        _fadeRaf = 0;
        if (onComplete) onComplete();
      }
    }
    _fadeRaf = requestAnimationFrame(step);
  }

  function shouldPlayNow() {
    return Boolean(_audioEl && !_userMuted && !_storyReading && !document.hidden);
  }

  function syncButtons() {
    const label = _getTitle ? _getTitle() : 'Background music';
    document.querySelectorAll('[data-bgm-toggle]').forEach((btn) => {
      const active = !_userMuted;
      btn.classList.toggle('is-active', active);
      btn.classList.toggle('is-muted', _userMuted);
      btn.setAttribute('aria-pressed', active ? 'true' : 'false');
      btn.setAttribute('aria-label', label);
      btn.setAttribute('title', label);
    });
  }

  function syncPlayback() {
    if (!_audioEl) return;
    if (shouldPlayNow()) {
      const wasPaused = _audioEl.paused;
      if (wasPaused) {
        _audioEl.volume = 0;
      }
      const promise = _audioEl.play();
      if (promise && typeof promise.then === 'function') {
        promise.then(() => {
          _pendingGesture = false;
          if (shouldPlayNow()) {
            fadeTo(TARGET_VOLUME, FADE_IN_MS);
          } else {
            _audioEl.pause();
          }
        }).catch((err) => {
          if (err && err.name === 'NotAllowedError') {
            _pendingGesture = true;
          }
        });
      } else {
        _pendingGesture = false;
        fadeTo(TARGET_VOLUME, FADE_IN_MS);
      }
    } else {
      cancelFade();
      if (!_audioEl.paused) {
        fadeTo(0, FADE_OUT_MS, () => {
          if (!shouldPlayNow() && _audioEl) {
            try {
              _audioEl.pause();
            } catch (e) { /* ignore */ }
          }
        });
      } else {
        _audioEl.volume = 0;
      }
    }
  }

  function setStoryReading(active) {
    const next = Boolean(active);
    if (_storyReading === next) return;
    _storyReading = next;
    syncPlayback();
  }

  function setMuted(muted) {
    _userMuted = Boolean(muted);
    saveMuted();
    syncButtons();
    syncPlayback();
  }

  function toggle() {
    setMuted(!_userMuted);
    return !_userMuted;
  }

  function handleFirstGesture() {
    if (!_pendingGesture) return;
    if (shouldPlayNow()) {
      _pendingGesture = false;
      syncPlayback();
    }
  }

  function init(opts) {
    _audioEl = (opts && opts.audioEl) || document.getElementById('bgmAudioEl');
    if (opts && typeof opts.getTitle === 'function') _getTitle = opts.getTitle;
    _userMuted = loadMuted();

    if (_audioEl) {
      _audioEl.loop = true;
      _audioEl.volume = 0;
    }

    document.querySelectorAll('[data-bgm-toggle]').forEach((btn) => {
      if (btn.dataset.bgmWired === '1') return;
      btn.dataset.bgmWired = '1';
      btn.addEventListener('click', () => {
        toggle();
      });
    });

    window.addEventListener('pointerdown', handleFirstGesture, { capture: true, passive: true });
    window.addEventListener('keydown', handleFirstGesture, { capture: true });
    document.addEventListener('visibilitychange', () => syncPlayback());

    syncButtons();
    syncPlayback();
  }

  window.CityTalesBGM = {
    init,
    setStoryReading,
    toggle,
    setMuted,
    isMuted: () => _userMuted,
    isPlaying: () => Boolean(_audioEl && !_audioEl.paused),
    isStoryReading: () => _storyReading,
    syncButtons,
    getState: () => ({
      muted: _userMuted,
      storyReading: _storyReading,
      playing: Boolean(_audioEl && !_audioEl.paused),
      pendingGesture: _pendingGesture,
      volume: _audioEl ? Number(_audioEl.volume.toFixed(3)) : 0,
      currentTime: _audioEl ? Number(_audioEl.currentTime.toFixed(2)) : 0
    })
  };
})();

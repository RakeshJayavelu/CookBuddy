/* Cook Buddy — hands-free voice cooking companion (frontend). */
(() => {
  "use strict";

  // ------------------------------------------------------------------
  // Constants & state
  // ------------------------------------------------------------------
  const PHASE = {
    DISCOVERY: "DISCOVERY",
    PREP: "PREP",
    ACTIVE_STEP: "ACTIVE_STEP",
    WAITING_TIMER: "WAITING_TIMER",
    QUALITY_CHECK: "QUALITY_CHECK",
    COMPLETED: "COMPLETED",
  };

  const state = {
    phase: PHASE.DISCOVERY,
    servings: 2,
    recipe: null,
    stepIndex: 0,
    stepToken: 0,
    muted: false,
    speaking: false,
    busy: false,
    apiStatus: { tavily_configured: false, llm_configured: false, stt_configured: false },
    demoMode: false,
    fallbackRecipes: [],
    timer: { active: false, running: false, remaining: 0, total: 0, endAt: 0, intervalId: null, done: false },
  };

  const $ = (id) => document.getElementById(id);
  const el = {
    statusBadge: $("statusBadge"),
    drawerToggle: $("drawerToggle"),
    drawer: $("drawer"),
    drawerClose: $("drawerClose"),
    drawerBackdrop: $("drawerBackdrop"),
    drawerMeta: $("drawerMeta"),
    drawerList: $("drawerList"),
    orb: $("orb"),
    orbLabel: $("orbLabel"),
    transcript: $("transcript"),
    banner: $("banner"),
    keyBanner: $("keyBanner"),
    micBig: $("micBig"),
    servMinus: $("servMinus"),
    servPlus: $("servPlus"),
    servCount: $("servCount"),
    loading: $("loading"),
    loadingText: $("loadingText"),
    prepCuisine: $("prepCuisine"),
    prepTitle: $("prepTitle"),
    prepMeta: $("prepMeta"),
    prepList: $("prepList"),
    startCooking: $("startCooking"),
    newDishPrep: $("newDishPrep"),
    stepProgress: $("stepProgress"),
    dishName: $("dishName"),
    progressBar: $("progressBar"),
    stepText: $("stepText"),
    timerBox: $("timerBox"),
    timerDisplay: $("timerDisplay"),
    timerStatus: $("timerStatus"),
    skipTimer: $("skipTimer"),
    qcBox: $("qcBox"),
    qcText: $("qcText"),
    btnRepeat: $("btnRepeat"),
    btnPause: $("btnPause"),
    btnNext: $("btnNext"),
    doneText: $("doneText"),
    newDish: $("newDish"),
    muteBtn: $("muteBtn"),
    muteIcon: $("muteIcon"),
    muteText: $("muteText"),
    textForm: $("textForm"),
    textInput: $("textInput"),
  };

  // ------------------------------------------------------------------
  // Helpers
  // ------------------------------------------------------------------
  const NUMBER_WORDS = {
    one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8,
    nine: 9, ten: 10, eleven: 11, twelve: 12, fifteen: 15, twenty: 20,
  };

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function normalize(text) {
    return text.toLowerCase().replace(/[^a-z0-9\s']/g, " ").replace(/\s+/g, " ").trim();
  }

  function fmtClock(seconds) {
    const s = Math.max(0, Math.ceil(seconds));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const sec = s % 60;
    const mm = String(m).padStart(2, "0");
    const ss = String(sec).padStart(2, "0");
    return h > 0 ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
  }

  function spokenDuration(seconds) {
    const s = Math.round(seconds);
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const sec = s % 60;
    const parts = [];
    if (h) parts.push(`${h} hour${h > 1 ? "s" : ""}`);
    if (m) parts.push(`${m} minute${m > 1 ? "s" : ""}`);
    if (sec && !h) parts.push(`${sec} second${sec > 1 ? "s" : ""}`);
    return parts.join(" and ") || "a few seconds";
  }

  const FRACTIONS = [
    [0.125, "⅛"], [0.25, "¼"], [0.333, "⅓"], [0.5, "½"], [0.667, "⅔"], [0.75, "¾"],
  ];

  function fmtAmount(amount) {
    if (!amount) return "";
    const whole = Math.floor(amount);
    const frac = amount - whole;
    if (frac < 0.06) return String(whole);
    for (const [v, sym] of FRACTIONS) {
      if (Math.abs(frac - v) < 0.04) return whole ? `${whole}${sym}` : sym;
    }
    return String(Math.round(amount * 100) / 100);
  }

  function ingredientLabel(ing) {
    const amt = fmtAmount(ing.amount);
    if (!amt) return { amt: ing.unit || "to taste", name: ing.name };
    return { amt: `${amt} ${ing.unit || ""}`.trim(), name: ing.name };
  }

  function spokenAmount(ing) {
    if (!ing.amount) return `${ing.name}, ${ing.unit || "to taste"}`;
    const whole = Math.floor(ing.amount);
    const frac = ing.amount - whole;
    let num;
    if (frac < 0.06) num = String(whole);
    else if (Math.abs(frac - 0.5) < 0.04) num = whole ? `${whole} and a half` : "half";
    else if (Math.abs(frac - 0.25) < 0.04) num = whole ? `${whole} and a quarter` : "a quarter";
    else if (Math.abs(frac - 0.75) < 0.04) num = whole ? `${whole} and three quarters` : "three quarters";
    else num = String(Math.round(ing.amount * 100) / 100);
    return `${num} ${ing.unit || ""} ${ing.name}`.replace(/\s+/g, " ").trim();
  }

  function currentStep() {
    return state.recipe ? state.recipe.steps[state.stepIndex] : null;
  }

  // ------------------------------------------------------------------
  // UI rendering
  // ------------------------------------------------------------------
  function showScreen(phase) {
    const map = {
      [PHASE.DISCOVERY]: "screen-discovery",
      [PHASE.PREP]: "screen-prep",
      [PHASE.ACTIVE_STEP]: "screen-active",
      [PHASE.WAITING_TIMER]: "screen-active",
      [PHASE.QUALITY_CHECK]: "screen-active",
      [PHASE.COMPLETED]: "screen-completed",
    };
    document.querySelectorAll(".screen").forEach((s) => s.classList.remove("active"));
    $(map[phase]).classList.add("active");
  }

  function setPhase(phase) {
    state.phase = phase;
    showScreen(phase);
    updateOrb();
    renderStep();
  }

  function updateOrb() {
    let cls = "idle";
    let label = "IDLE";
    if (state.speaking) { cls = "speaking"; label = "SPEAKING"; }
    else if (state.busy) { cls = "thinking"; label = "THINKING"; }
    else if (state.phase === PHASE.QUALITY_CHECK) { cls = "quality_check"; label = listening.active ? "QUALITY CHECK · LISTENING" : "QUALITY CHECK"; }
    else if (state.phase === PHASE.WAITING_TIMER && state.timer.running) { cls = "waiting_timer"; label = "WAITING · TIMER"; }
    else if (listening.active) { cls = "listening"; label = "LISTENING"; }
    else if (state.muted) { label = "MIC OFF"; }
    el.orb.className = `orb state-${cls}`;
    el.orbLabel.textContent = label;
  }

  function showBanner(message, kind = "error", autoHideMs = 0) {
    el.banner.textContent = message;
    el.banner.className = `banner${kind === "warn" ? " banner-warn" : kind === "info" ? " banner-info" : ""}`;
    el.banner.hidden = false;
    clearTimeout(showBanner._t);
    if (autoHideMs) showBanner._t = setTimeout(hideBanner, autoHideMs);
  }

  function hideBanner() {
    el.banner.hidden = true;
  }

  function setTranscript(text, isUser = true) {
    el.transcript.textContent = text ? (isUser ? `“${text}”` : text) : "";
  }

  function setBusy(busy, text) {
    state.busy = busy;
    el.loading.hidden = !(busy && state.phase === PHASE.DISCOVERY);
    if (text) el.loadingText.textContent = text;
    el.micBig.disabled = busy;
    updateOrb();
  }

  function renderServings() {
    el.servCount.textContent = state.servings;
  }

  function renderIngredients(listEl, withCheckboxes) {
    listEl.innerHTML = "";
    if (!state.recipe) return;
    state.recipe.ingredients.forEach((ing, i) => {
      const { amt, name } = ingredientLabel(ing);
      const li = document.createElement("li");
      if (withCheckboxes) {
        const id = `ing-${i}`;
        li.innerHTML = `<input type="checkbox" id="${id}" /><span class="amt">${escapeHtml(amt)}</span><span class="name">${escapeHtml(name)}</span>`;
        li.addEventListener("click", (e) => {
          const cb = li.querySelector("input");
          if (e.target !== cb) cb.checked = !cb.checked;
          li.classList.toggle("checked", cb.checked);
        });
      } else {
        li.innerHTML = `<span class="amt">${escapeHtml(amt)}</span><span class="name">${escapeHtml(name)}</span>`;
      }
      listEl.appendChild(li);
    });
  }

  function renderRecipe() {
    const r = state.recipe;
    el.prepCuisine.textContent = r.cuisine || "Recipe";
    el.prepTitle.textContent = r.title;
    el.prepMeta.textContent = `Serves ${r.servings} · ${r.ingredients.length} ingredients · ${r.steps.length} steps`;
    renderIngredients(el.prepList, true);
    el.drawerMeta.textContent = `${r.title} — serves ${r.servings}`;
    renderIngredients(el.drawerList, false);
    el.drawerToggle.disabled = false;
    el.dishName.textContent = r.title;
  }

  function renderStep() {
    const step = currentStep();
    if (!step) return;
    const total = state.recipe.steps.length;
    el.stepProgress.textContent = `Step ${state.stepIndex + 1} of ${total}`;
    el.progressBar.style.width = `${((state.stepIndex + 1) / total) * 100}%`;
    el.stepText.textContent = step.instruction;

    const t = state.timer;
    el.timerBox.hidden = !t.active;
    if (t.active) renderTimer();

    const showQc = state.phase === PHASE.QUALITY_CHECK && step.quality_check_question;
    el.qcBox.hidden = !showQc;
    if (showQc) el.qcText.textContent = step.quality_check_question;

    el.btnPause.textContent = t.active && !t.done ? (t.running ? "⏸ Pause" : "▶ Resume") : state.muted ? "🎙️ Unmute" : "⏸ Pause";
    el.btnNext.textContent = state.stepIndex + 1 >= total ? "Finish ✓" : "Next Step ➜";
  }

  function renderTimer() {
    const t = state.timer;
    el.timerDisplay.textContent = fmtClock(t.remaining);
    el.timerDisplay.classList.toggle("paused", t.active && !t.running && !t.done);
    el.timerDisplay.classList.toggle("done", t.done);
    el.timerStatus.textContent = t.done ? "Time's up!" : t.running ? "Timer running — I'll speak up when it's done" : "Timer paused";
    el.skipTimer.hidden = t.done;
  }

  function openDrawer(open) {
    el.drawer.classList.toggle("open", open);
    el.drawer.setAttribute("aria-hidden", String(!open));
    el.drawerToggle.setAttribute("aria-expanded", String(open));
    el.drawerBackdrop.hidden = !open;
  }

  // ------------------------------------------------------------------
  // Text-to-speech (edge-tts via /api/tts, fallback speechSynthesis)
  // ------------------------------------------------------------------
  let speechChain = Promise.resolve();
  let speechGeneration = 0;
  let stopCurrentSpeech = null;

  function speak(text) {
    if (!text) return speechChain;
    const gen = speechGeneration;
    speechChain = speechChain.then(() => (gen === speechGeneration ? speakNow(text) : undefined)).catch(() => {});
    return speechChain;
  }

  async function speakNow(text) {
    const gen = speechGeneration;
    state.speaking = true;
    syncListening();
    updateOrb();
    setTranscript(text, false);
    try {
      await playCloudTTS(text, gen);
    } catch (_) {
      if (gen === speechGeneration) await browserSpeak(text);
    } finally {
      stopCurrentSpeech = null;
      state.speaking = false;
      // Keep the mic closed briefly so it can't catch the tail of our own voice,
      // and so back-to-back replies don't reopen it between sentences.
      listening.resumeAt = Date.now() + MIC_RESUME_DELAY_MS;
      updateOrb();
      setTimeout(syncListening, MIC_RESUME_DELAY_MS + 20);
    }
  }

  async function playCloudTTS(text, gen) {
    const res = await fetch("/api/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    if (!res.ok) throw new Error(`tts ${res.status}`);
    const blob = await res.blob();
    if (gen !== speechGeneration) return; // stopped while audio was loading
    const url = URL.createObjectURL(blob);
    try {
      await new Promise((resolve, reject) => {
        const audio = new Audio(url);
        stopCurrentSpeech = () => { audio.pause(); resolve(); };
        audio.onended = () => resolve();
        audio.onerror = () => reject(new Error("audio error"));
        audio.play().catch(reject);
      });
    } finally {
      URL.revokeObjectURL(url);
    }
  }

  function browserSpeak(text) {
    return new Promise((resolve) => {
      if (!("speechSynthesis" in window)) return resolve();
      const u = new SpeechSynthesisUtterance(text);
      u.lang = "en-IN";
      u.rate = 1;
      const voices = window.speechSynthesis.getVoices();
      const v = voices.find((x) => /en-IN/i.test(x.lang)) || voices.find((x) => /^en/i.test(x.lang));
      if (v) u.voice = v;
      const safety = setTimeout(resolve, Math.max(4000, text.length * 110));
      const done = () => { clearTimeout(safety); resolve(); };
      u.onend = done;
      u.onerror = done;
      stopCurrentSpeech = () => { window.speechSynthesis.cancel(); done(); };
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(u);
    });
  }

  function stopSpeaking() {
    speechGeneration += 1;
    if (stopCurrentSpeech) stopCurrentSpeech();
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
  }

  function chime() {
    try {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return;
      const ctx = chime.ctx || (chime.ctx = new Ctx());
      [660, 880, 1320].forEach((freq, i) => {
        const o = ctx.createOscillator();
        const g = ctx.createGain();
        o.type = "sine";
        o.frequency.value = freq;
        const t0 = ctx.currentTime + i * 0.18;
        g.gain.setValueAtTime(0.0001, t0);
        g.gain.exponentialRampToValueAtTime(0.25, t0 + 0.02);
        g.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.35);
        o.connect(g).connect(ctx.destination);
        o.start(t0);
        o.stop(t0 + 0.4);
      });
    } catch (_) { /* audio not available */ }
  }

  // ------------------------------------------------------------------
  // Speech recognition (Web Speech API, fallback: record -> /api/stt)
  // ------------------------------------------------------------------
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const MIC_RESUME_DELAY_MS = 700;
  const listening = { rec: null, active: false, starting: false, wanted: false, restartTimer: null, failures: 0, resumeAt: 0 };
  let mediaRecorder = null;

  function initRecognition() {
    if (!SR) return;
    const rec = new SR();
    rec.lang = "en-IN";
    rec.continuous = true;
    rec.interimResults = true;
    rec.maxAlternatives = 1;

    rec.onstart = () => {
      listening.starting = false;
      listening.active = true;
      // Speech may have begun while the mic was still starting up: close it again.
      if (!shouldListen()) { try { rec.abort(); } catch (_) { /* ignore */ } }
      updateOrb();
    };
    rec.onend = () => {
      listening.starting = false;
      listening.active = false;
      updateOrb();
      clearTimeout(listening.restartTimer);
      const delay = Math.min(250 * 2 ** listening.failures, 5000);
      listening.restartTimer = setTimeout(syncListening, delay);
    };
    rec.onerror = (e) => {
      if (e.error === "not-allowed" || e.error === "service-not-allowed") {
        listening.wanted = false;
        showBanner("Microphone access was blocked. Allow mic access in the browser, or type commands in the box below.", "warn");
      } else if (e.error === "network" || e.error === "audio-capture") {
        listening.failures = Math.min(listening.failures + 1, 5);
      }
    };
    rec.onresult = (e) => {
      listening.failures = 0;
      let interim = "";
      let finalText = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const r = e.results[i];
        if (r.isFinal) finalText += r[0].transcript;
        else interim += r[0].transcript;
      }
      // Never act on anything heard while (or just after) Cook Buddy was talking.
      if (state.speaking || Date.now() < listening.resumeAt) return;
      if (interim) setTranscript(interim.trim());
      if (finalText.trim()) handleUtterance(finalText.trim());
    };
    listening.rec = rec;
  }

  function shouldListen() {
    return listening.wanted && !state.muted && !state.speaking && Date.now() >= listening.resumeAt;
  }

  function syncListening() {
    const rec = listening.rec;
    if (!rec) return;
    const on = listening.active || listening.starting;
    if (shouldListen() && !on) {
      listening.starting = true;
      try { rec.start(); } catch (_) { listening.starting = false; }
    } else if (!shouldListen() && on) {
      try { rec.abort(); } catch (_) { /* ignore */ }
    }
  }

  function enableHandsFree() {
    unlockAudio();
    if (!SR) return false;
    listening.wanted = true;
    if (state.muted) setMuted(false);
    syncListening();
    return true;
  }

  async function toggleRecording() {
    unlockAudio();
    if (mediaRecorder && mediaRecorder.state === "recording") {
      mediaRecorder.stop();
      return;
    }
    if (!state.apiStatus.stt_configured) {
      showBanner("Hands-free voice needs Chrome or Edge. Alternatively set GROQ_API_KEY or OPENAI_API_KEY for Whisper speech-to-text. You can always type below.", "warn");
      return;
    }
    if (!navigator.mediaDevices || !window.MediaRecorder) {
      showBanner("This browser cannot record audio. Please type your commands below.", "warn");
      return;
    }
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (_) {
      showBanner("Microphone access was blocked. Type your commands below instead.", "warn");
      return;
    }
    const chunks = [];
    mediaRecorder = new MediaRecorder(stream);
    mediaRecorder.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
    mediaRecorder.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop());
      listening.active = false;
      el.micBig.classList.remove("recording");
      updateOrb();
      const blob = new Blob(chunks, { type: mediaRecorder.mimeType || "audio/webm" });
      const form = new FormData();
      form.append("file", blob, "speech.webm");
      try {
        const res = await fetch("/api/stt", { method: "POST", body: form });
        const data = await res.json();
        if (!res.ok || data.error) throw new Error(data.message || "Transcription failed");
        if (data.text) handleUtterance(data.text);
      } catch (err) {
        showBanner(err.message, "error", 6000);
      }
    };
    mediaRecorder.start();
    listening.active = true;
    el.micBig.classList.add("recording");
    updateOrb();
    setTranscript("Listening… tap again to send", false);
    setTimeout(() => { if (mediaRecorder && mediaRecorder.state === "recording") mediaRecorder.stop(); }, 10000);
  }

  let audioUnlocked = false;
  function unlockAudio() {
    if (audioUnlocked) return;
    audioUnlocked = true;
    try {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (Ctx) {
        chime.ctx = chime.ctx || new Ctx();
        chime.ctx.resume();
      }
    } catch (_) { /* ignore */ }
    if ("speechSynthesis" in window) window.speechSynthesis.getVoices();
  }

  function setMuted(muted) {
    state.muted = muted;
    el.muteBtn.classList.toggle("muted", muted);
    el.muteBtn.setAttribute("aria-pressed", String(muted));
    el.muteIcon.textContent = muted ? "🔇" : "🎙️";
    el.muteText.textContent = muted ? "Mic Off" : "Mic On";
    if (muted) stopSpeaking();
    syncListening();
    updateOrb();
    renderStep();
  }

  // ------------------------------------------------------------------
  // API
  // ------------------------------------------------------------------
  async function api(path, body) {
    let res;
    try {
      res = await fetch(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
    } catch (_) {
      const err = new Error("Cannot reach the Cook Buddy server.");
      err.code = "network";
      throw err;
    }
    let data;
    try {
      data = await res.json();
    } catch (_) {
      data = { error: "bad_response", message: `Server error (${res.status}).` };
    }
    if (!res.ok || data.error) {
      const message = data.message || (Array.isArray(data.detail) ? "Invalid request." : `Server error (${res.status}).`);
      const err = new Error(message);
      err.code = data.error || "http_error";
      throw err;
    }
    return data;
  }

  function menuSentence() {
    const r = state.fallbackRecipes;
    if (!r.length) return "";
    return r.length === 1 ? r[0] : `${r.slice(0, -1).join(", ")}, or ${r[r.length - 1]}`;
  }

  function askWhichRecipe() {
    speak(`I'm in demo mode with my built-in recipes. I can help you cook ${menuSentence()}. Which one would you like?`);
  }

  function renderQuickPicks() {
    const box = $("quickPicks");
    box.innerHTML = "";
    box.hidden = !state.demoMode || !state.fallbackRecipes.length;
    if (box.hidden) return;
    const label = document.createElement("span");
    label.className = "chips-label";
    label.textContent = "Built-in recipes — tap one or say its name";
    box.appendChild(label);
    state.fallbackRecipes.forEach((title) => {
      const b = document.createElement("button");
      b.className = "chip";
      b.textContent = title;
      b.addEventListener("click", () => {
        unlockAudio();
        if (SR) enableHandsFree();
        if (!state.busy) searchRecipe(title);
      });
      box.appendChild(b);
    });
    $("micHint").textContent = `e.g. “${state.fallbackRecipes[0]} for 2”`;
  }

  function handleApiError(err) {
    if (err.code === "not_in_menu") {
      showBanner(err.message, "info", 9000);
      speak(err.message);
      return;
    }
    if (err.code === "key_not_set") {
      showBanner(err.message, "warn");
      speak("API key not set. Add your Tavily and AI keys to the env file to use this feature.");
    } else {
      showBanner(err.message, "error", 9000);
      speak("Sorry, something went wrong. Please try again.");
    }
  }

  async function loadStatus() {
    try {
      const res = await fetch("/api/status");
      state.apiStatus = await res.json();
    } catch (_) {
      state.apiStatus = { tavily_configured: false, llm_configured: false, stt_configured: false };
    }
    state.demoMode = state.apiStatus.mode === "demo_fallback";
    state.fallbackRecipes = state.apiStatus.fallback_recipes || [];
    el.statusBadge.textContent = state.demoMode ? "Demo Mode — API keys not set" : "AI Ready";
    el.statusBadge.className = `badge ${state.demoMode ? "badge-warn" : "badge-ok"}`;
    el.statusBadge.title = state.demoMode ? "Using built-in recipes and rule-based coaching. Add API keys to .env for live AI." : "";
    el.keyBanner.hidden = true; // demo mode replaces the "key not set" banner
    renderQuickPicks();
    if (!SR) {
      el.muteIcon.textContent = "🎙️";
      el.muteText.textContent = "Tap to Talk";
    }
  }

  // ------------------------------------------------------------------
  // Recipe discovery
  // ------------------------------------------------------------------
  function extractServings(text) {
    const t = normalize(text);
    const m =
      t.match(/\bfor\s+(\d{1,2}|[a-z]+)\s*(people|persons|person|servings|serving|of us|guests|members)?\b/) ||
      t.match(/\b(\d{1,2}|[a-z]+)\s+(people|persons|servings|guests)\b/) ||
      t.match(/\bserves?\s+(\d{1,2}|[a-z]+)\b/);
    if (!m) return null;
    const raw = m[1];
    const n = /^\d+$/.test(raw) ? parseInt(raw, 10) : NUMBER_WORDS[raw];
    return n && n > 0 && n <= 50 ? n : null;
  }

  async function searchRecipe(query) {
    const servings = extractServings(query);
    if (servings) {
      state.servings = servings;
      renderServings();
    }
    hideBanner();
    if (state.demoMode) {
      setBusy(true, `Opening the built-in recipe for ${state.servings}…`);
    } else {
      setBusy(true, `Searching the web for the best “${query}” recipe for ${state.servings}…`);
      speak(`Great choice! Let me find the best ${query} recipe for ${state.servings}.`);
    }
    try {
      const recipe = await api("/api/recipe", { query, servings: state.servings });
      state.recipe = recipe;
      state.stepIndex = 0;
      renderRecipe();
      setBusy(false);
      setPhase(PHASE.PREP);
      speak(
        `I found ${recipe.title}, scaled for ${recipe.servings}. You'll need ${recipe.ingredients.length} ingredients, and there are ${recipe.steps.length} steps. ` +
          `Gather everything on the checklist. Say ingredients to hear the list, or say start when you're ready.`
      );
    } catch (err) {
      setBusy(false);
      handleApiError(err);
    }
  }

  function resetToDiscovery() {
    stopSpeaking();
    clearTimer();
    state.recipe = null;
    state.stepIndex = 0;
    state.stepToken += 1;
    el.drawerToggle.disabled = true;
    openDrawer(false);
    hideBanner();
    setTranscript("");
    releaseWakeLock();
    setPhase(PHASE.DISCOVERY);
  }

  function readIngredients() {
    if (!state.recipe) return;
    openDrawer(true);
    const list = state.recipe.ingredients.map(spokenAmount).join(". ");
    speak(`For ${state.recipe.servings} servings you need: ${list}.`);
  }

  // ------------------------------------------------------------------
  // Cooking flow
  // ------------------------------------------------------------------
  function startCooking() {
    if (!state.recipe) return;
    enableHandsFree();
    requestWakeLock();
    goToStep(0);
  }

  function goToStep(index) {
    clearTimer();
    stopSpeaking();
    state.stepToken += 1;
    const token = state.stepToken;
    const steps = state.recipe.steps;
    if (index >= steps.length) {
      completeRecipe();
      return;
    }
    state.stepIndex = index;
    setPhase(PHASE.ACTIVE_STEP);
    const step = steps[index];
    let text = `Step ${index + 1} of ${steps.length}. ${step.instruction}`;
    if (step.duration_seconds > 0) {
      text += ` I'm starting a ${spokenDuration(step.duration_seconds)} timer, and I'll let you know when it's done.`;
    } else if (index + 1 < steps.length) {
      text += " Say next when you're done.";
    }
    speak(text).then(() => {
      if (token !== state.stepToken) return;
      if (step.duration_seconds > 0 && state.phase === PHASE.ACTIVE_STEP) startTimer(step.duration_seconds);
    });
  }

  function completeRecipe() {
    clearTimer();
    state.stepToken += 1;
    setPhase(PHASE.COMPLETED);
    el.doneText.textContent = `${state.recipe.title} is ready. Enjoy every bite!`;
    releaseWakeLock();
    chime();
    speak(`And that's it! Your ${state.recipe.title} is ready. Enjoy your meal! Say a new dish anytime to cook something else.`);
  }

  function repeatStep() {
    const step = currentStep();
    if (!step) return;
    stopSpeaking();
    if (state.phase === PHASE.QUALITY_CHECK && step.quality_check_question) {
      speak(step.quality_check_question);
    } else {
      speak(`Step ${state.stepIndex + 1}. ${step.instruction}`);
    }
  }

  // ---- Smart timer ----
  function startTimer(seconds) {
    const t = state.timer;
    clearInterval(t.intervalId);
    t.active = true;
    t.running = true;
    t.done = false;
    t.total = seconds;
    t.remaining = seconds;
    t.endAt = Date.now() + seconds * 1000;
    t.intervalId = setInterval(tickTimer, 250);
    setPhase(PHASE.WAITING_TIMER);
  }

  function tickTimer() {
    const t = state.timer;
    if (!t.running) return;
    t.remaining = Math.max(0, (t.endAt - Date.now()) / 1000);
    renderTimer();
    if (t.remaining <= 0) onTimerDone();
  }

  function pauseTimer() {
    const t = state.timer;
    if (!t.active || !t.running) return false;
    t.remaining = Math.max(0, (t.endAt - Date.now()) / 1000);
    t.running = false;
    clearInterval(t.intervalId);
    renderStep();
    updateOrb();
    return true;
  }

  function resumeTimer() {
    const t = state.timer;
    if (!t.active || t.running || t.done) return false;
    t.running = true;
    t.endAt = Date.now() + t.remaining * 1000;
    t.intervalId = setInterval(tickTimer, 250);
    renderStep();
    updateOrb();
    return true;
  }

  function skipTimer() {
    const t = state.timer;
    if (!t.active || t.done) return false;
    t.remaining = 0;
    t.running = true;
    onTimerDone();
    return true;
  }

  function clearTimer() {
    const t = state.timer;
    clearInterval(t.intervalId);
    Object.assign(t, { active: false, running: false, remaining: 0, total: 0, endAt: 0, intervalId: null, done: false });
  }

  function onTimerDone() {
    const t = state.timer;
    clearInterval(t.intervalId);
    t.running = false;
    t.done = true;
    t.remaining = 0;
    chime();
    const step = currentStep();
    if (step && step.quality_check_question) {
      setPhase(PHASE.QUALITY_CHECK);
      speak(`Time's up! ${step.quality_check_question}`);
    } else {
      setPhase(PHASE.ACTIVE_STEP);
      const token = state.stepToken;
      speak("Time's up! Let's move on.").then(() => {
        if (token === state.stepToken) goToStep(state.stepIndex + 1);
      });
    }
  }

  // ---- Coach ----
  async function askCoach(message) {
    if (!state.recipe) return;
    const token = state.stepToken;
    const awaiting = state.phase === PHASE.QUALITY_CHECK;
    setBusy(true);
    try {
      const resp = await api("/api/coach", {
        recipe: state.recipe,
        current_step: state.stepIndex,
        user_message: message,
        awaiting_quality_check: awaiting,
      });
      setBusy(false);
      if (token !== state.stepToken) return; // user moved on while we were thinking
      applyCoach(resp);
    } catch (err) {
      setBusy(false);
      handleApiError(err);
    }
  }

  function applyCoach(resp) {
    if (state.phase === PHASE.PREP) {
      if (resp.action === "advance") {
        speak(resp.reply).then(startCooking);
      } else {
        speak(resp.reply);
      }
      return;
    }
    if (resp.action === "advance") {
      const token = state.stepToken;
      speak(resp.reply).then(() => {
        if (token === state.stepToken) goToStep(state.stepIndex + 1);
      });
    } else if (resp.action === "extend_timer") {
      const extra = Math.max(10, parseInt(resp.extra_seconds, 10) || 60);
      const t = state.timer;
      if (t.active && t.running) {
        t.endAt += extra * 1000;
        t.total += extra;
        renderTimer();
      } else {
        startTimer(extra);
      }
      speak(resp.reply);
    } else {
      speak(resp.reply);
    }
  }

  // ------------------------------------------------------------------
  // Utterance routing (voice + typed)
  // ------------------------------------------------------------------
  const CMD = {
    stop: /^(stop|quiet|be quiet|shut up|stop talking|silence)$/,
    repeat: /^(repeat|repeat that|repeat step|say (that|it) again|again|come again|what was that|pardon)$/,
    next: /^(next|next step|go next|move on|skip|skip step|continue|done|i'm done|im done|finished|ok next|okay next)$/,
    pause: /^(pause|pause timer|pause the timer|stop timer|stop the timer|hold on|wait)$/,
    resume: /^(resume|resume timer|resume the timer|continue timer|unpause|start timer)$/,
    skipTimer: /^(skip timer|skip the timer|fast forward|skip wait|skip waiting)$/,
    ingredients: /^(ingredients|ingredient list|list ingredients|show ingredients|read ingredients|what do i need|what are the ingredients)$/,
    start: /^(start|ready|i'm ready|im ready|let's go|lets go|let's start|lets start|start cooking|begin|go|yes start)$/,
    newDish: /^(new dish|new recipe|start over|restart|cancel|something else|cook something else|change dish)$/,
    yes: /^(yes|yeah|yep|yup|ya|haan|yes it is|yes they are|yes it has|yes they have|it is|they are|looks good|looks done|looks ready|it's ready|its ready|perfect|all good|good to go)$/,
    no: /^(no|nope|nah|not yet|no not yet|not really|still raw|still pale|needs more time|need more time|more time)$/,
    // Acknowledgements and noise: never worth a recipe search or an AI call.
    filler: /^(ok|okay|k|hmm+|mm+|um+|uh+|ah+|oh|huh|right|alright|all right|cool|nice|wow|ha|haha|thanks|thank you|hello|hi|hey|so|and|the|a)$/,
  };

  function matchCommand(text) {
    const t = normalize(text).replace(/^(hey |ok |okay )?(cook buddy |buddy )?/, "").replace(/ please$/, "").trim();
    for (const [name, re] of Object.entries(CMD)) {
      if (re.test(t)) return name;
    }
    return null;
  }

  function handleUtterance(rawText) {
    const text = rawText.trim();
    if (!text) return;
    setTranscript(text);
    const cmd = matchCommand(text);

    if (cmd === "stop") { stopSpeaking(); return; }
    if (cmd === "filler") return; // e.g. "okay", "hmm": don't act on it
    if (state.busy) {
      showBanner("Still working on your last request…", "info", 2500);
      return;
    }

    switch (state.phase) {
      case PHASE.DISCOVERY:
        if (state.demoMode && (cmd || /\b(menu|options|recipes|what can you (cook|make)|what do you have|help)\b/.test(normalize(text)))) {
          askWhichRecipe();
          return;
        }
        if (cmd && cmd !== "start") { speak("Tell me a dish you'd like to cook, for example, paneer butter masala for four."); return; }
        if (cmd === "start") { speak("Sure! What would you like to cook?"); return; }
        searchRecipe(text);
        return;

      case PHASE.PREP:
        if (cmd === "start" || cmd === "next" || cmd === "yes") { startCooking(); return; }
        if (cmd === "ingredients") { readIngredients(); return; }
        if (cmd === "repeat") { readIngredients(); return; }
        if (cmd === "newDish") { resetToDiscovery(); speak("No problem. What would you like to cook instead?"); return; }
        askCoach(text);
        return;

      case PHASE.ACTIVE_STEP:
      case PHASE.WAITING_TIMER:
      case PHASE.QUALITY_CHECK:
        if (cmd === "repeat") { repeatStep(); return; }
        if (cmd === "next") { goToStep(state.stepIndex + 1); return; }
        // Quick yes/no answers to the quality check: handled instantly, no AI round-trip.
        if (state.phase === PHASE.QUALITY_CHECK && cmd === "yes") {
          const token = state.stepToken;
          speak("Perfect, let's keep going.").then(() => { if (token === state.stepToken) goToStep(state.stepIndex + 1); });
          return;
        }
        if (state.phase === PHASE.QUALITY_CHECK && cmd === "no") {
          startTimer(60);
          speak("No problem. I'll give it another minute and check back with you.");
          return;
        }
        // "Ready" / "yes" after an instruction with no timer means the step is done.
        if (state.phase === PHASE.ACTIVE_STEP && !state.timer.active && (cmd === "start" || cmd === "yes")) {
          goToStep(state.stepIndex + 1);
          return;
        }
        if (cmd === "ingredients") { readIngredients(); return; }
        if (cmd === "skipTimer") { if (!skipTimer()) speak("There's no timer running right now."); return; }
        if (cmd === "pause") {
          if (pauseTimer()) speak("Timer paused. Say resume when you're ready.");
          else speak("There's no timer running right now.");
          return;
        }
        if (cmd === "resume" || (cmd === "start" && state.timer.active && !state.timer.running && !state.timer.done)) {
          if (resumeTimer()) speak("Timer resumed.");
          else speak("There's no paused timer.");
          return;
        }
        if (cmd === "newDish") { resetToDiscovery(); speak("Okay, let's cook something else. What dish would you like?"); return; }
        askCoach(text);
        return;

      case PHASE.COMPLETED:
        if (cmd === "newDish" || cmd === "start") { resetToDiscovery(); speak("What would you like to cook next?"); return; }
        if (cmd) { speak("Your dish is done! Tell me another dish to cook."); return; }
        resetToDiscovery();
        searchRecipe(text);
        return;
    }
  }

  // ------------------------------------------------------------------
  // Screen wake lock (keeps the display on while cooking)
  // ------------------------------------------------------------------
  let wakeLock = null;
  async function requestWakeLock() {
    try {
      if ("wakeLock" in navigator && !wakeLock) {
        wakeLock = await navigator.wakeLock.request("screen");
        wakeLock.addEventListener("release", () => { wakeLock = null; });
      }
    } catch (_) { /* not supported or denied */ }
  }
  function releaseWakeLock() {
    if (wakeLock) { wakeLock.release().catch(() => {}); wakeLock = null; }
  }
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible" && state.recipe && state.phase !== PHASE.COMPLETED && state.phase !== PHASE.PREP) {
      requestWakeLock();
    }
  });

  // ------------------------------------------------------------------
  // Event wiring
  // ------------------------------------------------------------------
  el.micBig.addEventListener("click", () => {
    hideBanner();
    if (SR) {
      enableHandsFree();
      if (state.demoMode) askWhichRecipe();
      else setTranscript("I'm listening — say a dish, e.g. “Hyderabadi Biryani for 4”", false);
    } else {
      toggleRecording();
    }
  });

  el.servMinus.addEventListener("click", () => { state.servings = Math.max(1, state.servings - 1); renderServings(); });
  el.servPlus.addEventListener("click", () => { state.servings = Math.min(50, state.servings + 1); renderServings(); });

  el.startCooking.addEventListener("click", startCooking);
  el.newDishPrep.addEventListener("click", resetToDiscovery);
  el.newDish.addEventListener("click", resetToDiscovery);

  el.btnRepeat.addEventListener("click", () => { unlockAudio(); repeatStep(); });
  el.btnNext.addEventListener("click", () => { unlockAudio(); goToStep(state.stepIndex + 1); });
  el.btnPause.addEventListener("click", () => {
    unlockAudio();
    const t = state.timer;
    if (t.active && !t.done) {
      if (t.running) pauseTimer();
      else resumeTimer();
    } else {
      setMuted(!state.muted);
      if (!state.muted) enableHandsFree();
    }
  });
  el.skipTimer.addEventListener("click", skipTimer);

  el.muteBtn.addEventListener("click", () => {
    unlockAudio();
    if (!SR) { toggleRecording(); return; }
    const willMute = !state.muted;
    setMuted(willMute);
    if (!willMute) enableHandsFree();
  });

  el.drawerToggle.addEventListener("click", () => openDrawer(!el.drawer.classList.contains("open")));
  el.drawerClose.addEventListener("click", () => openDrawer(false));
  el.drawerBackdrop.addEventListener("click", () => openDrawer(false));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") openDrawer(false); });

  el.textForm.addEventListener("submit", (e) => {
    e.preventDefault();
    unlockAudio();
    const text = el.textInput.value.trim();
    if (!text) return;
    el.textInput.value = "";
    handleUtterance(text);
  });

  // ------------------------------------------------------------------
  // Boot
  // ------------------------------------------------------------------
  initRecognition();
  renderServings();
  setPhase(PHASE.DISCOVERY);
  loadStatus();
  if ("speechSynthesis" in window) {
    window.speechSynthesis.getVoices();
    window.speechSynthesis.onvoiceschanged = () => window.speechSynthesis.getVoices();
  }
})();

/* Tinig Studio front end. Plain JavaScript, no build step. */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const state = { voices: [], languages: [], voiceId: null, quality: "balanced", history: [], dubProject: null };

/* ------------------------------------------------------------ api */
async function api(path, opts = {}) {
  const res = await fetch(path, opts);
  let data = null;
  try { data = await res.json(); } catch { /* empty body */ }
  if (!res.ok) throw new Error((data && (data.detail?.[0]?.msg || data.detail)) || `Request failed (${res.status})`);
  return data;
}
const postJSON = (path, body) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
const postForm = (path, form) => api(path, { method: "POST", body: form });

function jobLine(el) {
  el.hidden = false;
  el.classList.remove("error");
  el.innerHTML = `<span class="bar"><i></i></span><span class="msg"></span><button class="link stop" type="button">Stop</button>`;
  return {
    onStop(fn) { $(".stop", el).onclick = fn; },
    set(msg, frac) { $(".msg", el).textContent = msg; if (frac != null) $(".bar i", el).style.width = `${Math.round(frac * 100)}%`; },
    fail(msg) { el.classList.add("error"); el.innerHTML = `<span class="msg"></span>`; $(".msg", el).textContent = msg; },
    note(msg) { el.innerHTML = `<span class="msg"></span>`; $(".msg", el).textContent = msg; },
    hide() { el.hidden = true; },
  };
}

class Stopped extends Error {}

async function runJob(start, el) {
  const line = jobLine(el);
  line.set("Sending", 0.02);
  let jobId = null;
  line.onStop(async () => {
    if (!jobId) return;
    line.set("Stopping after the current part");
    try { await api(`/api/jobs/${jobId}/cancel`, { method: "POST" }); } catch { /* already finished */ }
  });
  try {
    let job = await start;
    jobId = job.id;
    while (job.status === "queued" || job.status === "running") {
      line.set(job.message, Math.max(0.03, job.progress));
      await new Promise(r => setTimeout(r, 700));
      job = await api(`/api/jobs/${job.id}`);
    }
    if (job.status === "cancelled") { line.note("Stopped. Nothing was saved."); throw new Stopped(); }
    if (job.status === "error") throw new Error(job.error);
    line.hide();
    return job.result;
  } catch (e) {
    if (!(e instanceof Stopped)) line.fail(e.message === "Failed to fetch" ? "Tinig isn't running. Start it with start.bat, then try again." : e.message);
    throw e;
  }
}

function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => t.classList.remove("show"), 2400);
}

const fmtTime = s => { s = Math.max(0, s || 0); return `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`; };
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const langName = code => state.languages.find(l => l.code === code)?.name || code || "";
const ago = ts => {
  const d = (Date.now() / 1000 - ts);
  if (d < 60) return "just now";
  if (d < 3600) return `${Math.floor(d / 60)} min ago`;
  if (d < 86400) return `${Math.floor(d / 3600)} h ago`;
  return new Date(ts * 1000).toLocaleDateString();
};

/* ------------------------------------------------------------ voiceprint */
const PRINT_HUES = ["#FFB627", "#7FD8C9", "#F59AC0", "#B9A6FF", "#8EC5FF", "#F2D27A", "#FF9472"];
function hashStr(s) { let h = 2166136261; for (const c of s) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); } return h >>> 0; }
function printSVG(voice, size = "md") {
  const id = voice?.id || "default";
  const hue = voice ? PRINT_HUES[hashStr(id) % PRINT_HUES.length] : "#7a80ab";
  let p = voice?.peaks;
  if (!p || !p.length) {
    let h = hashStr(id); p = [];
    for (let i = 0; i < 24; i++) { h = Math.imul(h ^ (h >>> 13), 1274126177) >>> 0; p.push(0.25 + (h % 1000) / 1333); }
  }
  // compress to 13 bars and mirror for a symmetric print
  const n = 13, bars = [];
  for (let i = 0; i < n; i++) {
    const a = Math.floor(i * p.length / n), b = Math.max(a + 1, Math.floor((i + 1) * p.length / n));
    bars.push(Math.max(...p.slice(a, b)));
  }
  const w = 88, h = 56, gap = 2.4, bw = (w - gap * (n - 1)) / n;
  const rects = bars.map((v, i) => {
    const shaped = 0.18 + 0.82 * v * (0.55 + 0.45 * Math.sin(Math.PI * (i + 0.5) / n));
    const bh = Math.max(4, shaped * h);
    return `<rect x="${(i * (bw + gap)).toFixed(2)}" y="${((h - bh) / 2).toFixed(2)}" width="${bw.toFixed(2)}" height="${bh.toFixed(2)}" rx="${(bw / 2).toFixed(2)}" fill="${hue}" opacity="${(0.55 + 0.45 * v).toFixed(2)}"/>`;
  }).join("");
  return `<svg class="print print-${size}" viewBox="0 0 ${w} ${h}" aria-hidden="true">${rects}</svg>`;
}
const kindLabel = v => ({ cloned: "Cloned", designed: "Designed", starter: "Starter voice" }[v.kind] || "Voice");

/* ------------------------------------------------------------ player */
const player = {
  audio: $("#pl-audio"), canvas: $("#pl-wave"), peaks: null,
  load({ url, title, sub, peaks, download }) {
    this.audio.src = url;
    this.peaks = peaks || null;
    $("#pl-title").textContent = title || "Untitled";
    $("#pl-sub").textContent = sub || "";
    $("#pl-play").disabled = false;
    const dl = $("#pl-download");
    dl.hidden = !download; if (download) dl.href = download;
    if (!this.peaks) this.computePeaks(url);
    this.draw();
    this.audio.play().catch(() => {});
  },
  async computePeaks(url) {
    try {
      const buf = await (await fetch(url)).arrayBuffer();
      const ctx = new (window.OfflineAudioContext || window.webkitOfflineAudioContext)(1, 2, 44100);
      const data = (await ctx.decodeAudioData(buf)).getChannelData(0);
      const n = 160, step = Math.floor(data.length / n) || 1, out = [];
      for (let i = 0; i < n; i++) { let m = 0; for (let j = i * step; j < (i + 1) * step && j < data.length; j += 8) m = Math.max(m, Math.abs(data[j])); out.push(m); }
      const top = Math.max(...out) || 1;
      this.peaks = out.map(v => v / top); this.draw();
    } catch { /* leave flat */ }
  },
  draw() {
    const c = this.canvas, dpr = window.devicePixelRatio || 1;
    const w = c.clientWidth, h = c.clientHeight;
    if (!w) return;
    if (c.width !== Math.round(w * dpr)) { c.width = Math.round(w * dpr); c.height = Math.round(h * dpr); }
    const g = c.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, w, h);
    const peaks = this.peaks || new Array(160).fill(0.06);
    const bars = Math.max(40, Math.floor(w / 4.5));
    const bw = w / bars;
    const prog = this.audio.duration ? this.audio.currentTime / this.audio.duration : 0;
    for (let i = 0; i < bars; i++) {
      const v = peaks[Math.floor(i * peaks.length / bars)] || 0;
      const bh = Math.max(2, v * (h - 6));
      g.fillStyle = i / bars < prog ? "#FFB627" : "#4a5288";
      const x = i * bw, y = (h - bh) / 2;
      g.beginPath(); g.roundRect ? g.roundRect(x, y, Math.max(1.5, bw - 1.6), bh, 1.5) : g.rect(x, y, bw - 1.6, bh); g.fill();
    }
  },
};
const updateTime = () => { const d = player.audio.duration; $("#pl-time").textContent = `${fmtTime(player.audio.currentTime)}${isFinite(d) ? ` / ${fmtTime(d)}` : ""}`; player.draw(); };
player.audio.addEventListener("timeupdate", updateTime);
player.audio.addEventListener("loadedmetadata", updateTime);
player.audio.addEventListener("play", () => $("#pl-play").classList.add("playing"));
player.audio.addEventListener("pause", () => $("#pl-play").classList.remove("playing"));
player.audio.addEventListener("ended", () => $("#pl-play").classList.remove("playing"));
$("#pl-play").addEventListener("click", () => player.audio.paused ? player.audio.play() : player.audio.pause());
player.canvas.addEventListener("click", e => {
  if (!player.audio.duration) return;
  const r = player.canvas.getBoundingClientRect();
  player.audio.currentTime = player.audio.duration * (e.clientX - r.left) / r.width;
});
window.addEventListener("resize", () => player.draw());
requestAnimationFrame(() => player.draw());
(function idleMeter() {
  const c = $("#rec-meter"), g = c.getContext("2d"), bw = c.width / 120;
  g.fillStyle = "#343b6b";
  for (let i = 0; i < 120; i++) g.fillRect(i * bw, c.height / 2 - 1.5, bw - 2, 3);
})();
document.addEventListener("keydown", e => {
  if (e.code === "Space" && !["INPUT", "TEXTAREA", "SELECT", "BUTTON"].includes(document.activeElement.tagName) && !$("#pl-play").disabled) {
    e.preventDefault(); $("#pl-play").click();
  }
});

const PLAY_ICON = `<svg viewBox="0 0 24 24"><path d="M8 5.5v13l10.5-6.5z" fill="currentColor"/></svg>`;

/* ------------------------------------------------------------ router */
function show(view) {
  if (!$(`#view-${view}`)) view = "speech";
  $$(".view").forEach(v => v.hidden = v.id !== `view-${view}`);
  $$(".nav a").forEach(a => { if (a.dataset.view === view) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
  $("#stage").scrollTop = 0;
  if (view === "voices") renderVoices();
  if (view === "history") loadHistory();
  if (view === "dub") renderDubVoices();
}
window.addEventListener("hashchange", () => show(location.hash.slice(1)));

/* ------------------------------------------------------------ startup */
async function init() {
  const s = await api("/api/status");
  state.languages = s.languages;
  const dev = s.device, box = $("#device");
  box.innerHTML = `<strong>${esc(dev.gpu)}</strong>${dev.vram_gb ? `${dev.vram_gb} GB graphics memory` : ""}${s.mock ? "Fake audio for testing" : ""}`;
  if (!dev.ok && !s.mock) { box.classList.add("warn"); box.insertAdjacentHTML("beforeend", "<br>Needs an NVIDIA card with 8 GB for good speed"); }
  if (dev.device === "cpu") {
    box.classList.add("warn");
    box.innerHTML = "<strong>Processor mode</strong>No NVIDIA graphics card found, so speech takes a few minutes per sentence";
    state.quality = "fast";
    $$("#quality button").forEach(x => x.setAttribute("aria-checked", String(x.dataset.value === "fast")));
    $("#cpu-note").hidden = false;
  }
  $$(".lang-select").forEach(sel => {
    const auto = sel.dataset.auto ? `<option value="">Detect automatically</option>` : "";
    sel.innerHTML = auto + state.languages.map(l => `<option value="${l.code}">${esc(l.name)}</option>`).join("");
  });
  $("#dub-to").value = "tl";
  $("#design-lang").value = "en";
  $("#clone-lang").value = "tl";
  $("#design-text").value = "Kumusta! Ito ang boses ko. Ibigay mo lang ang script at babasahin ko ito nang maayos.";
  $("#design-lang").addEventListener("change", e => {
    $("#design-text").value = e.target.value === "tl"
      ? "Kumusta! Ito ang boses ko. Ibigay mo lang ang script at babasahin ko ito nang maayos."
      : "Hi there. This is how I sound. Give me any script and I'll read it exactly the way you imagine.";
  });
  $("#design-lang").dispatchEvent(new Event("change"));
  await loadVoices();
  await loadHistory();
  show(location.hash.slice(1) || "speech");
}

/* ------------------------------------------------------------ voices data */
async function loadVoices() {
  state.voices = await api("/api/voices");
  if (state.voiceId && !state.voices.find(v => v.id === state.voiceId)) state.voiceId = null;
  if (!state.voiceId && state.voices.length) state.voiceId = state.voices[0].id;
  renderPicker();
}

function renderPicker() {
  const v = state.voices.find(x => x.id === state.voiceId);
  $("#vp-print").innerHTML = printSVG(v, "md");
  $("#vp-name").textContent = v ? v.name : "Default voice";
  $("#vp-sub").textContent = v ? `${kindLabel(v)}, ${langName(v.language)}` : "No sample, the model picks a voice";
  const menu = $("#voice-menu");
  const items = [{ id: null, name: "Default voice", sub: "No sample, the model picks a voice" },
    ...state.voices.map(x => ({ id: x.id, name: x.name, sub: `${kindLabel(x)}, ${langName(x.language)}`, v: x }))];
  menu.innerHTML = items.map(i => `<button role="option" data-id="${i.id || ""}" aria-selected="${i.id === state.voiceId}">${printSVG(i.v, "md")}<span class="vm-text"><strong>${esc(i.name)}</strong><small>${esc(i.sub)}</small></span></button>`).join("")
    + (state.voices.length ? "" : `<div class="vm-empty">Your library is empty. <a href="#voices">Add voices</a> to choose from.</div>`);
}
$("#voice-picker-btn").addEventListener("click", e => {
  const menu = $("#voice-menu"); menu.hidden = !menu.hidden;
  e.currentTarget.setAttribute("aria-expanded", String(!menu.hidden));
});
$("#voice-menu").addEventListener("click", e => {
  const b = e.target.closest("button[data-id]"); if (!b) return;
  state.voiceId = b.dataset.id || null; renderPicker();
  $("#voice-menu").hidden = true; $("#voice-picker-btn").setAttribute("aria-expanded", "false");
});
document.addEventListener("click", e => {
  if (!e.target.closest("#voice-menu") && !e.target.closest("#voice-picker-btn")) { $("#voice-menu").hidden = true; $("#voice-picker-btn").setAttribute("aria-expanded", "false"); }
});

/* ------------------------------------------------------------ text to speech */
const script = $("#script");
const savedScript = localStorageGet("tinig.script");
if (savedScript) script.value = savedScript;
function localStorageGet(k) { try { return localStorage.getItem(k); } catch { return null; } }
function localStorageSet(k, v) { try { localStorage.setItem(k, v); } catch { /* private mode */ } }
function updateCount() { $("#charcount").textContent = `${script.value.length.toLocaleString()} characters`; }
script.addEventListener("input", () => { updateCount(); localStorageSet("tinig.script", script.value); });
updateCount();

$("#speed").addEventListener("input", e => $("#speed-out").textContent = `${(+e.target.value).toFixed(2)}×`);
$("#guidance").addEventListener("input", e => $("#guidance-out").textContent = (+e.target.value).toFixed(1));
$$("#quality button").forEach(b => b.addEventListener("click", () => {
  state.quality = b.dataset.value;
  $$("#quality button").forEach(x => x.setAttribute("aria-checked", String(x === b)));
}));
$$("#style-chips button").forEach(b => b.addEventListener("click", () => { $("#style").value = b.dataset.style; }));

$("#btn-speak").addEventListener("click", async () => {
  const btn = $("#btn-speak");
  if (!script.value.trim()) { script.focus(); toast("Write some text first"); return; }
  btn.disabled = true;
  try {
    const item = await runJob(postJSON("/api/speech", {
      text: script.value, voice_id: state.voiceId, style: $("#style").value,
      speed: +$("#speed").value, quality: state.quality, guidance: +$("#guidance").value,
      closest: $("#closest").checked,
    }), $("#speech-status"));
    playItem(item);
    await loadHistory();
  } catch { /* shown in status line */ } finally { btn.disabled = false; }
});
script.addEventListener("keydown", e => { if ((e.ctrlKey || e.metaKey) && e.key === "Enter") $("#btn-speak").click(); });

function playItem(item) {
  player.load({ url: item.mp3 || item.wav, title: item.voice_name, sub: (item.text || "").slice(0, 90), peaks: item.peaks, download: item.mp3 });
}

/* ------------------------------------------------------------ history */
async function loadHistory() {
  state.history = await api("/api/history");
  const speech = state.history.filter(i => i.kind === "speech").slice(0, 5);
  renderTakes($("#recent-takes"), speech, "Your takes will show up here.");
  renderTakes($("#history-list"), state.history, "Nothing here yet. Generate speech, transcribe a file or dub a video.");
}
function renderTakes(list, items, emptyMsg) {
  if (!items.length) { list.innerHTML = `<li class="empty">${esc(emptyMsg)}</li>`; return; }
  list.innerHTML = items.map(i => {
    const kind = { speech: "Speech", transcript: "Transcript", dub: "Dub" }[i.kind] || "";
    const playable = i.mp3 || i.wav;
    const files = i.files ? Object.entries(i.files).filter(([k, v]) => v && k !== "wav" && k !== "audio").map(([k, v]) => `<a class="btn small" href="${v}" download>${k.toUpperCase()}</a>`).join("") : "";
    return `<li class="take" data-id="${i.id}">
      ${playable ? `<button class="play-sm" data-act="play" aria-label="Play">${PLAY_ICON}</button>` : `<span></span>`}
      <div class="take-text"><p>${esc(i.text || "")}</p><small>${esc(kind)}, ${esc(i.voice_name || "")}, ${fmtTime(i.duration)}, ${ago(i.created)}</small></div>
      <div class="take-actions">${files}${i.mp3 ? `<a class="btn small" href="${i.mp3}" download>MP3</a>` : ""}${i.wav && i.kind === "speech" ? `<a class="btn small" href="${i.wav}" download>WAV</a>` : ""}<button class="btn small ghost danger" data-act="del">Delete</button></div>
    </li>`;
  }).join("");
}
document.addEventListener("click", async e => {
  const b = e.target.closest(".take [data-act]"); if (!b) return;
  const id = b.closest(".take").dataset.id;
  const item = state.history.find(i => i.id === id);
  if (b.dataset.act === "play" && item) playItem(item);
  if (b.dataset.act === "del") {
    if (!confirm("Delete this from your history? The audio file is deleted too.")) return;
    await api(`/api/history/${id}`, { method: "DELETE" });
    toast("Deleted"); loadHistory();
  }
});

/* ------------------------------------------------------------ voice library */
function renderVoices() {
  const list = $("#voice-list");
  if (!state.voices.length) {
    list.innerHTML = `<li class="library-empty">
      <h3>Your library is empty</h3>
      <p>Start with six starter voices made for your content: three Filipino voices and three English ones, including a poetry reader and an ad announcer. This takes a few minutes the first time.</p>
      <button class="btn primary" id="btn-starter">Create starter voices</button>
    </li>`;
    $("#btn-starter").addEventListener("click", createStarters);
    return;
  }
  list.innerHTML = state.voices.map(v => `<li class="voice-item" data-id="${v.id}">
    ${printSVG(v, "lg")}
    <div>
      <h3>${esc(v.name)}</h3>
      <p class="kind">${kindLabel(v)}, ${esc(langName(v.language))}</p>
      ${v.description ? `<p class="desc">${esc(v.description)}</p>` : ""}
      <div class="row">
        ${v.preview_url ? `<button class="btn small" data-act="hear">Listen</button>` : ""}
        <button class="btn small" data-act="use">Use in speech</button>
      </div>
      <div class="row quiet">
        <button class="link" data-act="rename">Rename</button>
        <button class="link danger" data-act="delete">Delete</button>
      </div>
    </div>
  </li>`).join("");
}
async function createStarters() {
  const btn = $("#btn-starter"); if (btn) btn.disabled = true;
  try { await runJob(api("/api/voices/starter", { method: "POST" }), $("#starter-status")); toast("Starter voices created"); }
  catch { /* shown */ }
  await loadVoices(); renderVoices();
}
$("#voice-list").addEventListener("click", async e => {
  const b = e.target.closest("[data-act]"); if (!b) return;
  const li = b.closest(".voice-item"), id = li.dataset.id, v = state.voices.find(x => x.id === id);
  if (b.dataset.act === "hear") player.load({ url: v.preview_url, title: v.name, sub: "Voice preview", download: null });
  if (b.dataset.act === "use") { state.voiceId = id; renderPicker(); location.hash = "speech"; toast(`Using ${v.name}`); }
  if (b.dataset.act === "delete") {
    if (!confirm(`Delete the voice "${v.name}"? This can't be undone.`)) return;
    await api(`/api/voices/${id}`, { method: "DELETE" }); await loadVoices(); renderVoices(); toast("Voice deleted");
  }
  if (b.dataset.act === "rename") {
    const h = $("h3", li);
    h.innerHTML = `<input class="rename" type="text" value="${esc(v.name)}" aria-label="Voice name">`;
    const input = $("input", h); input.focus(); input.select();
    const done = async save => {
      if (save && input.value.trim() && input.value.trim() !== v.name) {
        await api(`/api/voices/${id}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: input.value.trim() }) });
        await loadVoices(); toast("Renamed");
      }
      renderVoices();
    };
    input.addEventListener("keydown", ev => { if (ev.key === "Enter") done(true); if (ev.key === "Escape") done(false); });
    input.addEventListener("blur", () => done(true), { once: true });
  }
});

/* ------------------------------------------------------------ design */
$$("#design-chips button").forEach(b => b.addEventListener("click", () => { $("#design-desc").value = b.textContent; }));
$("#btn-design").addEventListener("click", async () => {
  const desc = $("#design-desc").value.trim();
  if (desc.length < 10) { $("#design-desc").focus(); toast("Describe the voice in a bit more detail"); return; }
  const btn = $("#btn-design"); btn.disabled = true;
  $("#design-results").innerHTML = "";
  try {
    const previews = await runJob(postJSON("/api/voices/design", { description: desc, text: $("#design-text").value, language: $("#design-lang").value, count: 3 }), $("#design-status"));
    renderPreviews(previews, desc);
  } catch { /* shown */ } finally { btn.disabled = false; }
});
function renderPreviews(previews, desc) {
  const list = $("#design-results");
  list.innerHTML = previews.map((p, i) => `<li class="preview" data-id="${p.preview_id}">
    <button class="play-sm" aria-label="Play take ${i + 1}">${PLAY_ICON}</button>
    <canvas aria-hidden="true"></canvas>
    <div class="save"><input type="text" placeholder="Name this voice" aria-label="Name for take ${i + 1}"><button class="btn small">Save to library</button></div>
  </li>`).join("");
  $$(".preview", list).forEach((li, i) => {
    const p = previews[i];
    drawMini($("canvas", li), p.peaks);
    const play = () => player.load({ url: p.url, title: `Take ${i + 1}`, sub: desc, peaks: p.peaks, download: p.url });
    $(".play-sm", li).addEventListener("click", play);
    $("canvas", li).addEventListener("click", play);
    $(".save button", li).addEventListener("click", async ev => {
      const name = $(".save input", li).value.trim() || `Voice ${state.voices.length + 1}`;
      ev.target.disabled = true;
      try {
        await postJSON("/api/voices/design/save", { preview_id: p.preview_id, name });
        await loadVoices(); ev.target.textContent = "Saved"; toast(`${name} saved to your library`);
      } catch (err) { ev.target.disabled = false; toast(err.message); }
    });
  });
}
function drawMini(c, peaks) {
  const dpr = window.devicePixelRatio || 1, w = c.clientWidth || 400, h = c.clientHeight || 48;
  c.width = w * dpr; c.height = h * dpr;
  const g = c.getContext("2d"); g.scale(dpr, dpr);
  const bars = Math.floor(w / 4.5), bw = w / bars;
  g.fillStyle = "#8a90c0";
  for (let i = 0; i < bars; i++) {
    const v = peaks[Math.floor(i * peaks.length / bars)] || 0, bh = Math.max(2, v * (h - 4));
    g.fillRect(i * bw, (h - bh) / 2, Math.max(1.5, bw - 1.6), bh);
  }
}

/* ------------------------------------------------------------ clone */
const clone = { blob: null, filename: null, rec: null, stream: null, raf: 0, t0: 0 };
function setCloneSample(blob, filename) {
  clone.blob = blob; clone.filename = filename;
  const a = $("#clone-preview"); a.src = URL.createObjectURL(blob); a.hidden = false;
  updateCloneButton();
}
function updateCloneButton() { $("#btn-clone").disabled = !(clone.blob && $("#clone-consent").checked); }
$("#clone-consent").addEventListener("change", updateCloneButton);

[["#tab-record", "#clone-record"], ["#tab-upload", "#clone-upload"]].forEach(([tab, panel], idx, all) => {
  $(tab).addEventListener("click", () => all.forEach(([t, p]) => { $(t).setAttribute("aria-selected", String(t === tab)); $(p).hidden = p !== panel; }));
});

$("#btn-rec").addEventListener("click", async () => {
  const btn = $("#btn-rec");
  if (clone.rec && clone.rec.state === "recording") { clone.rec.stop(); return; }
  try {
    clone.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: true } });
  } catch { toast("Microphone access was blocked. Allow it in the browser's address bar."); return; }
  const chunks = [];
  clone.rec = new MediaRecorder(clone.stream);
  clone.rec.ondataavailable = e => chunks.push(e.data);
  clone.rec.onstop = () => {
    cancelAnimationFrame(clone.raf);
    clone.stream.getTracks().forEach(t => t.stop());
    btn.classList.remove("on"); btn.setAttribute("aria-label", "Start recording");
    const secs = (performance.now() - clone.t0) / 1000;
    $("#rec-time").textContent = secs < 5 ? `Only ${secs.toFixed(0)} seconds. Record at least 10 for a good clone.` : `Recorded ${fmtTime(secs)}. Listen below, or record again.`;
    setCloneSample(new Blob(chunks, { type: clone.rec.mimeType || "audio/webm" }), "recording.webm");
  };
  clone.rec.start();
  clone.t0 = performance.now();
  btn.classList.add("on"); btn.setAttribute("aria-label", "Stop recording");
  drawMeter(clone.stream);
});
function drawMeter(stream) {
  const ctx = new AudioContext(), src = ctx.createMediaStreamSource(stream), an = ctx.createAnalyser();
  an.fftSize = 1024; src.connect(an);
  const data = new Float32Array(an.fftSize), c = $("#rec-meter"), g = c.getContext("2d"), hist = [];
  const loop = () => {
    an.getFloatTimeDomainData(data);
    let peak = 0; for (const v of data) peak = Math.max(peak, Math.abs(v));
    hist.push(peak); if (hist.length > 120) hist.shift();
    g.clearRect(0, 0, c.width, c.height);
    const bw = c.width / 120;
    hist.forEach((v, i) => { const h = Math.max(3, Math.min(1, v * 1.6) * c.height); g.fillStyle = v > 0.95 ? "#FF5C6C" : "#FFB627"; g.fillRect(i * bw, (c.height - h) / 2, bw - 2, h); });
    const secs = (performance.now() - clone.t0) / 1000;
    $("#rec-time").textContent = `Recording ${fmtTime(secs)}${secs >= 30 ? ". That's enough, press stop." : ""}`;
    clone.raf = requestAnimationFrame(loop);
  };
  loop();
}
setupDrop($("#clone-drop"), $("#clone-file"), f => setCloneSample(f, f.name));

$("#btn-clone").addEventListener("click", async () => {
  const fd = new FormData();
  fd.append("file", clone.blob, clone.filename);
  fd.append("name", $("#clone-name").value.trim() || "My voice");
  fd.append("language", $("#clone-lang").value);
  fd.append("transcript", $("#clone-transcript").value);
  fd.append("clean", $("#clone-clean").checked);
  fd.append("consent", $("#clone-consent").checked);
  const btn = $("#btn-clone"); btn.disabled = true;
  try {
    const v = await runJob(postForm("/api/voices/clone", fd), $("#clone-status"));
    await loadVoices();
    state.voiceId = v.id; renderPicker();
    player.load({ url: v.preview_url, title: v.name, sub: "Your new cloned voice", peaks: null, download: null });
    toast(`${v.name} added to your library`);
  } catch { /* shown */ } finally { updateCloneButton(); }
});

/* ------------------------------------------------------------ drag and drop */
function setupDrop(zone, input, onFile) {
  input.addEventListener("change", () => input.files[0] && onFile(input.files[0]));
  zone.addEventListener("dragover", e => { e.preventDefault(); zone.classList.add("over"); });
  zone.addEventListener("dragleave", () => zone.classList.remove("over"));
  zone.addEventListener("drop", e => { e.preventDefault(); zone.classList.remove("over"); const f = e.dataTransfer.files[0]; if (f) onFile(f); });
}

/* ------------------------------------------------------------ transcribe */
let sttFile = null;
setupDrop($("#stt-drop"), $("#stt-file"), f => { sttFile = f; $("#stt-file-name").textContent = f.name; $("#btn-stt").disabled = false; });
$("#btn-stt").addEventListener("click", async () => {
  const fd = new FormData(); fd.append("file", sttFile, sttFile.name); fd.append("language", $("#stt-lang").value);
  const btn = $("#btn-stt"); btn.disabled = true;
  $("#stt-result").hidden = true;
  try {
    const r = await runJob(postForm("/api/transcribe", fd), $("#stt-status"));
    $("#stt-audio").src = URL.createObjectURL(sttFile);
    $("#stt-downloads").innerHTML = `<button class="btn small" id="stt-copy">Copy text</button>` + Object.entries(r.files).map(([k, v]) => `<a class="btn small" href="${v}" download>${k.toUpperCase()}</a>`).join("");
    $("#stt-copy").addEventListener("click", () => navigator.clipboard.writeText(r.text).then(() => toast("Copied")));
    $("#stt-meta").textContent = `${langName(r.language) || "Unknown language"}, ${fmtTime(r.duration)} long`;
    $("#stt-segments").innerHTML = r.segments.length
      ? r.segments.map(s => `<li><button data-t="${s.start}" aria-label="Play from ${fmtTime(s.start)}">${fmtTime(s.start)}</button><p>${esc(s.text)}</p></li>`).join("")
      : `<li class="empty">No speech was found in this file.</li>`;
    $("#stt-result").hidden = false;
    loadHistory();
  } catch { /* shown */ } finally { btn.disabled = false; }
});
$("#stt-segments").addEventListener("click", e => {
  const b = e.target.closest("button[data-t]"); if (!b) return;
  const a = $("#stt-audio"); a.currentTime = +b.dataset.t; a.play();
});

/* ------------------------------------------------------------ dub */
let dubFile = null;
setupDrop($("#dub-drop"), $("#dub-file"), f => { dubFile = f; $("#dub-file-name").textContent = f.name; $("#btn-dub").disabled = false; });
$("#dub-bg").addEventListener("input", e => $("#dub-bg-out").textContent = `${Math.round(e.target.value * 100)}%`);
function renderDubVoices() {
  const sel = $("#dub-voice"), cur = sel.value;
  sel.innerHTML = `<option value="">Original speaker's voice</option>` + state.voices.map(v => `<option value="${v.id}">${esc(v.name)}</option>`).join("");
  sel.value = cur;
}
$("#btn-dub").addEventListener("click", async () => {
  const fd = new FormData(); fd.append("file", dubFile, dubFile.name); fd.append("source", $("#dub-from").value); fd.append("target", $("#dub-to").value);
  const btn = $("#btn-dub"); btn.disabled = true;
  $("#dub-editor").hidden = true; $("#dub-output").hidden = true;
  try {
    const proj = await runJob(postForm("/api/dub", fd), $("#dub-status"));
    state.dubProject = proj;
    $("#dub-lines").innerHTML = proj.segments.map(s => `<li data-id="${s.id}">
      <span class="time">${fmtTime(s.start)} to ${fmtTime(s.end)}</span>
      <p class="orig">${esc(s.text)}</p>
      <textarea rows="2" aria-label="Translation for line at ${fmtTime(s.start)}">${esc(s.translation)}</textarea>
    </li>`).join("");
    renderDubVoices();
    $("#dub-editor").hidden = false; $("#dub-how").hidden = true;
    toast(`Found ${proj.segments.length} lines in ${langName(proj.source)}`);
  } catch { /* shown */ } finally { btn.disabled = false; }
});
$("#btn-render").addEventListener("click", async () => {
  const p = state.dubProject; if (!p) return;
  const segments = $$("#dub-lines li").map(li => ({ id: +li.dataset.id, translation: $("textarea", li).value }));
  const btn = $("#btn-render"); btn.disabled = true;
  try {
    const proj = await runJob(postJSON(`/api/dub/${p.id}/render`, { segments, voice_id: $("#dub-voice").value || null, original_volume: +$("#dub-bg").value, quality: state.quality }), $("#render-status"));
    const o = proj.outputs, out = $("#dub-output");
    out.innerHTML = (o.video ? `<video src="${o.video}" controls></video>` : `<audio src="${o.audio}" controls></audio>`)
      + `<div class="downloads">${o.video ? `<a class="btn" href="${o.video}" download>Download video</a>` : ""}<a class="btn" href="${o.audio}" download>Download MP3</a><a class="btn" href="${o.wav}" download>Download WAV</a><a class="btn" href="${o.srt}" download>Download subtitles</a></div>`;
    out.hidden = false;
    loadHistory();
  } catch { /* shown */ } finally { btn.disabled = false; }
});

init().catch(e => {
  $("#device").innerHTML = `<strong>Can't reach Tinig</strong>Start it with start.bat, then refresh this page.`;
  console.error(e);
});

const state = {
  selectedStems: 4,
  currentJob: null,
  audioCtx: null,
  masterGain: null,
  stems: [], // { id, label, color, url, downloadUrl, buffer, gainNode, volume, muted, solo }
  isPlaying: false,
  duration: 0,
  offset: 0,
  startedAt: 0,
  sources: [],
  rafId: null,
  isSeeking: false,
};

const els = {
  viewUpload: document.getElementById("view-upload"),
  viewMixer: document.getElementById("view-mixer"),
  viewLibrary: document.getElementById("view-library"),
  btnNewTrack: document.getElementById("btn-new-track"),
  btnLibrary: document.getElementById("btn-library"),
  brandHome: document.getElementById("brand-home"),
  libraryCount: document.getElementById("library-count"),
  libraryList: document.getElementById("library-list"),
  modePills: document.querySelectorAll(".mode-pill"),
  fastModeToggle: document.getElementById("fast-mode-toggle"),
  dropzone: document.getElementById("dropzone"),
  fileInput: document.getElementById("file-input"),
  processingCard: document.getElementById("processing-card"),
  processingFilename: document.getElementById("processing-filename"),
  processingBadge: document.getElementById("processing-badge"),
  processingMessage: document.getElementById("processing-message"),
  progressBar: document.getElementById("progress-bar"),
  mixerTitle: document.getElementById("mixer-title"),
  mixerModeBadge: document.getElementById("mixer-mode-badge"),
  mixerLoading: document.getElementById("mixer-loading"),
  stemsContainer: document.getElementById("stems-container"),
  btnPlayPause: document.getElementById("btn-play-pause"),
  btnRewind: document.getElementById("btn-rewind"),
  btnResetMix: document.getElementById("btn-reset-mix"),
  btnDownloadAll: document.getElementById("btn-download-all"),
  iconPlay: document.getElementById("icon-play"),
  iconPause: document.getElementById("icon-pause"),
  seekSlider: document.getElementById("seek-slider"),
  timeCurrent: document.getElementById("time-current"),
  timeTotal: document.getElementById("time-total"),
  masterVolume: document.getElementById("master-volume"),
};

function showView(name) {
  els.viewUpload.classList.toggle("hidden", name !== "upload");
  els.viewMixer.classList.toggle("hidden", name !== "mixer");
  els.viewLibrary.classList.toggle("hidden", name !== "library");
  els.btnNewTrack.classList.toggle("active", name === "upload");
  els.btnLibrary.classList.toggle("active", name === "library");
}

function formatTime(sec) {
  if (!Number.isFinite(sec) || sec < 0) return "0:00";
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

// Mode pills (4 vs 6 stems)
els.modePills.forEach((pill) => {
  pill.addEventListener("click", () => {
    els.modePills.forEach((p) => p.classList.remove("active"));
    pill.classList.add("active");
    state.selectedStems = Number(pill.dataset.stems);
  });
});

// Navigation
els.btnNewTrack.addEventListener("click", () => showView("upload"));
els.brandHome.addEventListener("click", () => showView("upload"));
els.btnLibrary.addEventListener("click", async () => {
  await loadLibrary();
  showView("library");
});

// Dropzone & Upload
els.dropzone.addEventListener("click", () => els.fileInput.click());
els.dropzone.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    els.fileInput.click();
  }
});

els.dropzone.addEventListener("dragover", (e) => {
  e.preventDefault();
  els.dropzone.classList.add("dragover");
});

els.dropzone.addEventListener("dragleave", () => {
  els.dropzone.classList.remove("dragover");
});

els.dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  els.dropzone.classList.remove("dragover");
  const file = e.dataTransfer?.files?.[0];
  if (file) handleFileUpload(file);
});

els.fileInput.addEventListener("change", () => {
  const file = els.fileInput.files?.[0];
  if (file) handleFileUpload(file);
  els.fileInput.value = "";
});

async function handleFileUpload(file) {
  els.processingCard.classList.remove("hidden");
  els.processingFilename.textContent = file.name;
  els.processingBadge.textContent = "Uploading";
  els.processingMessage.textContent = "Uploading audio to local server...";
  els.progressBar.classList.add("indeterminate");

  const form = new FormData();
  form.append("file", file);
  form.append("stems", String(state.selectedStems));
  form.append("fast", els.fastModeToggle?.checked ? "true" : "false");

  try {
    const res = await fetch("/api/separate", { method: "POST", body: form });
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    pollJob(data.job_id);
  } catch (err) {
    els.processingBadge.textContent = "Error";
    els.processingMessage.textContent = err.message || "Failed to upload file.";
    els.progressBar.classList.remove("indeterminate");
  }
}

async function pollJob(jobId) {
  try {
    const res = await fetch(`/api/jobs/${jobId}`);
    if (!res.ok) throw new Error("Failed to check job status");
    const job = await res.json();

    els.processingBadge.textContent = job.status;
    els.processingMessage.textContent = job.message || "Processing...";

    if (job.status === "done") {
      els.progressBar.classList.remove("indeterminate");
      els.progressBar.style.width = "100%";
      await loadLibrary();
      await openJobInMixer(job);
      els.processingCard.classList.add("hidden");
      return;
    }

    if (job.status === "error") {
      els.progressBar.classList.remove("indeterminate");
      return;
    }

    setTimeout(() => pollJob(jobId), 1200);
  } catch (err) {
    els.processingBadge.textContent = "Error";
    els.processingMessage.textContent = err.message;
    els.progressBar.classList.remove("indeterminate");
  }
}

// Audio Engine (Sample-Accurate Multitrack)
function ensureAudioContext() {
  if (!state.audioCtx) {
    state.audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    state.masterGain = state.audioCtx.createGain();
    state.masterGain.gain.value = Number(els.masterVolume.value);
    state.masterGain.connect(state.audioCtx.destination);
  }
  if (state.audioCtx.state === "suspended") {
    state.audioCtx.resume();
  }
}

function stopPlaybackSources() {
  state.sources.forEach((src) => {
    try {
      src.onended = null;
      src.stop();
    } catch (_) {}
  });
  state.sources = [];
  if (state.rafId) {
    cancelAnimationFrame(state.rafId);
    state.rafId = null;
  }
}

function pausePlayback() {
  if (!state.isPlaying) return;
  const elapsed = state.audioCtx.currentTime - state.startedAt;
  state.offset = Math.min(state.offset + elapsed, state.duration);
  state.isPlaying = false;
  stopPlaybackSources();
  updateTransportUI();
}

function startPlayback() {
  if (!state.stems.length || state.isPlaying) return;
  ensureAudioContext();

  if (state.offset >= state.duration - 0.05) {
    state.offset = 0;
  }

  const startTime = state.audioCtx.currentTime + 0.03;
  state.startedAt = startTime;
  state.isPlaying = true;

  state.sources = state.stems.map((stem, idx) => {
    const src = state.audioCtx.createBufferSource();
    src.buffer = stem.buffer;
    src.connect(stem.gainNode);
    src.start(startTime, state.offset);
    if (idx === 0) {
      src.onended = () => {
        if (state.isPlaying) {
          state.isPlaying = false;
          state.offset = 0;
          stopPlaybackSources();
          updateTransportUI();
        }
      };
    }
    return src;
  });

  updateTransportUI();
  tickTimeline();
}

function tickTimeline() {
  if (!state.isPlaying) return;
  const current = Math.min(
    state.offset + Math.max(0, state.audioCtx.currentTime - state.startedAt),
    state.duration
  );
  if (!state.isSeeking) {
    els.seekSlider.value = String(current);
    els.timeCurrent.textContent = formatTime(current);
  }
  state.rafId = requestAnimationFrame(tickTimeline);
}

function updateTransportUI() {
  els.iconPlay.classList.toggle("hidden", state.isPlaying);
  els.iconPause.classList.toggle("hidden", !state.isPlaying);
  if (!state.isPlaying) {
    els.seekSlider.value = String(state.offset);
    els.timeCurrent.textContent = formatTime(state.offset);
  }
}

function recomputeStemGains() {
  const anySolo = state.stems.some((s) => s.solo);
  state.stems.forEach((stem) => {
    const audible = anySolo ? stem.solo && !stem.muted : !stem.muted;
    const targetGain = audible ? stem.volume : 0;
    if (stem.gainNode && state.audioCtx) {
      stem.gainNode.gain.setTargetAtTime(targetGain, state.audioCtx.currentTime, 0.015);
    }
    const row = document.querySelector(`.stem-row[data-stem-id="${stem.id}"]`);
    if (row) {
      row.classList.toggle("muted", !audible);
      const muteBtn = row.querySelector(".btn-mute");
      const soloBtn = row.querySelector(".btn-solo");
      muteBtn.classList.toggle("active-mute", stem.muted);
      soloBtn.classList.toggle("active-solo", stem.solo);
    }
  });
}

async function openJobInMixer(job) {
  pausePlayback();
  state.offset = 0;
  state.duration = 0;
  state.currentJob = job;

  els.mixerTitle.textContent = job.title || "Untitled Track";
  els.mixerModeBadge.textContent = `${job.stem_count} STEMS`;
  if (els.btnDownloadAll) {
    els.btnDownloadAll.href = `/api/download-all/${encodeURIComponent(job.job_id)}`;
  }
  els.stemsContainer.innerHTML = "";
  els.mixerLoading.classList.remove("hidden");
  showView("mixer");

  ensureAudioContext();

  try {
    const loadedStems = await Promise.all(
      job.stems.map(async (s) => {
        const resp = await fetch(s.url);
        const arrBuf = await resp.arrayBuffer();
        const audioBuf = await state.audioCtx.decodeAudioData(arrBuf);
        const gainNode = state.audioCtx.createGain();
        gainNode.gain.value = 1;
        gainNode.connect(state.masterGain);
        return {
          ...s,
          buffer: audioBuf,
          gainNode,
          volume: 1,
          muted: false,
          solo: false,
        };
      })
    );

    state.stems = loadedStems;
    state.duration = Math.max(...loadedStems.map((s) => s.buffer.duration));
    els.seekSlider.max = String(state.duration);
    els.seekSlider.value = "0";
    els.timeCurrent.textContent = "0:00";
    els.timeTotal.textContent = formatTime(state.duration);

    renderStemChannels();
    recomputeStemGains();
  } catch (err) {
    els.stemsContainer.innerHTML = `<p style="color:#fca5a5;">Error loading audio: ${escapeHtml(err.message)}</p>`;
  } finally {
    els.mixerLoading.classList.add("hidden");
  }
}

function renderStemChannels() {
  els.stemsContainer.innerHTML = "";
  state.stems.forEach((stem) => {
    const row = document.createElement("div");
    row.className = "stem-row";
    row.dataset.stemId = stem.id;
    row.innerHTML = `
      <div class="stem-info">
        <span class="stem-dot" style="background:${stem.color}"></span>
        <span class="stem-name">${stem.label}</span>
      </div>
      <div class="stem-controls">
        <button type="button" class="ms-btn btn-mute" title="Mute ${stem.label}">M</button>
        <button type="button" class="ms-btn btn-solo" title="Solo ${stem.label}">S</button>
      </div>
      <input type="range" min="0" max="1.25" step="0.01" value="1" class="stem-fader" style="accent-color:${stem.color}" />
      <span class="stem-pct">100%</span>
      <a href="${stem.download_url}" download class="download-btn" title="Download ${stem.label} WAV">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
          <polyline points="7 10 12 15 17 10"/>
          <line x1="12" y1="15" x2="12" y2="3"/>
        </svg>
      </a>
    `;

    const muteBtn = row.querySelector(".btn-mute");
    const soloBtn = row.querySelector(".btn-solo");
    const fader = row.querySelector(".stem-fader");
    const pct = row.querySelector(".stem-pct");

    muteBtn.addEventListener("click", () => {
      stem.muted = !stem.muted;
      recomputeStemGains();
    });

    soloBtn.addEventListener("click", () => {
      stem.solo = !stem.solo;
      recomputeStemGains();
    });

    fader.addEventListener("input", () => {
      stem.volume = Number(fader.value);
      pct.textContent = `${Math.round(stem.volume * 100)}%`;
      recomputeStemGains();
    });

    els.stemsContainer.appendChild(row);
  });
}

// Transport listeners
els.btnPlayPause.addEventListener("click", () => {
  if (state.isPlaying) pausePlayback();
  else startPlayback();
});

els.btnRewind.addEventListener("click", () => {
  const wasPlaying = state.isPlaying;
  pausePlayback();
  state.offset = 0;
  updateTransportUI();
  if (wasPlaying) startPlayback();
});

els.btnResetMix.addEventListener("click", () => {
  state.stems.forEach((stem) => {
    stem.volume = 1;
    stem.muted = false;
    stem.solo = false;
    const row = document.querySelector(`.stem-row[data-stem-id="${stem.id}"]`);
    if (row) {
      row.querySelector(".stem-fader").value = "1";
      row.querySelector(".stem-pct").textContent = "100%";
    }
  });
  recomputeStemGains();
});

els.seekSlider.addEventListener("input", () => {
  state.isSeeking = true;
  els.timeCurrent.textContent = formatTime(Number(els.seekSlider.value));
});

els.seekSlider.addEventListener("change", () => {
  const wasPlaying = state.isPlaying;
  pausePlayback();
  state.offset = Number(els.seekSlider.value);
  state.isSeeking = false;
  updateTransportUI();
  if (wasPlaying) startPlayback();
});

els.masterVolume.addEventListener("input", () => {
  if (state.masterGain && state.audioCtx) {
    state.masterGain.gain.setTargetAtTime(
      Number(els.masterVolume.value),
      state.audioCtx.currentTime,
      0.015
    );
  }
});

// Spacebar play/pause when in mixer
window.addEventListener("keydown", (e) => {
  if (e.code === "Space" && !els.viewMixer.classList.contains("hidden")) {
    const tag = document.activeElement?.tagName;
    if (tag !== "INPUT" && tag !== "BUTTON") {
      e.preventDefault();
      els.btnPlayPause.click();
    }
  }
});

// Library
async function loadLibrary() {
  try {
    const res = await fetch("/api/library");
    if (!res.ok) return;
    const items = await res.json();
    els.libraryCount.textContent = String(items.length);
    els.libraryList.innerHTML = "";

    if (!items.length) {
      els.libraryList.innerHTML = `<p class="subtitle">No separated tracks yet. Upload a song to get started.</p>`;
      return;
    }

    items.forEach((item) => {
      const card = document.createElement("div");
      card.className = "library-item";
      card.innerHTML = `
        <div class="library-item-info">
          <span class="mode-badge">${Number(item.stem_count)} STEMS</span>
          <div>
            <div class="library-item-title">${escapeHtml(item.title)}</div>
            <div class="library-item-meta">${item.stems.map((s) => escapeHtml(s.label)).join(" · ")}</div>
          </div>
        </div>
        <button type="button" class="delete-btn" title="Delete track">Delete</button>
      `;

      card.addEventListener("click", (e) => {
        if (e.target.closest(".delete-btn")) return;
        openJobInMixer(item);
      });

      card.querySelector(".delete-btn").addEventListener("click", async (e) => {
        e.stopPropagation();
        await fetch(`/api/library/${item.job_id}`, { method: "DELETE" });
        await loadLibrary();
      });

      els.libraryList.appendChild(card);
    });
  } catch (_) {}
}

loadLibrary();

const initialJobId = new URLSearchParams(window.location.search).get("job");
if (initialJobId) {
  fetch(`/api/jobs/${encodeURIComponent(initialJobId)}`)
    .then((r) => (r.ok ? r.json() : null))
    .then((job) => {
      if (job && job.status === "done") openJobInMixer(job);
    })
    .catch(() => {});
}

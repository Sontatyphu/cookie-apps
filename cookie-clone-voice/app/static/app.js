const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function api(path, opts = {}) {
  const res = await fetch(path, opts);
  if (!res.ok) {
    let msg = res.statusText;
    try { msg = (await res.json()).detail || msg; } catch {}
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  const ct = res.headers.get("content-type") || "";
  return ct.includes("json") ? res.json() : res;
}
const postJSON = (path, body, method = "POST") =>
  api(path, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

function toast(msg, ms = 2600) {
  const t = document.createElement("div");
  t.className = "toast"; t.textContent = msg;
  document.body.appendChild(t);
  setTimeout(() => t.remove(), ms);
}

// ── Tabs ────────────────────────────────────────────────────────────
document.querySelectorAll("nav button").forEach((b) =>
  b.addEventListener("click", () => {
    document.querySelectorAll("nav button").forEach((x) => x.classList.toggle("active", x === b));
    document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.id === "tab-" + b.dataset.tab));
    if (b.dataset.tab === "history") loadHistory();
    if (b.dataset.tab === "dict") loadDict();
  })
);

// ── Trạng thái model ────────────────────────────────────────────────
let modelReady = false;
async function pollStatus() {
  try {
    const s = await api("/api/status");
    const el = $("#status");
    if (s.error) { el.className = "pill err"; el.textContent = "Lỗi model: " + s.error; }
    else if (s.ready) {
      el.className = "pill ok";
      el.textContent = s.queue ? `Đang xử lý (${s.queue} việc)` : "● Sẵn sàng";
      if (!modelReady) { modelReady = true; loadVoices(); }
    } else { el.className = "pill wait"; el.textContent = "Đang nạp model..."; }
  } catch { $("#status").className = "pill err"; $("#status").textContent = "Mất kết nối máy chủ"; }
  setTimeout(pollStatus, modelReady ? 4000 : 1500);
}

// ── Theo dõi job ────────────────────────────────────────────────────
async function watchJob(jobId, progEl) {
  progEl.classList.remove("hidden");
  const bar = progEl.querySelector(".bar"), label = progEl.querySelector("span");
  while (true) {
    const j = await api("/api/jobs/" + jobId);
    bar.style.width = Math.round((j.progress || 0) * 100) + "%";
    label.textContent = j.status === "queued" && j.ahead ? `Đang chờ ${j.ahead} việc phía trước...` : j.message;
    if (j.status === "done") { setTimeout(() => progEl.classList.add("hidden"), 800); return j; }
    if (j.status === "error") { label.textContent = "❌ " + j.error; throw new Error(j.error); }
    await sleep(700);
  }
}

// ── Giọng ───────────────────────────────────────────────────────────
let voices = { mine: [], presets: [] };
async function loadVoices() {
  voices = await api("/api/voices");
  const sel = $("#voiceSelect"), cur = sel.value;
  const mine = voices.mine.filter((v) => v.status === "ready");
  sel.innerHTML =
    (mine.length ? `<optgroup label="Giọng của tôi">${mine.map((v) => `<option value="${v.id}">🧬 ${esc(v.name)}</option>`).join("")}</optgroup>` : "") +
    `<optgroup label="Giọng có sẵn">${voices.presets.map((p) => `<option value="${esc(p.id)}">${p.featured ? "⭐ " : ""}${esc(p.label)}</option>`).join("")}</optgroup>`;
  if (cur && [...sel.options].some((o) => o.value === cur)) sel.value = cur;
  renderMyVoices();
}

function renderMyVoices() {
  const box = $("#myVoices");
  if (!voices.mine.length) { box.innerHTML = `<div class="empty muted">Chưa có giọng nào. Thu âm bên trái để tạo giọng đầu tiên.</div>`; return; }
  box.innerHTML = voices.mine.map((v) => `
    <div class="voice" data-id="${v.id}">
      <div class="top">
        <div><span class="name">${esc(v.name)}</span>
          ${v.status === "processing" ? '<span class="tag">đang xử lý</span>' : ""}
          ${v.status === "error" ? '<span class="tag err">lỗi</span>' : ""}
          <div class="small">Tạo ${esc((v.created || "").replace("T", " "))}${v.ref_seconds ? ` · mẫu ${v.ref_seconds}s (lấy từ giây ${v.ref_start} của clip ${v.source_seconds}s)` : ""}</div>
          ${v.error ? `<div class="small" style="color:var(--err)">${esc(v.error)}</div>` : ""}
        </div>
        <div class="acts">
          ${v.status === "ready" ? `<button data-act="use">Dùng</button>` : ""}
          <button data-act="rename">Đổi tên</button>
          <button data-act="del">Xoá</button>
        </div>
      </div>
      ${v.status === "ready" ? `
        <div class="small" style="margin-top:6px">Câu nghe thử (giọng clone):</div>
        <audio controls preload="none" src="/api/voices/${v.id}/preview"></audio>
        <div class="small">Đoạn mẫu gốc:</div>
        <audio controls preload="none" src="/api/voices/${v.id}/ref"></audio>` : ""}
    </div>`).join("");
}

$("#myVoices").addEventListener("click", async (e) => {
  const btn = e.target.closest("button"); if (!btn) return;
  const id = btn.closest(".voice").dataset.id;
  const v = voices.mine.find((x) => x.id === id);
  if (btn.dataset.act === "use") {
    $("#voiceSelect").value = id;
    document.querySelector('nav button[data-tab="studio"]').click();
  } else if (btn.dataset.act === "rename") {
    const name = prompt("Tên mới:", v.name);
    if (name) { await postJSON("/api/voices/" + id, { name }, "PATCH"); loadVoices(); }
  } else if (btn.dataset.act === "del") {
    if (confirm(`Xoá giọng "${v.name}"?`)) { await api("/api/voices/" + id, { method: "DELETE" }); loadVoices(); }
  }
});

// ── Thu âm / chọn file ──────────────────────────────────────────────
let sampleBlob = null, sampleName = null, recorder = null, recTimer = null;
function setSample(blob, name) {
  sampleBlob = blob; sampleName = name;
  $("#recPreview").classList.remove("hidden");
  $("#recAudio").src = URL.createObjectURL(blob);
  $("#recAudio").onloadedmetadata = () => {
    const d = $("#recAudio").duration;
    $("#recInfo").textContent = isFinite(d) ? `${name} · ${d.toFixed(1)} giây` : name;
  };
  $("#recInfo").textContent = name;
  updateCreateBtn();
}
function updateCreateBtn() { $("#vCreate").disabled = !(sampleBlob && $("#vName").value.trim() && modelReady); }
$("#vName").addEventListener("input", updateCreateBtn);
$("#vFile").addEventListener("change", (e) => { const f = e.target.files[0]; if (f) setSample(f, f.name); });

$("#recBtn").addEventListener("click", async () => {
  if (recorder && recorder.state === "recording") { recorder.stop(); return; }
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: true, channelCount: 1 } });
  } catch (err) { toast("Không mở được micro: " + err.message); return; }
  const chunks = [];
  recorder = new MediaRecorder(stream);
  recorder.ondataavailable = (e) => e.data.size && chunks.push(e.data);
  recorder.onstop = () => {
    stream.getTracks().forEach((t) => t.stop());
    clearInterval(recTimer);
    $("#recBtn").classList.remove("recording"); $("#recBtn").textContent = "⏺ Thu lại";
    const type = recorder.mimeType || "audio/webm";
    const ext = type.includes("mp4") ? "m4a" : type.includes("ogg") ? "ogg" : "webm";
    setSample(new Blob(chunks, { type }), `thu-am.${ext}`);
    $("#recTime").textContent = "hoặc";
  };
  recorder.start();
  const t0 = Date.now();
  $("#recBtn").classList.add("recording"); $("#recBtn").textContent = "⏹ Dừng";
  recTimer = setInterval(() => {
    const s = (Date.now() - t0) / 1000;
    $("#recTime").textContent = `Đang thu ${s.toFixed(0)}s ${s < 10 ? "(đọc thêm chút nữa)" : s > 40 ? "(đủ rồi, bấm Dừng)" : "✓"}`;
  }, 250);
});

$("#vCreate").addEventListener("click", async () => {
  const fd = new FormData();
  fd.append("name", $("#vName").value.trim());
  fd.append("file", sampleBlob, sampleName);
  fd.append("denoise", $("#vDenoise").checked);
  $("#vCreate").disabled = true;
  try {
    const r = await api("/api/voices", { method: "POST", body: fd });
    loadVoices();
    await watchJob(r.job.id, $("#vProgress"));
    toast("✅ Đã clone xong giọng! Nghe thử ở danh sách bên phải.");
    $("#vName").value = ""; sampleBlob = null; $("#recPreview").classList.add("hidden");
    await loadVoices();
    $("#voiceSelect").value = r.voice.id;
  } catch (e) { toast("Lỗi: " + e.message, 5000); loadVoices(); }
  updateCreateBtn();
});

// ── Đọc văn bản ─────────────────────────────────────────────────────
const bindRange = (input, out, fmt) => { const f = () => (out.textContent = fmt(+input.value)); input.addEventListener("input", f); f(); };
bindRange($("#speed"), $("#speedVal"), (v) => v.toFixed(2) + "×");
bindRange($("#pause"), $("#pauseVal"), (v) => v.toFixed(2) + "s");
bindRange($("#temp"), $("#tempVal"), (v) => v.toFixed(2));
bindRange($("#rSpeed"), $("#rSpeedVal"), (v) => v.toFixed(2) + "×");
bindRange($("#rPause"), $("#rPauseVal"), (v) => v.toFixed(2) + "s");

const savedText = localStorage.getItem("ccv.text");
if (savedText) $("#text").value = savedText;
const updCount = () => { const n = $("#text").value.length; $("#charCount").textContent = n ? `· ${n.toLocaleString("vi")} ký tự · ~${Math.max(1, Math.round(n / 15))} giây audio` : ""; };
$("#text").addEventListener("input", () => { localStorage.setItem("ccv.text", $("#text").value); updCount(); });
updCount();

$("#genBtn").addEventListener("click", async () => {
  const text = $("#text").value.trim();
  if (!text) return toast("Nhập văn bản trước đã");
  if (!modelReady) return toast("Model đang nạp, đợi chút...");
  $("#genBtn").disabled = true;
  try {
    const r = await postJSON("/api/generate", {
      voice_id: $("#voiceSelect").value, text,
      speed: +$("#speed").value, pause: +$("#pause").value, temperature: +$("#temp").value,
    });
    await watchJob(r.job.id, $("#genProgress"));
    await showResult(r.generation_id);
  } catch (e) { toast("Lỗi: " + e.message, 5000); }
  $("#genBtn").disabled = false;
});

let current = null;
async function showResult(gid) {
  const m = await api("/api/history/" + gid);
  current = m;
  $("#resultEmpty").classList.add("hidden");
  $("#result").classList.remove("hidden");
  $("#resTitle").textContent = m.title;
  $("#resMeta").textContent = `${m.voice_name} · ${m.duration ?? "?"} giây · ${m.segments.length} câu · tốc độ ${(+m.speed).toFixed(2)}×`;
  const bust = "?t=" + Date.now();
  $("#resAudio").src = `/api/history/${gid}/file/final.mp3${bust}`;
  $("#dlMp3").href = `/api/history/${gid}/file/final.mp3?download=1`;
  $("#dlWav").href = `/api/history/${gid}/file/final.wav?download=1`;
  $("#dlSrt").href = `/api/history/${gid}/file/final.srt?download=1`;
  $("#rSpeed").value = m.speed; $("#rPause").value = m.pause;
  $("#rSpeed").dispatchEvent(new Event("input")); $("#rPause").dispatchEvent(new Event("input"));
  $("#segments").innerHTML = m.segments.map((s, i) => `
    <li><div class="seg" data-i="${i}">
      <textarea rows="2">${esc(s.text)}</textarea>
      <div class="acts"><button data-act="play">▶</button><button data-act="regen" title="Đọc lại câu này">↻</button></div>
    </div></li>`).join("");
}

let segAudio = new Audio();
$("#segments").addEventListener("click", async (e) => {
  const btn = e.target.closest("button"); if (!btn || !current) return;
  const seg = btn.closest(".seg"), i = +seg.dataset.i;
  if (btn.dataset.act === "play") {
    segAudio.pause();
    segAudio = new Audio(`/api/history/${current.id}/file/seg_${String(i).padStart(3, "0")}.wav?t=${Date.now()}`);
    segAudio.play();
  } else if (btn.dataset.act === "regen") {
    btn.disabled = true; btn.textContent = "…";
    try {
      const r = await postJSON(`/api/history/${current.id}/segments/${i}`, { text: seg.querySelector("textarea").value });
      await watchJob(r.job.id, $("#genProgress"));
      await showResult(current.id);
      toast(`Đã đọc lại câu ${i + 1}`);
    } catch (err) { toast("Lỗi: " + err.message); btn.disabled = false; btn.textContent = "↻"; }
  }
});

$("#retimeBtn").addEventListener("click", async () => {
  if (!current) return;
  const r = await postJSON(`/api/history/${current.id}/retime`, { speed: +$("#rSpeed").value, pause: +$("#rPause").value });
  await watchJob(r.job.id, $("#genProgress"));
  await showResult(current.id);
});

// ── Lịch sử ─────────────────────────────────────────────────────────
async function loadHistory() {
  const items = await api("/api/history");
  $("#historyList").innerHTML = items.length ? items.map((h) => `
    <div class="hist" data-id="${h.id}">
      <div><div class="t">${esc(h.title)}</div>
        <div class="muted">${esc((h.created || "").replace("T", " "))} · ${esc(h.voice_name)} · ${h.duration ?? "?"}s ${h.source === "api" ? '<span class="tag">API</span>' : ""} ${h.status === "error" ? '<span class="tag err">lỗi</span>' : ""}</div></div>
      <div class="acts">${h.status === "ready" ? `<button data-act="open">Mở</button><a class="btn" href="/api/history/${h.id}/file/final.mp3?download=1">⬇ MP3</a>` : ""}<button data-act="del">Xoá</button></div>
    </div>`).join("") : `<div class="empty muted">Chưa có bản đọc nào.</div>`;
}
$("#historyList").addEventListener("click", async (e) => {
  const btn = e.target.closest("button"); if (!btn) return;
  const id = btn.closest(".hist").dataset.id;
  if (btn.dataset.act === "open") {
    await showResult(id);
    document.querySelector('nav button[data-tab="studio"]').click();
  } else if (btn.dataset.act === "del" && confirm("Xoá bản đọc này?")) {
    await api("/api/history/" + id, { method: "DELETE" }); loadHistory();
  }
});

// ── Từ điển ─────────────────────────────────────────────────────────
function dictRow(e = { from: "", to: "", case_sensitive: true }) {
  const tr = document.createElement("tr");
  tr.innerHTML = `<td><input value="${esc(e.from)}" placeholder="AI"></td><td><input value="${esc(e.to)}" placeholder="ây ai"></td>
    <td><input type="checkbox" ${e.case_sensitive !== false ? "checked" : ""}></td><td><button>✕</button></td>`;
  tr.querySelector("button").onclick = () => tr.remove();
  $("#dictBody").appendChild(tr);
}
async function loadDict() {
  const d = await api("/api/dictionary");
  $("#dictBody").innerHTML = "";
  (d.length ? d : [{ from: "", to: "", case_sensitive: true }]).forEach(dictRow);
}
const collectDict = () => [...$("#dictBody").querySelectorAll("tr")].map((tr) => {
  const [a, b, c] = tr.querySelectorAll("input");
  return { from: a.value.trim(), to: b.value.trim(), case_sensitive: c.checked };
}).filter((e) => e.from && e.to);
$("#dictAdd").onclick = () => dictRow();
$("#dictSave").onclick = async () => { await postJSON("/api/dictionary", collectDict(), "PUT"); toast("Đã lưu từ điển"); };
$("#dictTestBtn").onclick = async () => {
  await postJSON("/api/dictionary", collectDict(), "PUT");
  $("#dictTestBtn").disabled = true;
  try {
    const res = await postJSON("/api/preview", { voice_id: $("#voiceSelect").value, text: $("#dictTest").value });
    const blob = await res.blob();
    $("#dictAudio").src = URL.createObjectURL(blob);
    $("#dictAudio").classList.remove("hidden"); $("#dictAudio").play();
  } catch (e) { toast("Lỗi: " + e.message); }
  $("#dictTestBtn").disabled = false;
};

// ── API docs ────────────────────────────────────────────────────────
const base = location.origin;
$("#baseUrl").textContent = base + "/v1";
$("#curlEx").textContent = `curl ${base}/v1/audio/speech \\
  -H "Content-Type: application/json" \\
  -d '{"input": "Xin chào cả nhà!", "voice": "Sơn – tự nhiên", "response_format": "mp3"}' \\
  -o giong.mp3`;
$("#pyEx").textContent = `from openai import OpenAI
client = OpenAI(base_url="${base}/v1", api_key="khong-can")
client.audio.speech.create(model="vieneu-v3-turbo", voice="Sơn – tự nhiên",
                           input="Xin chào cả nhà!").write_to_file("giong.mp3")`;

pollStatus();

// ── Tắt app ─────────────────────────────────────────────────────────
$("#quitBtn").addEventListener("click", async () => {
  if (!confirm("Tắt Cookie Clone Voice? (Mở lại bằng biểu tượng 🍪 trong Launchpad / Applications)")) return;
  try { await api("/api/shutdown", { method: "POST" }); } catch {}
  document.body.innerHTML = '<div class="bye">🍪 Đã tắt Cookie Clone Voice.<br><span class="muted">Mở lại bằng biểu tượng trong Launchpad hoặc Spotlight (gõ "Cookie").</span></div>';
});

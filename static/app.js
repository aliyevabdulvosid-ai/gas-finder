/* 최저가 주유소 찾기 – 화면 동작 */
const $ = (s, el = document) => el.querySelector(s);
const won = (n) => Number(n).toLocaleString("ko-KR");
const esc = (s) => String(s ?? "").replace(/[&<>"']/g,
  (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const state = { meta: null, sido: "01", gu: "", prod: "B027", sort: "price", q: "", rows: [], stats: null, activeId: null };
let map, layer, markers = {};

/* 마지막 선택을 브라우저에 기억 (데이터 자체는 서버의 SQLite 에 저장됨) */
const saved = (() => { try { return JSON.parse(localStorage.getItem("gf-state") || "{}"); } catch { return {}; } })();
const persist = () => { try { localStorage.setItem("gf-state", JSON.stringify({ sido: state.sido, gu: state.gu, prod: state.prod, sort: state.sort })); } catch {} };

async function api(url, opts) {
  let r;
  try { r = await fetch(url, opts); } catch { throw new Error("서버에 연결할 수 없습니다."); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || `오류가 발생했습니다 (${r.status})`);
  return data;
}

/* ───────── 지도 ───────── */
function initMap() {
  if (typeof L === "undefined") return;  // 지도 라이브러리가 없어도 목록은 동작
  map = L.map("map", { zoomControl: true }).setView([36.4, 127.8], 7);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19, attribution: "© OpenStreetMap",
  }).addTo(map);
  layer = L.layerGroup().addTo(map);
}

function tier(row) {
  const total = state.rows.length;
  if (row.rank === 1) return "best";
  if (total >= 4 && row.rank > total * 0.7) return "pricey";
  return "mid";
}

function drawMarkers(rows, fit = true) {
  if (!map) return;
  layer.clearLayers();
  markers = {};
  rows.forEach((r) => {
    const icon = L.divIcon({
      className: "pin-wrap", iconSize: [0, 0], iconAnchor: [0, 0],
      html: `<div class="pin ${tier(r)}" data-id="${esc(r.id)}">${won(r.price)}</div>`,
    });
    const m = L.marker([r.lat, r.lng], { icon, title: r.name }).addTo(layer);
    m.on("click", () => select(r.id, { fly: false }));
    markers[r.id] = m;
  });
  if (fit && rows.length) {
    map.fitBounds(L.latLngBounds(rows.map((r) => [r.lat, r.lng])), { padding: [60, 60], maxZoom: 15 });
  }
  markActive();
}

function markActive() {
  document.querySelectorAll(".pin").forEach((p) => p.classList.toggle("is-active", p.dataset.id === state.activeId));
  document.querySelectorAll(".item").forEach((i) => i.classList.toggle("is-active", i.dataset.id === state.activeId));
  if (markers[state.activeId]) markers[state.activeId].setZIndexOffset(1000);
}

/* ───────── 목록 ───────── */
function visibleRows() {
  const q = state.q.trim().toLowerCase();
  if (!q) return state.rows;
  return state.rows.filter((r) => `${r.name} ${r.addr} ${r.addr_old} ${r.brand_name}`.toLowerCase().includes(q));
}

function renderSummary() {
  const s = state.stats;
  const box = $("#summary");
  if (!s || s.min == null) { box.innerHTML = ""; return; }
  box.innerHTML = `
    <div class="best"><small>가장 저렴</small><strong>${won(s.min)}</strong><em>원/L</em></div>
    <div><small>평균</small><strong>${won(s.avg)}</strong></div>
    <div><small>가장 비쌈</small><strong>${won(s.max)}</strong></div>`;
}

function renderList() {
  const rows = visibleRows();
  const list = $("#list");
  if (!state.rows.length) {
    list.innerHTML = `<li class="empty"><b>표시할 주유소가 없습니다</b>다른 지역이나 유종을 선택해 보세요.</li>`;
    drawMarkers([], false);
    return;
  }
  if (!rows.length) {
    list.innerHTML = `<li class="empty"><b>검색 결과가 없습니다</b>'${esc(state.q)}' 와 일치하는 주유소가 없습니다.</li>`;
    drawMarkers([], false);
    return;
  }
  const { min, max } = state.stats;
  const span = Math.max(max - min, 1);
  list.innerHTML = rows.map((r) => {
    const t = tier(r);
    const width = Math.round(100 - ((r.price - min) / span) * 65);
    return `
    <li class="item ${r.rank === 1 ? "is-best" : ""} is-${t}" data-id="${esc(r.id)}" tabindex="0" role="button">
      <span class="rank" title="가격 순위">${r.rank}</span>
      <div>
        <span class="name">${esc(r.name)}</span>
        <span class="meta"><span class="brand-chip">${esc(r.brand_name)}</span><span class="addr">${esc(r.addr)}</span></span>
        <div class="bar" title="가장 저렴한 곳을 100%로 본 가격 위치"><i style="width:${width}%"></i></div>
      </div>
      <div class="price"><strong>${won(r.price)}</strong><small>원/L</small></div>
    </li>`;
  }).join("");
  drawMarkers(rows, true);
}

/* ───────── 상태 표시 ───────── */
function setStatus(kind, text) {
  const el = $("#status");
  el.dataset.state = kind;
  $("#statusText").textContent = text;
}
const clock = (ms) => new Date(ms).toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit" });

/* ───────── 데이터 불러오기 ───────── */
async function loadDistricts() {
  const { districts } = await api(`/api/districts?sido=${state.sido}`);
  const sel = $("#gu");
  sel.innerHTML = `<option value="">${state.meta.sido[state.sido]} 전체</option>` +
    districts.map((d) => `<option value="${esc(d.code)}">${esc(d.name)}</option>`).join("");
  if (districts.some((d) => d.code === state.gu)) sel.value = state.gu; else state.gu = "";
}

async function loadStations(refresh = false) {
  const btn = $("#refresh");
  btn.disabled = true;
  $("#list").innerHTML = `<li class="skeleton"></li><li class="skeleton"></li><li class="skeleton"></li>`;
  setStatus("idle", "불러오는 중…");
  const area = state.gu || state.sido;
  try {
    const d = await api(`/api/stations?area=${area}&prod=${state.prod}&sort=${state.sort}${refresh ? "&refresh=1" : ""}`);
    state.rows = d.stations; state.stats = d.stats;
    const when = d.updated ? clock(d.updated) : "";
    if (d.source === "live") setStatus("live", `실시간 · ${when} 기준`);
    else if (d.source === "cache") setStatus("cache", `저장된 데이터 · ${when} 기준`);
    else setStatus("demo", "데모 데이터 · API 키를 설정하면 실제 가격이 표시됩니다");
    renderSummary(); renderList();
    if (d.message) toast(d.message);
  } catch (e) {
    state.rows = []; state.stats = null;
    renderSummary();
    $("#list").innerHTML = `<li class="empty"><b>불러오지 못했습니다</b>${esc(e.message)}</li>`;
    drawMarkers([], false);
    setStatus("error", "연결 실패");
  } finally {
    btn.disabled = false;
  }
}

function toast(msg) {
  const note = document.createElement("div");
  note.className = "note"; note.textContent = msg;
  $("#list").prepend(note);
  setTimeout(() => note.remove(), 6000);
}

/* ───────── 선택 / 상세 ───────── */
function select(id, { fly = true } = {}) {
  state.activeId = id;
  markActive();
  const row = state.rows.find((r) => r.id === id);
  if (row && fly && map) map.flyTo([row.lat, row.lng], Math.max(map.getZoom(), 15), { duration: 0.6 });
  openDetail(id);
}

async function openDetail(id) {
  const box = $("#detail");
  box.hidden = false;
  box.innerHTML = `<button class="back" type="button">← 목록으로</button><div class="skeleton" style="margin:18px 0"></div><div class="skeleton" style="margin:18px 0"></div>`;
  $(".back", box).onclick = closeDetail;
  try {
    const d = await api(`/api/detail/${encodeURIComponent(id)}?prod=${state.prod}`);
    if (state.activeId !== id) return;
    const row = state.rows.find((r) => r.id === id);
    const nav = d.lat ? `https://map.kakao.com/link/to/${encodeURIComponent(d.name)},${d.lat},${d.lng}` : "";
    box.innerHTML = `
      <button class="back" type="button">← 목록으로</button>
      <h2>${esc(d.name)}</h2>
      <p class="sub">${esc(d.brand_name)}${row ? ` · ${esc(state.meta.products[state.prod])} ${won(row.price)}원/L` : ""}</p>
      <dl class="dl">
        <div><dt>도로명 주소</dt><dd>${esc(d.addr_new) || '<span class="none">정보 없음</span>'}</dd></div>
        <div><dt>지번 주소</dt><dd>${esc(d.addr_old) || '<span class="none">정보 없음</span>'}</dd></div>
        <div><dt>전화번호</dt><dd>${d.tel ? `<a href="tel:${esc(d.tel)}">${esc(d.tel)}</a>` : '<span class="none">정보 없음</span>'}</dd></div>
        <div><dt>영업시간</dt><dd>${d.hours ? esc(d.hours) : '<span class="none">오피넷이 영업시간을 제공하지 않습니다. 전화로 확인하세요.</span>'}</dd></div>
        <div><dt>부대시설</dt><dd><div class="chips">${d.facilities.map((f) => `<span class="chip ${f.on ? "on" : ""}">${esc(f.label)}</span>`).join("")}</div></dd></div>
      </dl>
      ${d.prices.length ? `<table class="ptable" aria-label="유종별 가격">${d.prices.map((p) => `
        <tr class="${p.prodcd === state.prod ? "cur" : ""}"><td>${esc(p.name)}<small>${esc(p.when)}</small></td><td>${won(p.price)}원</td></tr>`).join("")}</table>` : ""}
      ${d.note ? `<p class="note">${esc(d.note)}</p>` : ""}
      <div class="actions">
        <button class="show" type="button" id="seeMap">지도에서 보기</button>
        ${nav ? `<a class="go" href="${nav}" target="_blank" rel="noopener">길찾기</a>` : ""}
      </div>`;
    $(".back", box).onclick = closeDetail;
    const see = $("#seeMap", box);
    if (see && d.lat && map) see.onclick = () => map.flyTo([d.lat, d.lng], 16, { duration: 0.6 });
  } catch (e) {
    box.innerHTML = `<button class="back" type="button">← 목록으로</button><div class="empty"><b>상세 정보를 불러오지 못했습니다</b>${esc(e.message)}</div>`;
    $(".back", box).onclick = closeDetail;
  }
}

function closeDetail() {
  $("#detail").hidden = true;
  state.activeId = null;
  markActive();
}

/* ───────── 초기화 ───────── */
function segment(el, items, current, onPick) {
  el.innerHTML = items.map(([v, label]) => `<button type="button" role="radio" data-v="${v}" aria-checked="${v === current}">${esc(label)}</button>`).join("");
  bindSeg(el, onPick);
}
function bindSeg(el, onPick) {
  el.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
    el.querySelectorAll("button").forEach((x) => x.setAttribute("aria-checked", String(x === b)));
    onPick(b.dataset.v);
  }));
}

async function init() {
  initMap();
  state.meta = await api("/api/meta");
  Object.assign(state, { sido: saved.sido || "01", gu: saved.gu || "", prod: saved.prod || "B027", sort: saved.sort || "price" });
  if (!state.meta.sido[state.sido]) state.sido = "01";
  if (!state.meta.products[state.prod]) state.prod = "B027";

  $("#sido").innerHTML = Object.entries(state.meta.sido).map(([c, n]) => `<option value="${c}">${esc(n)}</option>`).join("");
  $("#sido").value = state.sido;
  segment($("#fuel"), Object.entries(state.meta.products), state.prod, (v) => { state.prod = v; persist(); loadStations(); });
  $("#sort").querySelectorAll("button").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.v === state.sort)));
  bindSeg($("#sort"), (v) => { state.sort = v; persist(); loadStations(); });

  $("#sido").addEventListener("change", async (e) => { state.sido = e.target.value; state.gu = ""; closeDetail(); await loadDistricts(); persist(); loadStations(); });
  $("#gu").addEventListener("change", (e) => { state.gu = e.target.value; closeDetail(); persist(); loadStations(); });
  $("#refresh").addEventListener("click", () => loadStations(true));
  $("#q").addEventListener("input", (e) => { state.q = e.target.value; renderList(); });

  $("#list").addEventListener("click", (e) => { const li = e.target.closest(".item"); if (li) select(li.dataset.id); });
  $("#list").addEventListener("keydown", (e) => {
    if ((e.key === "Enter" || e.key === " ") && e.target.classList.contains("item")) { e.preventDefault(); select(e.target.dataset.id); }
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("#detail").hidden) closeDetail(); });

  initKeyDialog();
  await loadDistricts();
  await loadStations();
}

function initKeyDialog() {
  if (!state.meta.key_editable) return;
  const dlg = $("#keyDialog");
  $("#keyBtn").hidden = false;
  $("#keyBtn").addEventListener("click", () => { $("#keyErr").hidden = true; dlg.showModal(); $("#keyInput").focus(); });
  $("#keyCancel").addEventListener("click", () => dlg.close());
  $("#keyForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api("/api/key", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ key: $("#keyInput").value }) });
      dlg.close();
      state.meta.has_key = true;
      await loadDistricts();
      loadStations(true);
    } catch (err) {
      $("#keyErr").textContent = err.message; $("#keyErr").hidden = false;
    }
  });
}

init().catch((e) => { setStatus("error", e.message); });

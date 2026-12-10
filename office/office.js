/* Pixel-art office — a real walled floor plan rendered on canvas.
 * Walls + doorways, detailed desks/computers/office chairs, a cafeteria with appliances,
 * decor, ceiling-light glow, richer characters with name plates, and live activity labels.
 * Vanilla JS, no deps, runs from file://. Depends on globals in data.js.
 * Procedural art only (no external tilesets). Vibe inspired by munder-difflin. */
(function () {
  "use strict";

  const TILE = 16, GRID_W = 56, GRID_H = 36, LOGW = GRID_W * TILE, LOGH = GRID_H * TILE;
  const MIN_PER_SEC = 3;

  const $ = (id) => document.getElementById(id);
  const rand = (a, b) => a + Math.random() * (b - a);
  const randint = (a, b) => Math.floor(rand(a, b + 1));
  const pick = (a) => a[Math.floor(Math.random() * a.length)];
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  // every variable string is escaped once, where it meets innerHTML
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  // DOM writes only on change, editing the text node in place so no node is re-created
  const setText = (el, t) => { t = String(t); const n = el.firstChild; if (n && n.nodeType === 3 && !n.nextSibling) { if (n.data !== t) n.data = t; } else if (el.textContent !== t) el.textContent = t; };
  const setProp = (el, k, v) => { if (el[k] !== v) el[k] = v; };
  const clip = (t, n) => t.length > n ? t.slice(0, n - 1) + "…" : t;
  const md = (h) => h.replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>").replace(/`([^`]+)`/g, "<code>$1</code>");  // on escaped text only
  const first = (n) => n.split(" ")[0];
  const initials = (n) => n.split(" ").map((w) => w[0]).slice(0, 2).join("").toUpperCase();
  const colorOf = (role) => (CHAPTERS[ROLE_CHAPTER[role]] || {}).color || "#8891a5";
  // dark or white initials, whichever keeps 4.5:1 on that avatar colour (relative luminance split)
  const inkOn = (hex) => { const l = [1, 3, 5].map((i) => { const c = parseInt(hex.slice(i, i + 2), 16) / 255; return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); }); return 0.2126 * l[0] + 0.7152 * l[1] + 0.0722 * l[2] > 0.18 ? "#0b0d10" : "#fff"; };
  const who = (p) => '<span class="who" data-id="' + p.id + '" style="--c:' + colorOf(p.role) + '">' + esc(first(p.name)) + "</span>";
  const shuffle = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = randint(0, i);[a[i], a[j]] = [a[j], a[i]]; } return a; };
  const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)");

  const TEAM_COLORS = { leadership: "#64748b", atlas: "#db2777", nova: "#65a30d", orion: "#dc2626", platform: "#f59e0b", upskilling: "#14b8a6" };
  // one status palette for pill dots, roster dots and stat chips (mirrors the --st-* tokens in styles.css)
  const ST_COLORS = { work: "#5db0ff", review: "#b48cff", test: "#ff8fc2", meet: "#f6b24a", break: "#949eaf" };

  // Rooms are walled (perimeter walls with carved doorways). (tx,ty,tw,th) = interior floor.
  const ROOMS_DEF = [
    { id: "leadership", team: "leadership", kind: "team", label: "LEADERSHIP", tx: 1, ty: 1, tw: 13, th: 10 },
    { id: "allhands", kind: "meeting", label: "ALL-HANDS", tx: 15, ty: 1, tw: 16, th: 10 },
    { id: "atlas", team: "atlas", kind: "team", label: "TEAM ATLAS", tx: 32, ty: 1, tw: 23, th: 10 },
    { id: "nova", team: "nova", kind: "team", label: "TEAM NOVA", tx: 1, ty: 12, tw: 26, th: 10 },
    { id: "orion", team: "orion", kind: "team", label: "TEAM ORION", tx: 28, ty: 12, tw: 27, th: 10 },
    { id: "platform", team: "platform", kind: "team", label: "PLATFORM", tx: 1, ty: 23, tw: 16, th: 12 },
    { id: "cafeteria", kind: "cafeteria", label: "CAFETERIA · THE HUB", tx: 18, ty: 23, tw: 18, th: 12 },
    { id: "upskilling", team: "upskilling", kind: "team", label: "UPSKILLING · L&D", tx: 37, ty: 23, tw: 18, th: 12 },
  ];
  const roomById = (id) => ROOMS_DEF.find((r) => r.id === id);
  const DOORS = [
    { x: 14, y: 5 }, { x: 14, y: 6 }, { x: 31, y: 5 }, { x: 31, y: 6 },
    { x: 27, y: 16 }, { x: 27, y: 17 }, { x: 17, y: 28 }, { x: 17, y: 29 }, { x: 36, y: 28 }, { x: 36, y: 29 },
    { x: 7, y: 11 }, { x: 8, y: 11 }, { x: 22, y: 11 }, { x: 23, y: 11 }, { x: 45, y: 11 }, { x: 46, y: 11 },
    { x: 9, y: 22 }, { x: 10, y: 22 }, { x: 30, y: 22 }, { x: 31, y: 22 }, { x: 46, y: 22 }, { x: 47, y: 22 },
  ];

  const FILES = ["PixelPanel.tsx", "Avatar.tsx", "hive.ts", "router.ts", "memory.ts", "Board.tsx", "office.ts", "api.ts", "floor.ts"];
  const ACTIVITIES = {
    developer: ["editing {file}", "running tests", "fixing {f}", "compiling", "pushing a commit", "wiring the API", "updating the todo board"],
    senior_dev: ["refactoring {f}", "pairing on {f}", "profiling", "hardening {f}", "reviewing a branch"],
    reviewer: ["reviewing PR #{n}", "searching for skill files", "leaving comments", "checking security", "reading the diff"],
    qa: ["running tests", "reproducing #{n}", "writing a test", "verifying criteria", "filing a bug"],
    designer: ["editing {file}", "updating tokens", "sketching a flow", "fetching docs", "polishing states"],
    head_design: ["reviewing designs", "evolving the system", "critiquing a flow"],
    architect: ["editing the schema", "drawing the diagram", "writing an ADR", "fetching docs", "spiking {f}"],
    principal_architect: ["reviewing contracts", "writing an ADR", "assessing scale"],
    pm: ["updating the todo board", "grooming the backlog", "writing the spec", "fetching docs", "planning the sprint"],
    head_product: ["reviewing metrics", "prioritizing", "aligning stakeholders"],
    director: ["reviewing OKRs", "unblocking a dep", "prepping the board"],
    integrator: ["cutting a release", "smoke-testing", "updating CI", "rotating secrets", "watching the deploy"],
    devops_lead: ["reviewing the pipeline", "checking prod", "planning rollout"],
    qa_lead: ["setting test strategy", "triaging flaky tests", "reviewing coverage"],
    researcher: ["scraping GitHub trending", "reading Medium", "scanning Hacker News", "benchmarking a repo", "web-searching best practices"],
    trainer: ["writing a playbook", "prepping a session", "updating onboarding", "recording a how-to"],
    hr: ["reviewing growth plans", "checking team health", "planning staffing"],
    compliance: ["auditing for policy", "updating the checklist", "reviewing a license"],
  };
  const fillAct = (t) => t.replace("{file}", pick(FILES)).replace("{f}", pick(FEATURES)).replace("{n}", randint(120, 980));
  const MEETING_SHORT = { standup: "stand-up", council: "council", design: "design review", arch: "arch sync", upskill: "research", lunch: "lunch" };

  // ---------- canvas ----------
  const canvas = $("floor"), bg = document.createElement("canvas");  // bg caches the static layers
  let ctx = canvas.getContext("2d"), bgKey = "";
  const STACKED = matchMedia("(max-width: 899px), (max-height: 539px)");
  function fit() {
    const wrap = $("floorwrap"), dpr = window.devicePixelRatio || 1;
    const sw = wrap.clientWidth || LOGW, sh = wrap.clientHeight || LOGH;
    // k = device px per logical px, snapped so one tile is a whole number of device px (no seams, no resampling)
    const k = clamp(Math.floor((STACKED.matches ? sw / LOGW : Math.min(sw / LOGW, sh / LOGH)) * dpr * TILE) / TILE, 1 / TILE, 4);
    if (k === S.k && k / dpr === S.cssScale) return;  // re-assigning canvas.width would clear it for nothing
    canvas.width = LOGW * k; canvas.height = LOGH * k;
    canvas.style.width = canvas.width / dpr + "px"; canvas.style.height = canvas.height / dpr + "px";
    S.k = k; S.cssScale = k / dpr;
    if (S.people.length) render();  // a resized canvas stays blank until the next frame
  }
  function viewXform() {  // whole-tile device scale and whole-pixel offset, shared by render, paintStatic and toLogical
    const v = S.view, s = Math.round(S.k * v.z * TILE) / TILE;
    return { s: s, tx: Math.round(LOGW * S.k / 2 - v.cx * s), ty: Math.round(LOGH * S.k / 2 - v.cy * s) };
  }
  function setZoom(z, ax = S.view.cx, ay = S.view.cy) {  // keeps logical point (ax, ay) under the same screen spot
    const v = S.view, nz = clamp(Math.round(z * 1e4) / 1e4, 1, 4), hw = LOGW / 2 / nz, hh = LOGH / 2 / nz;
    v.cx = clamp(ax - (ax - v.cx) * v.z / nz, hw, LOGW - hw); v.cy = clamp(ay - (ay - v.cy) * v.z / nz, hh, LOGH - hh); v.z = nz;
    canvas.classList.toggle("zoomed", nz > 1);
  }
  const zoomBy = (f, ax, ay) => setZoom(S.view.z * f, ax, ay);
  const fitFloor = () => setZoom(1);
  function fitRoom(rm) { S.view.cx = (rm.tx + rm.tw / 2) * TILE; S.view.cy = (rm.ty + rm.th / 2) * TILE; setZoom(Math.min(LOGW / (rm.tw * TILE + 32), LOGH / (rm.th * TILE + 32))); }
  function focusPersonOnFloor(p) {  // pans a zoomed floor to p unless p is already well inside the view
    const v = S.view;
    if (!p || v.z === 1 || (Math.abs(p.x - v.cx) < LOGW / 2 / v.z - 32 && Math.abs(p.y - v.cy) < LOGH / 2 / v.z - 32)) return;
    v.cx = p.x; v.cy = p.y; setZoom(v.z);
  }

  // ---------- state ----------
  const S = {
    people: [], byId: {}, wall: null, lights: [], auto: true, speed: 2, simMin: 9 * 60, day: 1,
    filter: "all", chapterFilter: "all", selected: null, selectedKind: null, hover: null, time: 0,
    meetings: [], talks: [], envelopes: [], ticketSeq: 100, skillsAdopted: 0,
    chatQueue: [], pending: [],  // pending = council decisions awaiting your sign-off, { outcome, left } in sim-minutes
    k: 0, cssScale: 1, view: { z: 1, cx: LOGW / 2, cy: LOGH / 2 }, mouse: null, locate: null, dayFade: 0,
    today: { shipped: 0, decisions: 0, improvements: 0, requests: 0 },
    nextStandup: 9 * 60 + 25, nextReview: 9 * 60 + 80, nextDecision: 9 * 60 + 140, nextChapter: 9 * 60 + 55, nextUpskill: 9 * 60 + 30, lunchDone: false, standupIdx: 0, chapterIdx: 0,
  };

  // ---------- content ----------
  const fillTask = (t) => t.replace("{f}", pick(FEATURES)).replace("{n}", randint(120, 940));
  function assignTask(p) {
    p.task = fillTask(pick(TASKS_BY_ROLE[p.role] || ["Working on {f}"])); p.progress = rand(2, 22);
    p.rate = (0.5 + p.years / 24) * rand(0.8, 1.3); p.status = "starting"; p.startTimer = rand(2, 4.5);
    p.ticket = "DT-" + (++S.ticketSeq); p.activity = fillAct(pick(ACTIVITIES[p.role] || ["working"])); p.actTimer = rand(4, 8);
  }
  const statusKind = (p) => p.status === "break" || p.pendingStatus === "break" ? "break" : p.busy || p.status === "meeting" ? "meet"
    : p.role === "reviewer" ? "review" : p.role === "qa" || p.role === "qa_lead" ? "test" : "work";
  const meetingOf = (p) => S.meetings.find((m) => m.people.includes(p));
  const meetingName = (m) => m.kind === "chapter" ? CHAPTERS[m.key].label.toLowerCase() + " sync" : MEETING_SHORT[m.kind];
  function statusWord(p) {  // shared by pills, the hover card, the roster and the cards
    const m = p.busy && meetingOf(p);
    if (m) return (p.walking ? "heading to " : "") + meetingName(m);
    if (p.walking) return "heading to desk";
    if (p.talkWith && p.status === "messaging") return "→ " + first(p.talkWith.name);
    if (p.talkWith && p.status === "awaiting") return "note from " + first(p.talkWith.name);
    return p.status === "working" ? p.activity : STATUS_WORDS[p.status] || "working";
  }

  // ---------- build ----------
  function placeDesks(area, n) {  // whole-px columns; max = the widest pill text that still leaves a gap to the next desk
    const cols = Math.min(n, Math.max(2, Math.round(area.w / 4))), rows = Math.ceil(n / cols);
    const stepX = area.w / cols, stepY = area.h / rows, out = [];
    for (let i = 0; i < n; i++) { const c = i % cols, rr = Math.floor(i / cols); out.push({ px: Math.round((area.x + stepX * (c + 0.5)) * TILE) - 14, ty: Math.round(area.y + stepY * rr), max: Math.floor(stepX * TILE) - 15 }); }
    return out;
  }
  function buildWalls() {
    const w = Array.from({ length: GRID_H }, () => new Array(GRID_W).fill(false));
    for (let x = 0; x < GRID_W; x++) { w[0][x] = true; w[GRID_H - 1][x] = true; }
    for (let y = 0; y < GRID_H; y++) { w[y][0] = true; w[y][GRID_W - 1] = true; }
    ROOMS_DEF.forEach((r) => {
      for (let x = r.tx - 1; x <= r.tx + r.tw; x++) { if (x >= 0 && x < GRID_W) { w[clamp(r.ty - 1, 0, GRID_H - 1)][x] = true; w[clamp(r.ty + r.th, 0, GRID_H - 1)][x] = true; } }
      for (let y = r.ty - 1; y <= r.ty + r.th; y++) { if (y >= 0 && y < GRID_H) { w[y][clamp(r.tx - 1, 0, GRID_W - 1)] = true; w[y][clamp(r.tx + r.tw, 0, GRID_W - 1)] = true; } }
    });
    DOORS.forEach((d) => { if (w[d.y]) w[d.y][d.x] = false; });
    return w;
  }
  function build() {
    S.wall = buildWalls();
    S.lights = ROOMS_DEF.map((r) => ({ x: (r.tx + r.tw / 2) * TILE, y: (r.ty + r.th / 2) * TILE, rad: Math.max(r.tw, r.th) * TILE * 0.7 }));
    ROOMS_DEF.forEach((r) => { if (r.kind !== "team") return; r.cooler = { x: (r.tx + r.tw - 1) * TILE + 6, y: (r.ty + r.th - 1) * TILE + 2 }; });
    ROOMS_DEF.forEach((z) => {
      if (z.kind !== "team") return;
      const members = PEOPLE.filter((p) => p.team === z.team);
      const area = { x: z.tx + 1, y: z.ty + 4, w: z.tw - 2, h: z.th - 5 };
      const slots = placeDesks(area, members.length);
      members.forEach((person, i) => {
        const s = slots[i] || slots[slots.length - 1];
        const hx = s.px + 13, hy = s.ty * TILE + 30, idx = PEOPLE.indexOf(person);
        const p = Object.assign({}, person, {
          deskX: s.px, deskY: s.ty * TILE + 7, x: hx, y: hy, hx: hx, hy: hy, pillMax: s.max, flash: 0, talkWith: null, req: null, inbox: [], awaitingReply: false,
          path: [], pendingStatus: "working", walking: false, facing: "up", busy: false, bob: 0, phase: rand(0, 6.28),
          skin: SKIN_TONES[idx % SKIN_TONES.length], hair: HAIR_COLORS[idx % HAIR_COLORS.length], hairStyle: idx % 6, shirt: colorOf(person.role), speed: rand(42, 62),
          chapter: ROLE_CHAPTER[person.role] || "product",
        });
        assignTask(p); S.people.push(p); S.byId[p.id] = p;
      });
    });
  }
  function buildLegend() {  // "Platform" is both a squad and a chapter, so both get a qualifier
    const li = (c, t, cls) => '<span class="li"><i class="sw' + cls + '" style="background:' + c + '"></i>' + esc(t) + "</span>";
    $("legend").innerHTML = '<div class="lrow"><span class="lgrp">Squads · rooms</span>' + Object.keys(TEAMS).map((t) => li(TEAM_COLORS[t], t === "platform" ? "Platform squad" : TEAMS[t].name, " room")).join("") + "</div>" +
      '<div class="lrow"><span class="lgrp">Chapters · shirts</span>' + Object.keys(CHAPTERS).map((k) => li(CHAPTERS[k].color, k === "platform" ? "Platform chapter" : CHAPTERS[k].label, "")).join("") + "</div>";
  }

  // ---------- draw primitives ----------
  const r = (x, y, w, h, c) => { ctx.fillStyle = c; ctx.fillRect(x, y, w, h); };
  function roundRect(x, y, w, h, rad) { ctx.beginPath(); ctx.moveTo(x + rad, y); ctx.arcTo(x + w, y, x + w, y + h, rad); ctx.arcTo(x + w, y + h, x, y + h, rad); ctx.arcTo(x, y + h, x, y, rad); ctx.arcTo(x, y, x + w, y, rad); ctx.closePath(); }
  function disc(x, y, rad, c) { ctx.fillStyle = c; ctx.beginPath(); ctx.arc(x, y, rad, 0, 7); ctx.fill(); }
  function ring(x, y, rx, ry, c, lw) { ctx.beginPath(); ctx.ellipse(x, y, rx, ry, 0, 0, 7); ctx.strokeStyle = c; ctx.lineWidth = lw; ctx.stroke(); }
  const isWall = (x, y) => S.wall[y] && S.wall[y][x];
  function hexA(hex, a) { const n = parseInt(hex.slice(1), 16); return "rgba(" + ((n >> 16) & 255) + "," + ((n >> 8) & 255) + "," + (n & 255) + "," + a + ")"; }

  function drawFloor() {
    for (let ty = 0; ty < GRID_H; ty++) for (let tx = 0; tx < GRID_W; tx++) {
      if (isWall(tx, ty)) continue;
      r(tx * TILE, ty * TILE, TILE, TILE, (tx + ty) % 2 === 0 ? "#545c66" : "#58606a");
      ctx.fillStyle = "rgba(0,0,0,.06)"; ctx.fillRect(tx * TILE, ty * TILE, TILE, 1); ctx.fillRect(tx * TILE, ty * TILE, 1, TILE);
    }
    // neutral carpet; each squad room carries its squad colour, the cafeteria a warm floor
    ROOMS_DEF.forEach((rm) => {
      if (rm.team) { ctx.fillStyle = hexA(TEAM_COLORS[rm.team], 0.13); ctx.fillRect(rm.tx * TILE, rm.ty * TILE, rm.tw * TILE, rm.th * TILE); }
      if (rm.kind === "cafeteria") { ctx.fillStyle = "rgba(170,128,74,.22)"; ctx.fillRect(rm.tx * TILE, rm.ty * TILE, rm.tw * TILE, rm.th * TILE); }
    });
  }
  function drawLights() {
    ctx.save(); ctx.globalCompositeOperation = "lighter";
    S.lights.forEach((l) => { const g = ctx.createRadialGradient(l.x, l.y, 0, l.x, l.y, l.rad); g.addColorStop(0, "rgba(255,240,208,0.08)"); g.addColorStop(1, "rgba(255,240,208,0)"); ctx.fillStyle = g; ctx.beginPath(); ctx.arc(l.x, l.y, l.rad, 0, 7); ctx.fill(); });
    ctx.restore();
  }
  function drawWalls() {
    for (let ty = 0; ty < GRID_H; ty++) for (let tx = 0; tx < GRID_W; tx++) {
      if (!isWall(tx, ty)) continue;
      const x = tx * TILE, y = ty * TILE;
      r(x, y, TILE, TILE, "#2f343d");
      if (isWall(tx, ty + 1)) r(x + 6, y, 4, TILE, "#a39a84");  // one continuous edge down a vertical run, not a cap per tile
      else { r(x, y, TILE, 3, "#c7bda4"); r(x, y + 3, TILE, 1, "#1f232a"); r(x, y + TILE - 2, TILE, 2, "#23272e"); ctx.fillStyle = "rgba(0,0,0,.18)"; ctx.fillRect(x, y + TILE, TILE, 3); }
      r(x, y, 1, TILE, "rgba(255,255,255,.04)");
    }
  }
  function drawWallDecor() {
    // fire extinguishers, whiteboards, clock mounted on interior-facing walls
    const ext = [{ x: 9, y: 1 }, { x: 44, y: 1 }, { x: 8, y: 23 }, { x: 35, y: 12 }, { x: 28, y: 23 }];
    ext.forEach((e) => { const x = e.x * TILE, y = e.y * TILE; r(x + 6, y + 4, 4, 8, "#d0392b"); r(x + 6, y + 3, 4, 2, "#111"); r(x + 7, y + 6, 2, 3, "#f4c84a"); });
    const wb = [{ x: 26, y: 1 }, { x: 46, y: 1 }];
    wb.forEach((b) => { const x = b.x * TILE, y = b.y * TILE; r(x, y + 2, 44, 11, "#eef1f4"); ctx.strokeStyle = "#8a8f98"; ctx.strokeRect(x + .5, y + 2.5, 43, 10); r(x + 3, y + 5, 18, 1.5, "#4a8"); r(x + 3, y + 8, 26, 1.5, "#48c"); r(x + 3, y + 11, 12, 1.5, "#c58"); });
    // wall clock in leadership
    const cx = 11 * TILE, cy = 1 * TILE + 8;
    disc(cx, cy, 5, "#e9e6dc"); ctx.strokeStyle = "#333"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(cx, cy - 4); ctx.moveTo(cx, cy); ctx.lineTo(cx + 3, cy); ctx.stroke();
  }

  function drawRoomsFurniture() {
    ROOMS_DEF.forEach((rm) => {
      if (rm.kind === "meeting") confTable(rm);
      else if (rm.kind === "cafeteria") cafeteria(rm);
      else if (rm.kind === "team") { teamTable(rm); if (rm.cooler) waterCooler(rm.cooler.x, rm.cooler.y); }
    });
    // potted plants in corners of the floor
    [{ x: 14, y: 12 }, { x: 54, y: 12 }, { x: 1, y: 22 }, { x: 54, y: 34 }, { x: 16, y: 34 }].forEach((p) => plant(p.x * TILE, p.y * TILE));
  }
  function confTable(rm) {
    const x = rm.tx * TILE + 16, y = rm.ty * TILE + rm.th * TILE / 2 - 8, w = rm.tw * TILE - 34, h = 16;
    rug(x - 8, y - 12, w + 16, h + 26, "#3a4a5a");
    r(x, y, w, h, "#7a4f2c"); r(x, y, w, 3, "#9c6b3f");
    for (let s = x + 8; s < x + w - 4; s += 16) { chair(s, y - 8); chair(s, y + h + 2); }
    r(x + w / 2 - 5, y + 4, 10, 8, "#3f9158"); // centerpiece plant
    // projector screen on top wall (flush, above the plate band)
    r(rm.tx * TILE + rm.tw * TILE / 2 - 14, rm.ty * TILE, 28, 3, "#e8e8ee");
  }
  // the stand-up table sits right-aligned below the plate band, so no chair covers the room plate
  function teamTableGeom(rm) { const w = Math.min(rm.tw * TILE - 10, 70); return { x: (rm.tx + rm.tw) * TILE - w - 8, y: rm.ty * TILE + 30, w: w, h: 11 }; }
  function teamTable(rm) {
    const g = teamTableGeom(rm);
    r(g.x, g.y, g.w, g.h, "#7a4f2c"); r(g.x, g.y, g.w, 2, "#9c6b3f");
    for (let s = g.x + 8; s < g.x + g.w - 4; s += 16) { chair(s, g.y - 7); chair(s, g.y + g.h + 1); }
  }
  function cafeteria(rm) {
    const bx = rm.tx * TILE, by = rm.ty * TILE, bw = rm.tw * TILE, bh = rm.th * TILE;
    // counter along top
    r(bx + 6, by + 16, bw - 12, 12, "#b9bec6"); r(bx + 6, by + 16, bw - 12, 2, "#d6dade");
    r(bx + 14, by + 19, 7, 6, "#2b2f36"); r(bx + 16, by + 14, 2, 5, "#9aa"); // sink + faucet
    r(bx + 30, by + 18, 9, 7, "#3a3f49"); r(bx + 31, by + 19, 7, 3, "#8fd1ff"); // microwave
    // fridge
    r(bx + bw - 22, by + 14, 14, 24, "#dfe3e8"); r(bx + bw - 22, by + 26, 14, 1, "#9aa"); r(bx + bw - 11, by + 17, 1.5, 7, "#8a929c"); r(bx + bw - 11, by + 28, 1.5, 7, "#8a929c");
    // vending machine
    r(bx + 6, by + bh - 24, 12, 22, "#2b3a55"); r(bx + 8, by + bh - 22, 8, 12, "#7fb0ff"); for (let i = 0; i < 3; i++) for (let j = 0; j < 2; j++) r(bx + 9 + j * 4, by + bh - 20 + i * 4, 2, 2, ["#e7483b", "#f4c84a", "#49b36a"][(i + j) % 3]); r(bx + 8, by + bh - 8, 8, 2, "#111");
    // coffee machine
    r(bx + 22, by + bh - 22, 9, 10, "#3a3f49"); r(bx + 24, by + bh - 14, 5, 3, "#1a1d22"); r(bx + 24, by + bh - 20, 5, 2, "#c0392b");
    // round table + stools
    const tx = bx + bw / 2 + 6, tyy = by + bh - 40; disc(tx, tyy, 9, "#8a5a34"); disc(tx, tyy, 9, "rgba(0,0,0,0)"); ctx.strokeStyle = "#6f4a28"; ctx.stroke();
    [[-13, 0], [13, 0], [0, -12], [0, 12]].forEach((o) => disc(tx + o[0], tyy + o[1], 4, "#444a56"));
    // shelving on right wall
    for (let i = 0; i < 3; i++) { r(bx + bw - 8, by + 6 + i * 6, 6, 4, "#6b4423"); r(bx + bw - 7, by + 6 + i * 6, 1.5, 4, "#c04"); r(bx + bw - 5, by + 6 + i * 6, 1.5, 4, "#2a2"); }
  }
  function rug(x, y, w, h, c) { ctx.fillStyle = c; roundRect(x, y, w, h, 3); ctx.fill(); ctx.strokeStyle = "rgba(255,255,255,.08)"; ctx.lineWidth = 1; roundRect(x + 2, y + 2, w - 4, h - 4, 2); ctx.stroke(); }
  function plant(x, y) { r(x + 4, y + 10, 8, 6, "#8a5a34"); disc(x + 8, y + 6, 7, "#3f8f58"); disc(x + 5, y + 4, 3.5, "#57b06e"); disc(x + 11, y + 5, 3, "#4f9f63"); }
  function waterCooler(x, y) { r(x, y - 10, 8, 12, "#dfe3e8"); r(x + 1, y - 14, 6, 6, "#7fc6ff"); r(x + 2, y + 2, 6, 3, "#8a929c"); }
  function chair(cx, cy) { r(cx - 4, cy - 3, 8, 7, "#3b3f49"); r(cx - 4, cy - 4, 8, 2, "#4a505c"); r(cx - 1, cy + 4, 2, 2, "#2a2d34"); }
  function officeChair(cx, cy) { disc(cx, cy, 5, "#2d313a"); disc(cx, cy, 3.5, "#3b414c"); r(cx - 4, cy - 6, 8, 3, "#444b57"); for (let a = 0; a < 5; a++) { const an = a / 5 * 6.283; r(cx + Math.cos(an) * 5 - 0.5, cy + Math.sin(an) * 5 - 0.5, 1.5, 1.5, "#23262c"); } }

  function drawDesk(p) {
    const x = p.deskX, y = p.deskY;
    officeChair(x + 14, y + 22);
    r(x, y + 10, 28, 3, "#5f4026"); r(x, y, 28, 11, "#9c6b3f"); r(x, y, 28, 2, "#b98a5a");
    // monitor + content
    r(x + 8, y - 9, 13, 9, "#11161d"); r(x + 9, y - 8, 11, 7, "#0e1620"); r(x + 13, y + 0, 3, 2, "#2a3340"); r(x + 10, y + 2, 9, 1, "#3a4350");
    const lit = colorOf(p.role);
    r(x + 10, y - 7, 9, 1, lit); r(x + 10, y - 5, 6, 1, "rgba(255,255,255,.45)"); r(x + 10, y - 3, 7, 1, "rgba(255,255,255,.25)");
    // keyboard + mouse
    r(x + 6, y + 6, 13, 3, "#cfd3da"); r(x + 21, y + 7, 3, 2, "#cfd3da");
  }
  function drawCursor(p) { if (!p.walking && p.status === "working" && Math.floor(S.time * 2) % 2 === 0) r(p.deskX + 10, p.deskY - 1, 3, 1, "#9ff0e6"); }
  function drawPerson(p) {
    const x = Math.round(p.x), y = Math.round(p.y + p.bob), sw = p.walking && !reduceMotion.matches ? (Math.floor(S.time * 10) % 2 ? 1.5 : -1.5) : 0;
    ctx.fillStyle = "rgba(0,0,0,.3)"; ctx.beginPath(); ctx.ellipse(x, y, 6.5, 2.6, 0, 0, 7); ctx.fill();
    if (S.selectedKind === "person" && p.id === S.selected) { ring(x, y, 9.5, 4, TEAM_COLORS[p.team], 2); ctx.strokeStyle = "#fff"; ctx.lineWidth = 0.8; ctx.stroke(); }
    else if (p === S.hover) ring(x, y, 8.5, 3.6, "rgba(255,255,255,.85)", 1);
    if (S.chapterFilter !== "all" && matches(p)) ring(x, y, 8.5, 3.6, CHAPTERS[S.chapterFilter].color, 1.6);
    // 1 px dark outline so sprites read on any floor
    const OL = "#15171c"; r(x - 4 + sw, y - 7, 4.6, 9, OL); r(x - sw, y - 7, 4.6, 9, OL); r(x - 6.4, y - 14, 12.8, 10, OL); disc(x, y - 17.3, 5.1, OL);
    r(x - 3 + sw, y - 6, 2.6, 6, "#2f3340"); r(x + 1 - sw, y - 6, 2.6, 6, "#2f3340");
    r(x - 3 + sw, y - 1, 2.6, 2, "#1b1d22"); r(x + 1 - sw, y - 1, 2.6, 2, "#1b1d22"); // shoes
    r(x - 4.2, y - 13, 8.4, 8, p.shirt); r(x - 4.2, y - 13, 8.4, 1.6, "rgba(255,255,255,.18)");
    r(x - 5.4, y - 12, 1.8, 6, p.shirt); r(x + 3.6, y - 12, 1.8, 6, p.shirt);
    r(x - 1.5, y - 13, 3, 3, hexA("#000000", 0.14)); // collar hint
    disc(x, y - 17, 4, p.skin); // head
    hair(x, y - 20, p.hair, p.hairStyle);
    if (p.facing !== "up") { r(x - 1.8, y - 17.5, 1.2, 1.3, "#222"); r(x + 0.7, y - 17.5, 1.2, 1.3, "#222"); }
  }
  function hair(x, y, c, style) {
    if (style === 3) { disc(x, y + 1, 3.6, c); r(x - 3.6, y + 1, 7.2, 2, c); return; } // short/bald-ish
    r(x - 4, y - 1, 8, 3.4, c); // cap
    if (style === 0) { r(x - 4, y - 1, 1.8, 5, c); r(x + 2.2, y - 1, 1.8, 5, c); }
    else if (style === 1) { r(x - 4, y - 1, 8, 1.6, c); r(x - 4, y - 1, 2.4, 4, c); }
    else if (style === 2) { disc(x, y - 3, 2.4, c); r(x - 4, y - 1, 8, 2, c); } // bun
    else if (style === 4) { r(x - 4, y - 1, 8, 2, c); r(x + 2.6, y + 1, 2, 6, c); } // ponytail
    else { r(x - 4.2, y - 1, 8.4, 3.2, c); r(x - 4.2, y - 1, 1.6, 5, c); r(x + 2.6, y - 1, 1.6, 5, c); }
  }
  function fitText(t, maxW) { if (ctx.measureText(t).width <= maxW) return t; while (t.length > 1 && ctx.measureText(t + "…").width > maxW) t = t.slice(0, -1); return t + "…"; }
  function drawNamePlate(p) {
    const x = Math.round(p.x), y = Math.round(p.y + p.bob), nm = first(p.name), nw = Math.ceil(ctx.measureText(nm).width), l = Math.round(x - nw / 2 - 2.5);
    ctx.fillStyle = "rgba(10,12,14,.8)"; roundRect(l, y + 2, nw + 5, 8, 2); ctx.fill();
    ctx.fillStyle = "#fff"; ctx.fillText(nm, l + 2.5, y + 8);
  }
  const PILL_BG = { meeting: "#fde3a7", break: "#d6f0de", messaging: "#d8e6fd", awaiting: "#e7e1fb", starting: "#eceae2" };
  function drawStatusPill(p, e) {
    const f = focus(p);
    if (!f && (!matches(p) || p.walking || p.busy)) return;  // walkers and attendees: their legs and the room chip say it
    const x = Math.round(p.x), y = Math.round(p.y + p.bob), dot = ST_COLORS[statusKind(p)], flash = p.flash > 0;
    // below 1:1 a status dot replaces the pill unless someone is talking or on your request
    if (!flash && !f && e < 1 && p.status !== "messaging" && p.status !== "awaiting" && !p.req) { r(x - 2.5, y - 28, 5, 5, "#15171c"); r(x - 1.5, y - 27, 3, 3, dot); return; }
    const text = flash ? fitText("done " + p.flashTicket, p.pillMax) : f ? statusWord(p) : fitText(statusWord(p), p.pillMax);
    const w = Math.ceil(ctx.measureText(text).width) + 11, px = Math.round(x - w / 2), yy = y - 34;
    ctx.fillStyle = flash ? "#46d17f" : p.walking ? "#e6e9ee" : PILL_BG[p.status] || "#f6f4ec"; roundRect(px, yy, w, 9, 2); ctx.fill();
    if (!flash && p.status === "working" && !p.walking) { ctx.save(); ctx.clip(); r(px, yy, w * Math.min(1, p.progress / 100), 9, p.req ? "#bfdbfe" : "#cdeccf"); ctx.restore(); }
    ctx.strokeStyle = p.req ? "#3b82f6" : "rgba(0,0,0,.35)"; ctx.lineWidth = p.req ? 0.9 : 0.6; ctx.stroke();
    r(px + 3, yy + 3, 3, 3, dot);
    ctx.fillStyle = "#1b1b1b"; ctx.fillText(text, px + 8, yy + 6.6);
  }
  function drawEnvelope(e) {
    if (e.t < 0) return;
    const t = Math.min(1, e.t), x = e.sx + (e.tx - e.sx) * t, y = e.sy + (e.ty - e.sy) * t - Math.sin(t * Math.PI) * 16;
    r(x - 5, y - 3, 10, 7, "#fbfaf4"); ctx.strokeStyle = "#3a3a3a"; ctx.lineWidth = .8; ctx.strokeRect(x - 5, y - 3, 10, 7);
    ctx.beginPath(); ctx.moveTo(x - 5, y - 3); ctx.lineTo(x, y + 1); ctx.lineTo(x + 5, y - 3); ctx.strokeStyle = "#c9765a"; ctx.stroke();
  }

  function glow(x, y, rad, rgb, a) { const g = ctx.createRadialGradient(x, y, 0, x, y, rad); g.addColorStop(0, "rgba(" + rgb + "," + a.toFixed(3) + ")"); g.addColorStop(1, "rgba(" + rgb + ",0)"); ctx.fillStyle = g; ctx.fillRect(x - rad, y - rad, 2 * rad, 2 * rad); }
  function drawAmbient() {  // warm washes at dawn and dusk; a multiply night darkens instead of fogging, lit by monitors and room lights
    const h = S.simMin / 60, warm = h < 10 ? 0.12 * (10 - h) : 0.16 * clamp(Math.min((h - 16) / 3, 20 - h), 0, 1), dark = 0.6 * clamp((h - 18) / 4, 0, 1);
    if (warm > 0) { ctx.fillStyle = "rgba(255,150,70," + warm.toFixed(3) + ")"; ctx.fillRect(0, 0, LOGW, LOGH); }
    if (dark <= 0) return;
    ctx.save(); ctx.globalCompositeOperation = "multiply"; ctx.fillStyle = "rgba(38,50,96," + dark.toFixed(3) + ")"; ctx.fillRect(0, 0, LOGW, LOGH);
    ctx.globalCompositeOperation = "lighter";
    S.people.forEach((p) => { if (!p.walking && !p.busy && p.status !== "break") glow(p.deskX + 14, p.deskY - 4, 18, "120,190,255", 0.32 * dark); });
    S.lights.forEach((l) => glow(l.x, l.y, l.rad * 0.55, "255,214,150", 0.12 * dark));
    ctx.restore();
  }
  function bustHair(cx, cy, c, style) {
    if (style === 3) { r(cx - 12, cy + 2, 3, 7, c); r(cx + 9, cy + 2, 3, 7, c); return; } // balding: side hair only
    r(cx - 12, cy - 11, 24, 8, c); // cap
    if (style === 0) { r(cx - 12, cy - 11, 5, 15, c); r(cx + 7, cy - 11, 5, 15, c); }
    else if (style === 1) { r(cx - 12, cy - 11, 24, 4, c); r(cx - 12, cy - 11, 7, 13, c); }
    else if (style === 2) { disc(cx, cy - 14, 6, c); }
    else if (style === 4) { r(cx + 7, cy - 6, 5, 17, c); }
    else { r(cx - 12, cy - 11, 5, 15, c); r(cx + 7, cy - 11, 5, 15, c); }
  }
  function drawCard(p, t) {  // hover card: constant on-screen size, kept inside the visible floor and off the person and their pill
    const u = Math.max(1, 1 / S.cssScale) / S.view.z, w = 96, h = 82, W = w * u, H = h * u, px = Math.round(p.x), py = Math.round(p.y);
    const x0 = -t.tx / t.s, y0 = -t.ty / t.s, x1 = (canvas.width - t.tx) / t.s, y1 = (canvas.height - t.ty) / t.s;
    let x = clamp(px - W / 2, x0 + 2, x1 - W - 2), y = py - H - 37;
    if (y < y0 + 2) { y = py + 14; if (y + H > y1 - 2) { y = clamp(py - H / 2, y0 + 2, y1 - H - 2); x = px + 14 + W < x1 ? px + 14 : px - 14 - W; } }
    ctx.save(); ctx.translate(x, y); ctx.scale(u, u);
    ctx.fillStyle = "rgba(0,0,0,.4)"; roundRect(2, 3, w, h, 5); ctx.fill();
    ctx.fillStyle = "#12151b"; roundRect(0, 0, w, h, 5); ctx.fill(); ctx.strokeStyle = TEAM_COLORS[p.team]; ctx.lineWidth = 1.5; ctx.stroke();
    const cx = w / 2, hy = 20;
    ctx.fillStyle = p.shirt; roundRect(cx - 16, 32, 32, 18, 8); ctx.fill();
    disc(cx, hy, 12, p.skin); bustHair(cx, hy, p.hair, p.hairStyle);
    r(cx - 4, hy - 1, 2.4, 2.8, "#222"); r(cx + 1.6, hy - 1, 2.4, 2.8, "#222"); r(cx - 2.5, hy + 5, 5, 1.4, "rgba(0,0,0,.3)");
    ctx.textAlign = "center";
    ctx.font = "bold 8px ui-sans-serif, sans-serif"; ctx.fillStyle = "#fff"; ctx.fillText(first(p.name), cx, h - 25);
    ctx.font = "6px ui-sans-serif, sans-serif"; ctx.fillStyle = "#c9d1dc"; ctx.fillText(fitText((ROLES[p.role] || {}).label || "", w - 10), cx, h - 16);
    r(8, h - 13, w - 16, 2, "rgba(255,255,255,.14)"); r(8, h - 13, (w - 16) * Math.min(1, p.progress / 100), 2, p.req ? "#5db0ff" : "#46d17f");
    ctx.fillStyle = "#9aa3b2"; ctx.fillText(fitText(p.ticket + " · " + statusWord(p), w - 10), cx, h - 4);
    ctx.restore();
  }
  function drawRoomPlates() {  // dark plate + squad tab, then one amber chip per meeting in the room, stacked so none reaches the decor
    ctx.font = "bold 7px ui-sans-serif, sans-serif";
    ROOMS_DEF.forEach((rm) => {
      const x = rm.tx * TILE + 3, y = rm.ty * TILE + 3, w = Math.ceil(ctx.measureText(rm.label).width) + 11;
      ctx.fillStyle = "rgba(12,14,18,.9)"; roundRect(x, y, w, 11, 2); ctx.fill();
      ctx.fillStyle = rm.team ? TEAM_COLORS[rm.team] : "#9aa3b2"; roundRect(x + 1.5, y + 1.5, 3, 8, 1); ctx.fill();
      ctx.fillStyle = "#fff"; ctx.fillText(rm.label, x + 7, y + 8.5);
      S.meetings.filter((m) => m.room === rm).forEach((m, i) => {
        const t = meetingName(m).toUpperCase(), cy = y + i * 13;
        ctx.fillStyle = "#f6b24a"; roundRect(x + w + 3, cy, Math.ceil(ctx.measureText(t).width) + 8, 11, 2); ctx.fill();
        ctx.fillStyle = "#1b1b1b"; ctx.fillText(t, x + w + 7, cy + 8.5);
      });
    });
  }
  function drawMarks() {  // room highlights (filter, meeting, selection), talk links and the locate ring
    const sel = S.selectedKind === "room" ? roomById(S.selected) : S.selectedKind === "team" ? ROOMS_DEF.find((rm) => rm.team === S.selected) : null;
    const amber = "rgba(246,178,74," + (reduceMotion.matches ? 0.7 : 0.55 + 0.3 * Math.sin(S.time * 4)).toFixed(2) + ")";
    ctx.lineWidth = 2;
    ROOMS_DEF.forEach((rm) => {
      const x = rm.tx * TILE, y = rm.ty * TILE, w = rm.tw * TILE, h = rm.th * TILE;
      if (S.filter !== "all" && rm.team !== S.filter) { ctx.fillStyle = "rgba(6,8,12,.35)"; ctx.fillRect(x, y, w, h); }
      if (rm === sel) { ctx.fillStyle = "rgba(255,255,255,.04)"; ctx.fillRect(x, y, w, h); }
      const c = rm === sel ? "rgba(255,255,255,.7)" : S.meetings.some((m) => m.room === rm) ? amber : rm.team === S.filter ? TEAM_COLORS[rm.team] : null;
      if (c) { ctx.strokeStyle = c; ctx.strokeRect(x + 1, y + 1, w - 2, h - 2); }
    });
    ctx.setLineDash([2, 2]); ctx.lineWidth = 0.8; ctx.strokeStyle = "rgba(255,255,255,.5)";
    S.talks.forEach((k) => { if (!matches(k.a) && !matches(k.b)) return; ctx.beginPath(); ctx.moveTo(k.a.x, k.a.y - 12); ctx.lineTo(k.b.x, k.b.y - 12); ctx.stroke(); });
    ctx.setLineDash([]);
    const lp = S.byId[S.locate];
    if (lp) { const rr = reduceMotion.matches ? 9 : 9 + 3 * Math.sin(S.time * 6); ring(lp.x, lp.y, rr, rr * 0.45, "#fff", 1.5); }
  }
  function paintStatic(t) {  // floor, walls, furniture and desks only change with the canvas size or the view
    const key = canvas.width + "x" + canvas.height + ":" + t.s + ":" + t.tx + ":" + t.ty;
    if (key === bgKey) return;
    bgKey = key; bg.width = canvas.width; bg.height = canvas.height;
    const main = ctx; ctx = bg.getContext("2d"); ctx.setTransform(t.s, 0, 0, t.s, t.tx, t.ty);
    r(0, 0, LOGW, LOGH, "#0b0d10"); drawFloor(); drawLights(); drawWalls(); drawWallDecor(); drawRoomsFurniture(); S.people.forEach(drawDesk);
    ctx = main;
  }
  function render() {
    if (S.k / (window.devicePixelRatio || 1) !== S.cssScale) return fit();  // DPR changed (other monitor, zoom): refit, fit() renders
    const t = viewXform(), e = t.s / (window.devicePixelRatio || 1), m = S.mouse && toLogical(S.mouse);
    S.hover = m ? personAt(m.x, m.y) : null;  // every frame, so the card follows whoever is under a still pointer
    paintStatic(t);
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.drawImage(bg, 0, 0); ctx.setTransform(t.s, 0, 0, t.s, t.tx, t.ty);
    if (!reduceMotion.matches) S.people.forEach(drawCursor);
    const order = S.people.slice().sort((a, b) => a.y - b.y);
    order.forEach((p) => { ctx.globalAlpha = matches(p) || focus(p) ? 1 : 0.22; drawPerson(p); }); ctx.globalAlpha = 1;
    drawAmbient();
    if (S.dayFade > 0) { ctx.fillStyle = "rgba(6,8,20," + (0.6 * S.dayFade / 1.2).toFixed(3) + ")"; ctx.fillRect(0, 0, LOGW, LOGH); }
    drawMarks();
    // label pass: last, so nothing covers a label and the night dims none (below 0.7 CSS px per logical px only focused people keep names)
    drawRoomPlates();
    ctx.font = "bold 6px ui-sans-serif, sans-serif";
    order.forEach((p) => { if (focus(p) || (matches(p) && e >= 0.7 && !(p.busy && !p.path.length))) drawNamePlate(p); });
    ctx.font = "6px ui-sans-serif, sans-serif";
    order.forEach((p) => drawStatusPill(p, e));
    S.envelopes.forEach(drawEnvelope);
    if (S.hover) drawCard(S.hover, t);
    const rm = m && !S.hover && roomAt(m.x, m.y), cur = S.hover || rm ? "pointer" : "", tip = rm ? (rm.team ? TEAMS[rm.team].name + ": click for the team" : rm.label + ": click for the room") : "";
    if (canvas.style.cursor !== cur) canvas.style.cursor = cur;
    if (canvas.title !== tip) canvas.title = tip;
  }
  function matches(p) { return (S.filter === "all" || p.team === S.filter) && (S.chapterFilter === "all" || p.chapter === S.chapterFilter); }
  const focus = (p) => p === S.hover || (S.selectedKind === "person" && S.selected === p.id) || S.locate === p.id;

  // ---------- sim ----------
  // BFS pathfinding across walkable tiles so agents walk THROUGH doorways, not walls.
  function pathTiles(sx, sy, tx, ty) {
    if (sx === tx && sy === ty) return [];
    const key = (x, y) => y * GRID_W + x, prev = new Map(), q = [[sx, sy]];
    prev.set(key(sx, sy), null);
    const dirs = [[1, 0], [-1, 0], [0, 1], [0, -1]];
    let found = false;
    while (q.length) {
      const cur = q.shift();
      if (cur[0] === tx && cur[1] === ty) { found = true; break; }
      for (const d of dirs) {
        const nx = cur[0] + d[0], ny = cur[1] + d[1];
        if (nx < 0 || ny < 0 || nx >= GRID_W || ny >= GRID_H || isWall(nx, ny)) continue;
        const k = key(nx, ny); if (prev.has(k)) continue; prev.set(k, cur); q.push([nx, ny]);
      }
    }
    if (!found) return null;
    const path = []; let c = [tx, ty];
    while (c) { path.push(c); c = prev.get(key(c[0], c[1])); }
    path.reverse(); return path.slice(1);
  }
  function goTo(p, destPx, pending) {
    const sx = clamp(Math.floor(p.x / TILE), 0, GRID_W - 1), sy = clamp(Math.floor(p.y / TILE), 0, GRID_H - 1);
    const tx = clamp(Math.floor(destPx.x / TILE), 0, GRID_W - 1), ty = clamp(Math.floor(destPx.y / TILE), 0, GRID_H - 1);
    const tiles = pathTiles(sx, sy, tx, ty) || [];
    const pts = tiles.map((t) => ({ x: t[0] * TILE + 8, y: t[1] * TILE + 11 }));
    pts.push({ x: destPx.x, y: destPx.y });
    p.path = pts; p.pendingStatus = pending || "working";
  }
  function moveTick(dt) {
    const pace = Math.max(1, S.speed / 2);  // walks speed up at 4x too, so people still reach their meetings
    S.people.forEach((p) => {
      if (p.path && p.path.length) {
        const wp = p.path[0], dx = wp.x - p.x, dy = wp.y - p.y, d = Math.hypot(dx, dy);
        if (d < 1.3) { p.x = wp.x; p.y = wp.y; p.path.shift(); if (p.path.length === 0) { p.walking = false; p.status = p.pendingStatus || "working"; if (p.status === "starting") p.startTimer = rand(1.5, 3); } }
        else { const sp = Math.min(p.speed * dt * pace, d); p.x += dx / d * sp; p.y += dy / d * sp; p.walking = true; p.facing = Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? "right" : "left") : (dy > 0 ? "down" : "up"); }
      }
      if (p.startTimer > 0) { p.startTimer -= dt; if (p.startTimer <= 0 && p.status === "starting") p.status = "working"; }
      if (p.status === "working" && !p.walking && !p.awaitingReply) { p.actTimer -= dt; if (p.actTimer <= 0) { p.activity = fillAct(pick(ACTIVITIES[p.role] || ["working"])); p.actTimer = rand(4, 8); } }
      p.bob = (!reduceMotion.matches && !p.walking && (p.status === "working" || p.status === "idle")) ? Math.sin(S.time * 3 + p.phase) * 0.6 : 0;
      if (p.flash > 0) p.flash -= dt;
    });
    if (S.dayFade > 0) S.dayFade -= dt;
    S.envelopes = S.envelopes.filter((e) => { e.t += dt / e.dur; return e.t < 1; });
  }
  function advance(dm) {
    S.people.forEach((p) => {
      if (p.busy || p.status === "break" || p.status === "starting") return;
      p.progress += p.rate * dm;
      if (p.progress >= 100) { p.flash = 0.6; p.flashTicket = p.ticket; finishTask(p); }
    });
  }
  function finishTask(p) {  // one line per request (not per recipient), then their next request or a simulated ticket
    const req = p.req, track = (ROLES[p.role] || {}).track;
    S.today.shipped++;
    if (!req) feed(who(p) + (track === "build" || track === "delivery" ? " shipped " : " finished ") + p.ticket + " · " + esc(p.task), "ship");
    else if (++req.done === req.total) {
      S.today.requests++; setText(req.li.querySelector(".st"), "done");
      feed(esc(targetLabel(req.target)) + " wrapped up your request (simulated" + (req.total > 1 ? ", " + req.done + "/" + req.total : "") + "): " + esc(req.text), "ship", true);
    }
    const next = p.inbox.shift(); p.req = null;
    if (next) startRequest(p, next.req, next); else assignTask(p);
  }
  const sayLine = (p, other) => fillTask(pick(SAY[p.role] || SAY.leadership)).replace("{other}", first(other));
  function sendEnvelope(sx, sy, tx, ty, delay = 0) { if (!reduceMotion.matches) S.envelopes.push({ sx: sx, sy: sy, tx: tx, ty: ty, t: -delay / 1.2, dur: 1.2 }); }
  function startTalk(a, b) {
    if (a.busy || b.busy || a.walking || b.walking || a.status === "messaging" || b.status === "messaging") return;
    const line = sayLine(a, b.name), cross = a.team !== b.team;
    a.status = "messaging"; b.status = "awaiting"; a.talkWith = b; b.talkWith = a;
    sendEnvelope(a.x, a.y - 16, b.x, b.y - 16);
    feed(who(a) + " → " + who(b) + (cross ? ' <span class="tagi">[cross-team]</span>' : "") + ": " + esc(line));
    S.talks.push({ a: a, b: b, end: S.simMin + rand(4, 8) });
  }
  function updateTalks() { S.talks = S.talks.filter((t) => { if (S.simMin >= t.end) {[t.a, t.b].forEach((p) => { p.talkWith = null; if (!p.busy && !p.walking) p.status = "working"; }); return false; } return true; }); }
  function maybeConversation(dm) {
    if (S.talks.length >= 5 || Math.random() > dm * 0.035) return;
    const free = S.people.filter((p) => !p.busy && !p.walking && p.status === "working");
    if (free.length < 2) return;
    const a = pick(free); let pool = free.filter((p) => p.id !== a.id);
    if (Math.random() < 0.5) { const s = pool.filter((p) => p.team === a.team); if (s.length) pool = s; } else { const d = pool.filter((p) => p.team !== a.team); if (d.length) pool = d; }
    startTalk(a, pick(pool));
  }
  function seatsInRoom(rm, n) {
    const x0 = (rm.tx + 1) * TILE, y0 = (rm.ty + 2) * TILE, x1 = (rm.tx + rm.tw - 1) * TILE, y1 = (rm.ty + rm.th - 1) * TILE;
    const cols = Math.max(1, Math.round(Math.sqrt(n * (x1 - x0) / Math.max(1, y1 - y0)))), rows = Math.ceil(n / cols), out = [];
    for (let i = 0; i < n; i++) { const c = i % cols, rr = Math.floor(i / cols); out.push({ x: x0 + (x1 - x0) * (cols === 1 ? 0.5 : c / (cols - 1)), y: y0 + (y1 - y0) * (rows === 1 ? 0.5 : rr / (rows - 1)) }); }
    return out;
  }
  function tableSeats(rm, n, used) {  // feet on the room's chairs and stools (after those another meeting here took), else a grid
    let seats = [];
    if (rm.kind === "team") { const g = teamTableGeom(rm); for (let s = g.x + 8; s < g.x + g.w - 4; s += 16) seats.push({ x: s, y: g.y - 1 }, { x: s, y: g.y + g.h + 11 }); }
    else if (rm.kind === "meeting") { const x = rm.tx * TILE + 16, y = rm.ty * TILE + rm.th * TILE / 2 - 8, w = rm.tw * TILE - 34, cx = x + w / 2; for (let s = x + 8; s < x + w - 4; s += 16) seats.push({ x: s, y: y - 1 }, { x: s, y: y + 28 }); seats.sort((a, b) => Math.abs(a.x - cx) - Math.abs(b.x - cx)); }
    else if (rm.kind === "cafeteria") { const tx = rm.tx * TILE + rm.tw * TILE / 2 + 6, ty = (rm.ty + rm.th) * TILE - 40; seats = [{ x: tx - 13, y: ty + 5 }, { x: tx + 13, y: ty + 5 }, { x: tx, y: ty - 7 }, { x: tx, y: ty + 17 }]; for (let s = rm.tx * TILE + 48; s < (rm.tx + rm.tw) * TILE - 40; s += 22) seats.push({ x: s, y: rm.ty * TILE + 40 }); }
    seats = seats.slice(used);
    return seats.length >= n ? seats.slice(0, n) : seatsInRoom(rm, n);
  }
  function gather(people, rm, used) { const seats = tableSeats(rm, people.length, used); people.forEach((p, i) => { p.busy = true; goTo(p, seats[i], "meeting"); }); }
  function disperse(people) { people.forEach((p) => { p.busy = false; goTo(p, { x: p.hx, y: p.hy }, "working"); }); }
  function startMeeting(kind, teamId) {
    let people, label, dur, decision = null, room;
    if (kind === "standup") { room = roomById(teamId); people = S.people.filter((p) => p.team === teamId && !p.busy); label = TEAMS[teamId].name + " stand-up"; dur = 18; }
    else if (kind === "design") { room = roomById("allhands"); const d = S.people.filter((p) => (p.role === "designer" || p.role === "head_design") && !p.busy); const x = S.people.filter((p) => (p.role === "pm" || p.role === "developer") && !p.busy).slice(0, 2); people = d.concat(x); label = "Design review"; dur = 36; }
    else if (kind === "arch") { room = roomById("allhands"); people = S.people.filter((p) => (p.role === "architect" || p.role === "principal_architect") && !p.busy); label = "Architecture sync"; dur = 34; }
    else if (kind === "council") { room = roomById("leadership"); people = S.people.filter((p) => p.team === "leadership" && !p.busy); decision = pick(DECISIONS); label = "Decision council"; dur = 50; }
    else if (kind === "lunch") { room = roomById("cafeteria"); people = shuffle(S.people.filter((p) => !p.busy)).slice(0, randint(4, 7)); label = "Lunch"; dur = 42; }
    else if (kind === "chapter") { room = roomById("allhands"); people = S.people.filter((p) => p.chapter === teamId && !p.busy); label = (CHAPTERS[teamId] || {}).label + " chapter sync"; dur = 28; }
    else if (kind === "upskill") { room = roomById("upskilling"); people = S.people.filter((p) => p.team === "upskilling" && !p.busy); label = "Upskilling research"; dur = 40; }
    if (!room || !people || people.length < 2) return false;
    gather(people, room, S.meetings.reduce((n, m) => n + (m.room === room ? m.people.length : 0), 0));
    let lines = [];
    if (kind === "council") { feed("Council convened: " + esc(decision.q), "event"); const sp = shuffle(people.slice()); lines = COUNCIL_LINES.slice(0, Math.min(5, sp.length)).map((t, i) => ({ by: sp[i], text: t })); }
    else if (kind === "upskill") { feed("Upskilling cycle started: researchers are scanning for improvements", "event"); const sp = shuffle(people.slice()); const fnd = shuffle(UPSKILL_FINDINGS.slice()); lines = fnd.slice(0, Math.min(4, sp.length)).map((t, i) => ({ by: sp[i % sp.length], text: t })); }
    else { feed(esc(label) + (room.team ? "" : room.kind === "cafeteria" ? " in the cafeteria" : " in all-hands") + " (" + people.length + ")", "event"); lines = shuffle(people.slice()).slice(0, 3).map((p) => ({ by: p, text: sayLine(p, pick(people).name) })); }
    if (kind === "lunch") people.forEach((p) => { p.pendingStatus = "break"; });
    S.meetings.push({ kind: kind, key: teamId, label: label, room: room, people: people, decision: decision, lines: lines, nextLine: S.simMin + 4, gap: Math.max(3, dur / (lines.length + 1)), end: S.simMin + dur, last: S.simMin, t0: S.time, lastWalk: S.time, said: null });
    return true;
  }
  function updateMeetings() {
    S.meetings = S.meetings.filter((m) => {
      // the clock waits while attendees walk in and 2.5 s after the last one sits (at most 20 s, as walking is real time), so every meeting visibly fills
      const d = S.simMin - m.last; m.last = S.simMin;
      if (m.people.some((p) => p.path.length)) m.lastWalk = S.time;
      if (S.time - m.lastWalk < 2.5 && S.time - m.t0 < 20) { m.end += d; m.nextLine += d; }
      if (m.lines.length && S.simMin >= m.nextLine) { const ln = m.lines.shift(); m.said = ln; feed(who(ln.by) + ' <span class="tagi">[' + esc(meetingName(m)) + "]</span>: " + esc(ln.text)); m.nextLine = S.simMin + m.gap; }
      if (S.simMin >= m.end) {
        if (m.kind === "council" && m.decision) {
          // a majority up to unanimous; the sign-off waits in sim-minutes, so pause, speed and the 23:00 reset all apply
          const outcome = pick(m.decision.options), n = m.people.length, consensus = randint(Math.floor(n / 2) + 1, n), conf = randint(74, 96);
          feed("Decision: " + esc(outcome) + " · consensus " + consensus + "/" + n + ", confidence " + conf + "% · awaiting your approval", "decision", true);
          S.today.decisions++; S.pending.push({ outcome: outcome, left: randint(120, 180) });
        }
        if (m.kind === "upskill") {
          const imp = pick(UPSKILL_IMPROVEMENTS); S.skillsAdopted++; S.today.improvements++;
          S.people.forEach((p) => { if (p.team !== "upskilling") p.rate = Math.min(p.rate * 1.04, 3); });
          feed('Upskilling: "' + esc(imp) + '" rolled out to all squads (improvement #' + S.skillsAdopted + ")", "decision");
        }
        disperse(m.people); return false;
      }
      return true;
    });
  }
  function tickApprovals(dm) { S.pending.slice().forEach((d) => { d.left -= dm; if (d.left <= 0) signOff(d, "Auto-approved (no response)"); }); }
  function signOff(d, how) {
    const i = S.pending.indexOf(d); if (i < 0) return;
    S.pending.splice(i, 1); feed(how + ": " + esc(d.outcome), "decision", true);
  }
  function schedule() {
    if (S.simMin >= S.nextStandup) { const t = ["atlas", "nova", "orion"]; startMeeting("standup", t[S.standupIdx++ % 3]); S.nextStandup += 70; }
    if (S.simMin >= S.nextReview) { startMeeting(Math.random() < 0.5 ? "design" : "arch"); S.nextReview += 150; }
    if (S.simMin >= S.nextDecision) { startMeeting("council"); S.nextDecision += 260; }
    if (S.simMin >= S.nextChapter) { const ch = ["product", "design", "architecture", "engineering", "quality", "platform"]; startMeeting("chapter", ch[S.chapterIdx++ % ch.length]); S.nextChapter += 120; }
    if (S.simMin >= S.nextUpskill) { startMeeting("upskill"); S.nextUpskill += 12 * 60; }  // automatic, every 12 sim-hours
    if (!S.lunchDone && S.simMin >= 12 * 60 + 30) { startMeeting("lunch"); S.lunchDone = true; }
  }
  function newDay() {  // recap, end what still runs (its absolute end minute would never come), then fade into the morning
    const t = S.today, n = (c, w) => c + " " + w + (c === 1 ? "" : "s");
    feed("Day " + S.day + " wrapped: " + t.shipped + " shipped · " + n(t.decisions, "decision") + " · " + n(t.improvements, "improvement") + " · " + t.requests + " of your requests done", "event");
    S.meetings.forEach((m) => disperse(m.people)); S.meetings = [];
    S.talks.forEach((k) => [k.a, k.b].forEach((p) => { p.talkWith = null; if (!p.busy && !p.walking) p.status = "working"; })); S.talks = [];
    S.simMin = 9 * 60; S.day++; S.lunchDone = false; S.nextStandup = 9 * 60 + 25; S.nextReview = 9 * 60 + 80; S.nextDecision = 9 * 60 + 140; S.nextChapter = 9 * 60 + 55; S.nextUpskill = 9 * 60 + 30;
    S.today = { shipped: 0, decisions: 0, improvements: 0, requests: 0 }; S.dayFade = reduceMotion.matches ? 0 : 1.2;
    feed("— Day " + S.day + " begins —", "event");
  }

  // ---------- DOM ----------
  const clockStr = (min) => { min = ((Math.floor(min) % 1440) + 1440) % 1440; const h = Math.floor(min / 60), m = Math.floor(min % 60); return (h < 10 ? "0" : "") + h + ":" + (m < 10 ? "0" : "") + m; };
  const CHIPS = { work: "stWork", review: "stReview", test: "stTest", meet: "stMeet", break: "stBreak" };
  const BACK = '<button type="button" class="btn ghost sm insp-back" data-back>← Everyone</button>';
  const ROTATION = ["atlas", "nova", "orion"];
  const short = (t) => t === "upskilling" ? "L&D" : TEAMS[t].name.replace(/^Team /, "");
  const standupTarget = () => S.filter !== "all" ? S.filter : S.selectedKind === "team" ? S.selected : ROTATION[S.standupIdx % 3];
  let nextPanel = 0;  // performance.now() of the next list refresh (0 = next frame); S.time stops while paused
  function domTick() {  // every frame, but each write happens only when its value changed
    setText($("clock"), "Day " + S.day + " · " + clockStr(S.simMin) + (S.auto ? "" : " · paused"));
    const n = { work: 0, review: 0, test: 0, meet: 0, break: 0 }, k = S.pending.length, ap = $("approvals"), lnd = $("lnd");
    S.people.forEach((p) => { n[statusKind(p)]++; });
    Object.keys(CHIPS).forEach((s) => setText($(CHIPS[s]), n[s]));
    setText($("stShip"), S.today.shipped); setProp($("stBreak").parentNode, "hidden", !n.break);
    setText(lnd.firstElementChild, S.skillsAdopted); lnd.classList.toggle("zero", !S.skillsAdopted);
    // aria-disabled, not disabled: disabling the focused button would drop keyboard focus to <body>
    setText(ap.firstElementChild, k); ap.classList.toggle("zero", !k); setProp(ap, "ariaDisabled", String(!k));
    setProp(ap, "title", k ? "Click to approve: " + S.pending[0].outcome : "Council decisions waiting for your sign-off");
    setProp(document, "title", (k ? "(" + k + ") " : "") + (S.auto ? "" : "Paused · ") + "AI Dev Team · Office");
    const p = S.selectedKind === "person" && S.byId[S.selected];
    if (p) { if ($("inspector").dataset.ticket === p.ticket) fillPerson(p); else renderInspector(); }
    const now = performance.now();
    if (now >= nextPanel) { nextPanel = now + 500; refreshPanel(); }
  }
  function refreshPanel() {  // 2 Hz: list statuses in place, header labels, and a team/room card only when what it shows changed
    const box = $("inspector"), a = document.activeElement;
    if (S.selectedKind === "team" || S.selectedKind === "room") {
      if (box.dataset.key === cardKey()) {  // same meetings: end times and last lines change in place
        const ms = S.meetings.filter((m) => m.room === cardRoom());
        box.querySelectorAll(".insp-now").forEach((el, i) => {
          const m = ms[i], q = el.querySelector("[data-said]");
          setText(el.firstChild, "Now · ends " + clockStr(m.end));
          if (q) { setText(q.firstChild, first(m.said.by.name) + ":"); setText(q.lastChild, " " + m.said.text); }
        });
      } else if ((!box.contains(a) || a === box) && !box.querySelector(":active")) renderInspector();  // not under a focused row (a screen reader would re-read it) or a press (Safari doesn't focus a clicked button, so its click would be lost)
    }
    box.querySelectorAll(".roster-row[data-id]").forEach((row) => {
      const p = S.byId[row.dataset.id], dot = row.querySelector(".statusdot"), cls = "statusdot s-" + statusKind(p);
      setText(row.querySelector(".st"), statusWord(p)); if (dot.className !== cls) dot.className = cls;
    });
    setText($("btnStandup"), "Stand-up · " + short(standupTarget()));
    const council = S.meetings.some((m) => m.kind === "council"), bc = $("btnCouncil");
    setProp(bc, "ariaDisabled", String(council)); setProp(bc, "title", council ? "Council in session" : "Convene the leadership council to decide an open question");
    const held = S.chatQueue.length + new Set(S.people.flatMap((q) => q.inbox.map((it) => it.req))).size;
    setText($("queueCount"), held ? held + " waiting" + (S.auto ? "" : " · paused") : "");
  }
  const cardRoom = () => S.selectedKind === "room" ? roomById(S.selected) : S.selectedKind === "team" && ROOMS_DEF.find((r) => r.team === S.selected);
  function cardKey() {  // what a team or room card shows: its meetings and, for a room, who is in it (refreshPanel updates times and lines)
    const rm = cardRoom();
    if (!rm) return "";
    return S.selected + S.meetings.filter((m) => m.room === rm).map((m) => "|" + m.label + m.people.length + !!m.said).join("") +
      (S.selectedKind === "room" ? "|" + S.people.filter((p) => inRoom(p.x, p.y, rm)).map((p) => p.id).join() : "");
  }
  function feed(html, kind, say) {  // html = literal markup + esc()'d text; say = also announce it (decisions, sign-offs, completions)
    const ul = $("feed"), li = document.createElement("li");
    li.className = "kind-" + (kind || "talk");
    li.innerHTML = '<span class="ts">' + clockStr(S.simMin) + '</span><span class="msg">' + html + "</span>";
    ul.insertBefore(li, ul.firstChild);
    let n = ul.lastElementChild;  // keep 250 lines, but never drop your own lines or errors
    while (ul.children.length > 250 && n) { const prev = n.previousElementSibling; if (!/kind-(you|error)/.test(n.className)) n.remove(); n = prev; }
    if (say) $("announce").textContent = li.lastChild.textContent;  // a new text node, so a repeated line is announced again
    return li;
  }
  const seniority = (y) => y >= 16 ? "Director" : y >= 12 ? "Principal" : y >= 8 ? "Staff" : y >= 5 ? "Senior" : "Mid";
  const FOCUS_KEYS = ["id", "room", "back", "target"];  // a re-render puts focus back on the same control
  function renderInspector() {
    const box = $("inspector"), a = document.activeElement, k = box.contains(a) && FOCUS_KEYS.find((f) => a.dataset[f] !== undefined);
    if (S.selectedKind === "person" && S.byId[S.selected]) renderPersonInspector(S.byId[S.selected]);
    else if (S.selectedKind === "room") renderRoomInspector(S.selected);
    else if (S.selectedKind === "team") renderTeamInspector(S.selected);
    else renderRoster();
    box.dataset.key = cardKey();
    if (k) (box.querySelector("[data-" + k + '="' + a.dataset[k] + '"]') || box).focus();
  }
  function renderPersonInspector(p) {  // once per selection and ticket; fillPerson keeps it current in place
    const ch = CHAPTERS[p.chapter] || {}, lead = S.byId[ch.lead], c = colorOf(p.role), box = $("inspector");
    box.innerHTML = '<div class="insp-top">' + BACK + '<button type="button" class="btn sm" data-target="person:' + p.id + '">Instruct ' + esc(first(p.name)) + "</button></div>" +
      '<h2 class="insp-name"><span class="insp-av" aria-hidden="true" style="background:' + c + ";color:" + inkOn(c) + '">' + esc(initials(p.name)) + "</span>" + esc(p.name) + "</h2>" +
      '<p class="insp-role">' + esc((ROLES[p.role] || {}).label + " · " + TEAMS[p.team].name + " · " + ch.label + " chapter") + "</p>" +
      '<div class="insp-row"><span class="tag">' + p.years + " yrs</span>" + (p.team === "leadership" ? "" : '<span class="tag">' + seniority(p.years) + "</span>") +
      '<span class="tag"><i class="sw" style="background:' + ch.color + '"></i>' + (p.id === ch.lead ? "chapter lead" : "lead · " + esc(lead ? first(lead.name) : "none")) + '</span><span class="tag" data-f="status"></span></div>' +
      '<div class="insp-task"><div class="lbl" data-f="ticket"></div><div class="val" data-f="task"></div><div class="insp-bar"><i data-f="bar"></i></div><div class="insp-pct" data-f="pct"></div></div>' +
      '<p class="insp-bio">' + esc(p.bio) + "</p>";
    box.dataset.ticket = p.ticket; fillPerson(p);
  }
  function fillPerson(p) {  // task text goes in as text, never as markup
    const box = $("inspector"), f = (k) => box.querySelector('[data-f="' + k + '"]'), pct = Math.min(100, p.progress).toFixed(0) + "%", bar = f("bar"), m = p.busy && !p.path.length && meetingOf(p);
    setText(f("status"), m ? (m.kind === "lunch" ? "at lunch" : "in " + m.label) : statusWord(p));
    setText(f("ticket"), p.ticket + " · " + (p.req ? "your request" : "assigned work"));
    setText(f("task"), p.task); setProp(f("task"), "title", p.task);
    setText(f("pct"), pct + " complete"); if (bar.style.width !== pct) bar.style.width = pct;
  }
  const nowBlock = (rm) => S.meetings.filter((m) => m.room === rm).map((m) => '<div class="insp-task insp-now"><div class="lbl">Now · ends ' + clockStr(m.end) + '</div><div class="val">' + esc(m.label) + " · " + m.people.length + " people</div>" +
    (m.decision ? '<p class="insp-q">Question: ' + esc(m.decision.q) + "</p>" : "") + (m.said ? '<p class="insp-q" data-said><b>' + esc(first(m.said.by.name)) + ":</b><span> " + esc(m.said.text) + "</span></p>" : "") + "</div>").join("");
  function renderRoomInspector(id) {  // the shared rooms; squad rooms open their team card
    const rm = roomById(id), here = S.people.filter((p) => inRoom(p.x, p.y, rm));
    $("inspector").innerHTML = BACK + '<h2 class="insp-name">' + esc(rm.label) + '</h2><p class="insp-role">' + (rm.kind === "cafeteria" ? "Breaks, coffee and casual cross-team talk." : "Shared all-hands: cross-team design and architecture reviews, chapter syncs.") + "</p>" + nowBlock(rm) +
      '<div class="insp-row"><span class="tag">' + here.length + ' here now</span></div><div class="insp-list">' + (here.length ? here.map(rosterRow).join("") : '<p class="insp-hint">Empty right now.</p>') + "</div>";
  }
  function renderTeamInspector(team) {
    const members = S.people.filter((p) => p.team === team), c = TEAM_COLORS[team], name = TEAMS[team].name;
    $("inspector").innerHTML = '<div class="insp-top">' + BACK + '<button type="button" class="btn sm" data-target="team:' + team + '">Instruct ' + esc(name) + "</button></div>" +
      '<h2 class="insp-name"><span class="insp-av" aria-hidden="true" style="background:' + c + ";color:" + inkOn(c) + '">' + esc(name.replace(/^Team /, "").slice(0, 2).toUpperCase()) + "</span>" + esc(name) + "</h2>" +
      '<p class="insp-role">' + members.length + " people · walled room with its own stand-up table</p>" + nowBlock(ROOMS_DEF.find((r) => r.team === team)) +
      '<div class="insp-list">' + members.map(rosterRow).join("") + "</div>";
  }
  function renderRoster() {
    $("inspector").innerHTML = '<h2 class="eyebrow">Everyone &amp; their work</h2><p class="insp-hint">' + S.people.length + " people · pick someone here or on the floor</p>" +
      Object.keys(TEAMS).map((t) => '<div class="roster-team"><h3 class="rt-name" style="--team:' + TEAM_COLORS[t] + '">' + esc(TEAMS[t].name) + "</h3>" + S.people.filter((p) => p.team === t).map(rosterRow).join("") + "</div>").join("") +
      '<div class="roster-team"><h3 class="rt-name">Rooms</h3>' + ROOMS_DEF.map((rm) => '<button type="button" class="roster-row" data-room="' + rm.id + '"><span class="rr-name">' + esc(rm.label) + "</span></button>").join("") + "</div>";
  }
  function rosterRow(p) {
    const c = colorOf(p.role), m = matches(p);
    return '<button type="button" class="roster-row' + (m ? "" : " dim") + '" data-id="' + p.id + '"><span class="roster-av" aria-hidden="true" style="background:' + c + ";color:" + inkOn(c) + '">' + esc(initials(p.name)) + '</span><span class="rr-name">' + esc(first(p.name)) +
      '</span><span class="rr-meta"><span class="statusdot s-' + statusKind(p) + '"></span><span class="st">' + esc(statusWord(p)) + "</span></span>" + (m ? "" : '<span class="sr-only">, not in the highlight</span>') + "</button>";
  }

  // ---------- interactions ----------
  const inRoom = (x, y, rm) => x >= rm.tx * TILE && x <= (rm.tx + rm.tw) * TILE && y >= rm.ty * TILE && y <= (rm.ty + rm.th) * TILE;
  const roomAt = (x, y) => ROOMS_DEF.find((rm) => inRoom(x, y, rm));
  function toLogical(e) { const b = canvas.getBoundingClientRect(), t = viewXform(), d = canvas.width / b.width; return { x: ((e.clientX - b.left) * d - t.tx) / t.s, y: ((e.clientY - b.top) * d - t.ty) / t.s }; }
  // dimmed (filtered-out) people take no hover or clicks
  function personAt(lx, ly) { let best = null, bd = 13; S.people.forEach((p) => { if (!matches(p)) return; const d = Math.hypot(p.x - lx, p.y - ly - 10); if (d < bd) { bd = d; best = p; } }); return best; }
  function onClick(e) {
    const { x, y } = toLogical(e), p = personAt(x, y);
    if (p) return selectPerson(p.id);
    const rm = roomAt(x, y);
    return rm ? selectRoom(rm) : clearSelection();
  }
  function selectPerson(id) { S.selected = id; S.selectedKind = "person"; focusPersonOnFloor(S.byId[id]); renderInspector(); }
  function selectRoom(rm) { if (rm.team) { S.selected = rm.team; S.selectedKind = "team"; } else { S.selected = rm.id; S.selectedKind = "room"; } renderInspector(); }
  function clearSelection() { S.selected = null; S.selectedKind = null; renderInspector(); }
  function backToRoster() {  // focus lands on the row of whatever was open
    const prev = S.selected; clearSelection();
    ($("inspector").querySelector('[data-id="' + prev + '"], [data-room="' + prev + '"]') || $("inspector")).focus();
  }
  function wireFloor() {
    // refit next frame: stacked, the wrapper's height follows the canvas, and resizing it inside the callback is a ResizeObserver loop
    new ResizeObserver(() => requestAnimationFrame(fit)).observe($("floorwrap"));
    // one pointer drags the zoomed floor, two pinch; a press that panned or pinched doesn't also click
    const pts = new Map(); let moved = false;
    canvas.addEventListener("pointerdown", (e) => { canvas.setPointerCapture(e.pointerId); pts.set(e.pointerId, { x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY }); if (pts.size === 1) moved = false; });
    canvas.addEventListener("pointermove", (e) => {
      if (e.pointerType === "mouse") S.mouse = { clientX: e.clientX, clientY: e.clientY };
      const pt = pts.get(e.pointerId); if (!pt) return;
      if (pts.size === 2) {
        const [a, b] = pts.values(), d0 = Math.hypot(a.x - b.x, a.y - b.y); pt.x = e.clientX; pt.y = e.clientY;
        const mid = toLogical({ clientX: (a.x + b.x) / 2, clientY: (a.y + b.y) / 2 });
        if (d0) zoomBy(Math.hypot(a.x - b.x, a.y - b.y) / d0, mid.x, mid.y); moved = true; return;
      }
      if (S.view.z > 1 && (moved || Math.hypot(e.clientX - pt.x0, e.clientY - pt.y0) > 4)) {
        const f = canvas.width / canvas.getBoundingClientRect().width / viewXform().s;  // CSS px → logical px
        S.view.cx -= (e.clientX - pt.x) * f; S.view.cy -= (e.clientY - pt.y) * f; setZoom(S.view.z); moved = true;
      }
      pt.x = e.clientX; pt.y = e.clientY;
    });
    const up = (e) => pts.delete(e.pointerId);
    canvas.addEventListener("pointerup", up); canvas.addEventListener("pointercancel", up);
    canvas.addEventListener("pointerleave", (e) => { if (e.pointerType === "mouse") S.mouse = null; });
    canvas.addEventListener("click", (e) => { if (!moved) onClick(e); });
    canvas.addEventListener("dblclick", (e) => { const q = toLogical(e), rm = roomAt(q.x, q.y); if (rm) fitRoom(rm); });
    // in the stacked layout a plain wheel scrolls the page; ctrl+wheel (trackpad pinch) always zooms
    canvas.addEventListener("wheel", (e) => { if (STACKED.matches && !e.ctrlKey) return; e.preventDefault(); const q = toLogical(e); zoomBy(Math.exp(-e.deltaY * (e.deltaMode === 1 ? 0.05 : 0.0015)), q.x, q.y); }, { passive: false });
    $("zoomIn").addEventListener("click", () => zoomBy(Math.SQRT2)); $("zoomOut").addEventListener("click", () => zoomBy(Math.SQRT1_2)); $("zoomFit").addEventListener("click", fitFloor);
    document.addEventListener("keydown", (e) => {  // + - 0 zoom the floor; browser zoom (with Ctrl/Cmd) and typing are left alone
      if (e.ctrlKey || e.metaKey || e.altKey || /^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName)) return;
      if (e.key === "+" || e.key === "=") zoomBy(Math.SQRT2); else if (e.key === "-" || e.key === "_") zoomBy(Math.SQRT1_2); else if (e.key === "0") fitFloor();
    });
    fit();
  }
  // ---------- chat / instructions ----------
  function buildChatTargets() {  // squads first and preselected: a slip of the default must not rewrite all 33 tasks
    const opt = (v, t) => '<option value="' + v + '">' + esc(t) + "</option>", teams = Object.keys(TEAMS);
    $("chatTarget").innerHTML = '<optgroup label="Squads">' + teams.map((t) => opt("team:" + t, TEAMS[t].name + " (" + recipients("team:" + t).length + ")")).join("") + opt("all", "Everyone (all " + S.people.length + " drop their task)") + "</optgroup>" +
      teams.map((t) => '<optgroup label="' + esc(TEAMS[t].name) + '">' + recipients("team:" + t).map((p) => opt("person:" + p.id, p.name + " · " + (ROLES[p.role] || {}).label)).join("") + "</optgroup>").join("");
    $("chatTarget").value = "team:atlas"; onTarget();
  }
  function targetLabel(t) {
    if (t === "all") return "Everyone";
    if (t.indexOf("team:") === 0) return TEAMS[t.slice(5)].name;
    const p = S.byId[t.slice(7)]; return p ? first(p.name) : "someone";
  }
  function recipients(t) {
    if (t === "all") return S.people.slice();
    if (t.indexOf("team:") === 0) return S.people.filter((p) => p.team === t.slice(5));
    if (t.indexOf("person:") === 0) { const p = S.byId[t.slice(7)]; return p ? [p] : []; }
    return [];
  }
  function onTarget() { const v = $("chatTarget").value, n = recipients(v).length; $("chatSend").textContent = "Send to " + (n === 1 ? targetLabel(v) : n); }  // says how many it interrupts
  let statusMsg = null;  // the latest message: the status line follows only this one
  function setStatus(html, cls, title) { const el = $("chatStatus"); el.className = "chatstatus" + (cls ? " " + cls : ""); el.innerHTML = html; el.title = title || ""; }
  function sendChat() {
    const input = $("chatInput"), prio = $("chatPriority"), text = input.value.trim();
    if (!text) return;
    const msg = statusMsg = { target: $("chatTarget").value, text: text, prio: prio.checked };
    msg.li = feed('<span class="who">You</span> → ' + esc(targetLabel(msg.target)) + ": " + esc(text) + ' <span class="tagi st">' + (S.auto ? "queued" : "waiting · paused") + "</span>", "you");
    if (msg.prio) S.chatQueue.unshift(msg); else S.chatQueue.push(msg);
    if (!S.auto) setStatus("Waiting · paused. It goes out when you press Run.");
    input.value = ""; prio.checked = false; nextPanel = 0;  // Urgent is a per-message choice
  }
  function deliverChat() {
    if (!S.auto) return;  // pause holds deliveries and AI calls
    while (S.chatQueue.length) {
      const msg = S.chatQueue.shift(), recips = recipients(msg.target), req = { text: msg.text, target: msg.target, total: recips.length, done: 0, li: msg.li };
      let later = 0;
      recips.forEach((p, i) => {
        if (!p.req) startRequest(p, req);
        else if (msg.prio) { p.inbox.unshift({ req: p.req, progress: p.progress, ticket: p.ticket }); startRequest(p, req); }  // the interrupted request waits with its progress
        else { p.inbox.push({ req: req }); later++; }
        sendEnvelope(LOGW / 2, 2 * TILE, p.x, p.y - 16, i * 0.15);
      });
      const queued = later ? " · " + later + " after your earlier request" : "";
      setText(msg.li.querySelector(".st"), "delivered to " + recips.length + queued);
      const asking = askClaude(msg, recips);
      if (msg === statusMsg) setStatus("Delivered to " + esc(targetLabel(msg.target)) + (recips.length > 1 ? " (" + recips.length + ")" : "") + queued + (asking ? " · " + esc(first(recips[0].name)) + " is replying" : " · AI replies are off"), asking ? "pending" : "");
      nextPanel = 0;
    }
  }
  function startRequest(p, req, item) {  // item: a request coming back from the inbox, with its ticket and progress if it was interrupted
    p.req = req; p.task = req.text; p.ticket = item && item.ticket || "DT-" + (++S.ticketSeq); p.progress = item && item.progress || rand(1, 6);
    p.activity = "on your request";
    if (!p.busy && !p.walking) { p.status = "starting"; p.startTimer = rand(1, 2); }
  }

  // ---------- real replies via office/server.py: Claude (plan or API key) or Hermes, with fallbacks ----------
  const CLAUDE_KEY = "office.claude";
  // setting -> element id; saved per browser, sent with every request
  const FIELDS = { mode: "claudeMode", model: "claudeModel", effort: "claudeEffort", provider: "hermesProvider", hermesModel: "hermesModel", fallback: "claudeFallback" };
  const SAFE_ID = /^[A-Za-z0-9][\w.:\/@-]{0,99}$/;  // server.py's rule: it rejects the whole request for any other id
  const AI_HINT = {
    off: "Replies off. The team is simulated.",
    subscription: "Uses your Claude plan through the claude CLI. No per-message charge; counts toward plan limits.",
    api: "Bills your Anthropic API key per message. Higher thinking is slower and costs more.",
    hermes: "Uses Hermes with the provider above. API-key providers bill per message.",
  };
  const FAIL_HINTS = [[/Claude Code CLI not found/, "The claude CLI isn't installed."], [/not logged in|log in|\/login/i, "Not signed in: run claude once (Claude plan) or hermes auth add <provider> (Hermes)."], [/Hermes Agent not found/, "Hermes isn't installed."],
    [/usage limit|rate limit|429/i, "Usage or rate limit reached."], [/ANTHROPIC_API_KEY is not set/, "No API key: set ANTHROPIC_API_KEY in office/.env."]];
  let HERMES = {}, AI = null;  // AI = the server's config; stays null on file:// or without office/server.py
  const modelName = (m) => m.replace("claude-", "").replace(/-(\d)-(\d)$/, " $1.$2");
  const billed = (l) => l + (/API|OpenRouter/.test(l) ? " (billed)" : "");  // API keys (Claude API too) and OpenRouter bill per message; plans don't
  // the server's route label in the settings' words: "Claude plan · opus 5.5", "ChatGPT plan · gpt-6-sol"
  function routeName(label) { const [a, b, c] = label.split(" · "); return a === "hermes" ? ((HERMES[b] || {}).label || b) + (c && c !== "its default model" ? " · " + c : "") : c + " · " + modelName(a); }
  const splitFail = (f) => { const i = f.indexOf(": "); return i > 0 ? [routeName(f.slice(0, i)), f.slice(i + 2)] : ["", f]; };
  function fillSel(id, values, labels) { $(id).innerHTML += values.map((v) => '<option value="' + esc(v) + '">' + esc(labels ? labels[v] : v) + "</option>").join(""); }
  function loadClaudeConfig() {
    if (location.protocol === "file:") return aiOff();  // no server behind file://; the fetch would only log a CORS error
    fetch("/api/claude/config").then((r) => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); }).then(applyConfig, aiOff);
  }
  function applyConfig(cfg) {
    AI = cfg; HERMES = cfg.hermes_providers;
    fillSel("claudeMode", cfg.modes, { subscription: "Claude plan" + (cfg.cli_found ? "" : " · no CLI"), api: "Claude API (billed)" + (!cfg.api_key_set ? " · no key" : cfg.api_sdk ? "" : " · no SDK"), hermes: "Hermes" + (cfg.hermes_found ? "" : " · not installed") });
    fillSel("claudeModel", cfg.models, Object.fromEntries(cfg.models.map((m) => [m, modelName(m)])));
    fillSel("claudeEffort", cfg.efforts, null);
    fillSel("hermesProvider", Object.keys(HERMES), Object.fromEntries(Object.entries(HERMES).map(([k, v]) => [k, billed(v.label)])));
    const fb = cfg.fallbacks;  // short names; only "Claude plan"/"Claude API" aren't Hermes routes
    $("fallbackText").textContent = "Fall back to " + fb.map(billed).join(" → ") + (!cfg.hermes_found && fb.every((f) => !/^Claude /.test(f)) ? " (needs Hermes: not installed)" : "");
    let stored = {};
    try { stored = JSON.parse(localStorage.getItem(CLAUDE_KEY)) || {}; } catch (e) { /* storage blocked or corrupt: use the defaults */ }
    // a legacy bad id would fail every reply; "" = the saved provider's default (the server default's model may belong to another provider)
    if (stored.hermesModel && !SAFE_ID.test(stored.hermesModel)) stored.hermesModel = "";
    const saved = Object.assign({}, cfg.defaults, stored);
    Object.entries(FIELDS).forEach(([k, id]) => {
      const el = $(id);
      if (el.type === "checkbox") el.checked = saved[k] !== false;
      else { el.value = saved[k] || ""; if (el.tagName === "SELECT" && !el.value) el.value = cfg.defaults[k]; }
    });
    $("hermesProvider").addEventListener("change", () => { $("hermesModel").value = (HERMES[$("hermesProvider").value] || {}).model || ""; });
    $("hermesModel").addEventListener("input", () => { checkHermes(); showAi(); });
    Object.values(FIELDS).forEach((id) => $(id).addEventListener("change", saveClaude));
    checkHermes(); showAi();
  }
  function aiOff() {  // no office/server.py (file://, another static server): say how to turn replies on, no empty selects
    $("aiSummary").textContent = "AI replies off: run python3 office/server.py";
    $("aiHint").textContent = "Replies need the local server: run python3 office/server.py, then open http://localhost:8011.";
    $("claudeMode").disabled = true; document.querySelectorAll(".claudeonly").forEach((e) => { e.hidden = true; });
  }
  function claudeSettings() { const s = {}; Object.entries(FIELDS).forEach(([k, id]) => { const el = $(id); s[k] = el.type === "checkbox" ? el.checked : el.value.trim(); }); return s; }
  function checkHermes() {
    const el = $("hermesModel"), v = el.value.trim(), bad = !!v && !SAFE_ID.test(v), h = $("hermesHint");
    el.setCustomValidity(bad ? "Use the model id, no spaces (e.g. gpt-6-sol)" : "");
    setText(h, bad ? "Use the model id, no spaces (e.g. gpt-6-sol)." : ""); setProp(h, "hidden", !bad);  // change-only, or the alert re-announces on every key
    return !bad;
  }
  function saveClaude() {
    const s = claudeSettings();
    if (!checkHermes()) s.hermesModel = "";  // never persist an id the server would reject
    try { localStorage.setItem(CLAUDE_KEY, JSON.stringify(s)); } catch (e) { /* storage blocked or full: the choice lasts for this page */ }
    showAi();
  }
  // only the fields the mode uses; the summary states the setup on one line (a second line costs the feed 17 px at 1280x720)
  function showAi() {
    const m = $("claudeMode").value, hermes = m === "hermes", claude = m === "subscription" || m === "api", hm = $("hermesModel").value.trim();
    $("hermesCfg").hidden = !hermes; setProp($("hermesHint"), "hidden", !hermes || !$("hermesHint").textContent);
    document.querySelectorAll(".claudeonly").forEach((e) => { e.hidden = !claude; });
    $("fallbackRow").hidden = m === "off" || !AI.fallbacks.length;
    $("aiSummary").textContent = "AI replies: " + (hermes ? "Hermes · " + ((HERMES[$("hermesProvider").value] || {}).label || "default") + (hm ? " · " + hm : "")
      : claude ? (m === "api" ? "Claude API (billed)" : "Claude plan") + " · " + modelName($("claudeModel").value) + " · " + $("claudeEffort").value : "off");
    $("aiHint").textContent = AI_HINT[m] + (m === "subscription" && !AI.cli_found ? " The claude CLI wasn't found on this machine." : m === "api" && !AI.api_key_set ? " No API key: set ANTHROPIC_API_KEY in office/.env." : m === "api" && !AI.api_sdk ? " The server's Python has no anthropic SDK: see README 8.3." : hermes && !AI.hermes_found ? " Hermes isn't installed." : "");
  }
  function askClaude(msg, recips) {  // one call per delivery, the first recipient answers for the group; false when replies are off
    const cfg = claudeSettings(), p = recips[0], t = msg.target;
    if (!AI || cfg.mode === "off" || !p) return false;
    if (cfg.mode !== "hermes") cfg.provider = cfg.hermesModel = "";  // only Hermes uses them; "" = the server's defaults
    const role = t === "all" ? "the Director of Engineering, answering for the whole org" : t.indexOf("team:") === 0 ? "the lead of " + TEAMS[t.slice(5)].name : p.name + ", the " + (ROLES[p.role] || {}).label + " on " + TEAMS[p.team].name;
    const prompt = "You are " + role + " in an AI software dev team. The human manager gives you this instruction:\n\n" + msg.text + "\n\nReply in 2-4 sentences, in character: what you will do first and any question you have.";
    p.awaitingReply = true; p.activity = "thinking…";
    fetch("/api/claude", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(Object.assign({ prompt: prompt }, cfg)) })
      .then((r) => r.json().then((res) => [r.status, res]))
      .then(([status, res]) => {
        p.awaitingReply = false;
        if (res.error) return replyFailed(msg, recips, status, res.error, cfg);
        p.activity = "on your request";
        let via = routeName(res.served_by);
        if (res.failed.length) { const [rt, why] = splitFail(res.failed[0]); via += ", after " + rt + " failed: " + clip(why.split("\n")[0], 60); }
        const reply = '<span class="reply">' + md(esc(res.reply)) + "</span>";
        if (msg === statusMsg) setStatus("<b>" + esc(first(p.name)) + ":</b> " + reply + " <small>via " + esc(via) + "</small>", "reply");
        feed(who(p) + " → You: " + reply + ' <span class="tagi">via ' + esc(via) + "</span>", "you");
      })
      .catch(() => { p.awaitingReply = false; noReply(msg, recips, "Server not reachable. Start python3 office/server.py.", "", ""); });
    return true;
  }
  function replyFailed(msg, recips, status, err, cfg) {
    const fails = err.split(" | "), n = fails.length, end = (t) => /[.!?…]$/.test(t) ? t : t + ".";
    if (status === 400 && cfg.mode === "hermes" && cfg.hermesModel && !SAFE_ID.test(cfg.hermesModel)) {  // the model id is the only free-text field
      const h = $("hermesHint"); h.textContent = 'Hermes model "' + cfg.hermesModel + '" isn\'t a valid id.'; h.hidden = false; $("aiCfg").open = true;
      return noReply(msg, recips, esc(h.textContent), "", err);
    }
    if (status !== 502) return noReply(msg, recips, esc(end(err)), "", err);
    const reason = splitFail(fails[0])[1], hint = (FAIL_HINTS.find(([re]) => re.test(reason)) || [])[1];  // the main route's reason; the fallbacks' stay in details
    noReply(msg, recips, esc((hint || end(clip(reason.split("\n")[0], 140))) + (n > 1 ? " All " + n + " routes failed." : "")),
      "<details><summary>details</summary>" + fails.map((f) => { const [rt, why] = splitFail(f); return "<div>" + esc(rt ? rt + ": " + why : why) + "</div>"; }).join("") + "</details>", err);
  }
  function noReply(msg, recips, text, details, full) {  // text and details are already escaped
    const p = recips[0], name = esc(first(p.name));
    p.activity = "couldn't reply";
    if (msg === statusMsg) setStatus("No reply from " + name + ". " + text, "error", full);
    const li = feed("<b>" + name + "</b> couldn't reply. " + text + " " + details + ' <button type="button" class="btn ghost sm" data-retry>Retry</button>', "error");
    li.retry = () => {
      if (!S.auto) return setStatus("Paused: press Run, then Retry.");  // pause holds AI calls too
      if (li.contains(document.activeElement)) $("feed").focus();  // removing the focused button would drop focus to <body>
      li.remove(); statusMsg = msg; const ok = askClaude(msg, recips); setStatus(ok ? "Asking " + name + " again" : "AI replies are off", ok ? "pending" : "");
    };
  }

  // ---------- controls ----------
  function setAuto(on) {  // pause freezes motion, deliveries and AI calls; the button, the clock and the floor all say so
    S.auto = on; const b = $("autoMode");
    b.classList.toggle("on", on); b.classList.toggle("off", !on); b.textContent = on ? "Pause" : "Run";
    $("clock").classList.toggle("paused", !on); $("floorwrap").classList.toggle("paused", !on); nextPanel = 0;
  }
  function onFilter() {  // highlight dims the rest; an empty combination says so once
    S.filter = $("teamFilter").value; S.chapterFilter = $("chapterFilter").value;
    $("teamFilter").classList.toggle("active", S.filter !== "all"); $("chapterFilter").classList.toggle("active", S.chapterFilter !== "all");
    if (S.filter !== "all" && S.chapterFilter !== "all" && !S.people.some(matches)) feed("Nobody is in both " + esc(TEAMS[S.filter].name) + " and the " + esc(CHAPTERS[S.chapterFilter].label) + " chapter", "event");
    renderInspector(); nextPanel = 0;
  }
  function standup() {  // the highlighted squad, else the open team card, else the next squad in the rotation
    const t = standupTarget(), rotation = S.filter === "all" && S.selectedKind !== "team";
    if (startMeeting("standup", t)) { if (rotation) S.standupIdx++; }
    else feed(esc(TEAMS[t].name) + " stand-up skipped: the team is busy", "event");
    nextPanel = 0;
  }
  function wireControls() {
    $("autoMode").addEventListener("click", () => setAuto(!S.auto));
    $("speed").addEventListener("change", function () { S.speed = parseFloat(this.value); $("clock").title = "Simulated time: 1 s = " + S.speed * MIN_PER_SEC + " office minutes at " + S.speed + "× speed"; });
    $("teamFilter").addEventListener("change", onFilter); $("chapterFilter").addEventListener("change", onFilter);
    $("btnStandup").addEventListener("click", standup);
    $("btnCouncil").addEventListener("click", () => { if (!startMeeting("council")) feed(S.meetings.some((m) => m.kind === "council") ? "Council is already in session" : "Council skipped: the leaders are busy", "event"); nextPanel = 0; });
    $("approvals").addEventListener("click", () => { if (S.pending.length) signOff(S.pending[0], "You approved"); });
    $("chatForm").addEventListener("submit", (e) => { e.preventDefault(); sendChat(); });
    // Enter that confirms an IME candidate must not send (Safari reports keyCode 229 instead of isComposing)
    $("chatInput").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.isComposing || e.keyCode === 229)) e.preventDefault(); });
    $("chatTarget").addEventListener("change", onTarget);
    $("feedFilter").addEventListener("change", function () { $("feed").dataset.filter = this.value; });
    const box = $("inspector"), list = $("feed");
    box.addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (!b) return;
      if (b.hasAttribute("data-back")) return backToRoster();
      if (b.dataset.target) { $("chatTarget").value = b.dataset.target; $("chatTarget").dispatchEvent(new Event("change")); return $("chatInput").focus(); }
      if (b.dataset.id) selectPerson(b.dataset.id); else if (b.dataset.room) selectRoom(roomById(b.dataset.room)); else return;
      box.focus();
    });
    list.addEventListener("click", (e) => {
      const n = e.target.closest(".who[data-id], [data-retry]");
      if (n && n.hasAttribute("data-retry")) n.closest("li").retry(); else if (n) selectPerson(n.dataset.id);
    });
    // hovering or focusing a name rings that person on the floor
    const locate = (e) => { const n = (e.type === "mouseover" || e.type === "focusin") && e.target.closest("[data-id]"); S.locate = n ? n.dataset.id : null; };
    ["mouseover", "mouseout", "focusin", "focusout"].forEach((t) => { box.addEventListener(t, locate); list.addEventListener(t, locate); });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {  // an open popover closes first, then the open card
        const pop = document.querySelector("details.pop[open]");
        if (pop) { pop.open = false; pop.querySelector("summary").focus(); }
        else if (S.selectedKind && !e.target.closest("input, select, textarea")) backToRoster();
      } else if (e.key === " " && !e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey && !e.target.closest("input, select, textarea, button, summary, a, [tabindex]")) { e.preventDefault(); setAuto(!S.auto); }
    });
    // a click or focus outside an open popover closes it, so it never covers the control that has focus
    ["click", "focusin"].forEach((t) => document.addEventListener(t, (e) => document.querySelectorAll("details.pop[open]").forEach((d) => { if (!d.contains(e.target)) d.open = false; })));
  }

  // ---------- loop ----------
  let last = 0;
  function loop(t) {
    requestAnimationFrame(loop);  // first, so one exception can't stop the office for good
    if (!last) last = t; const dt = Math.min(0.05, (t - last) / 1000); last = t;
    if (S.auto) {  // paused = nothing moves, not even decoration
      S.time += dt;
      const dm = dt * S.speed * MIN_PER_SEC; S.simMin += dm;
      if (S.simMin >= 23 * 60) newDay();
      advance(dm); maybeConversation(dm); schedule(); updateMeetings(); updateTalks(); tickApprovals(dm);
      moveTick(dt);
    }
    deliverChat(); render(); domTick();
  }

  build(); wireFloor(); buildLegend(); buildChatTargets(); renderInspector(); wireControls(); loadClaudeConfig();
  feed("Day 1, 09:00. A simulated office: " + S.people.length + " people in " + ROOMS_DEF.filter((rm) => rm.team).length + " squad rooms, plus all-hands and the cafeteria. Click anyone to see what they are working on.", "event");
  requestAnimationFrame(loop);
})();

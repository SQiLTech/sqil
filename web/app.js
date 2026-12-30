const COUNTRY_NAMES = { ALL: "All Markets", au: "Australia", gb: "United Kingdom", us: "United States", de: "Germany", in: "India", za: "South Africa", ca: "Canada", ae: "UAE", cn: "China", sg: "Singapore" };
const TIER_NAMES = { ALL: "All Levels", internship: "Internships & Vacation", junior: "Junior / Grad", mid_unspecified: "Mid / Unspecified", senior: "Senior / Lead" };
const STATE = { postings: [], skills: [], country: "ALL", tier: "ALL", remote: "ALL", role: null, selected: new Set(["Python", "SQL", "Git"]), lang: "en", lastTelemetryKey: "" };

document.getElementById("themeToggle").onclick = () => {
  const isDark = document.body.getAttribute("data-theme") === "dark";
  document.body.setAttribute("data-theme", isDark ? "" : "dark");
  document.getElementById("themeToggle").textContent = isDark ? "Dark Mode" : "Light Mode";
};


const REMOTE_NAMES = { ALL: "All Work Modes", remote: "Remote / Telework", onsite: "On-Site / Hybrid" };
function isRemotePosting(p) {
  if (p.source === "remotive" || p.source === "jobicy") return true;
  const hay = `${p.location || ""} ${p.title || ""}`.toLowerCase();
  return /\b(remote|telework|work from home|wfh|anywhere|worldwide)\b/.test(hay);
}

function filteredPostings() {
  return STATE.postings.filter(p => (STATE.country === "ALL" || p.country === STATE.country) && (STATE.tier === "ALL" || p.tier === STATE.tier) && (STATE.remote === "ALL" || (STATE.remote === "remote" ? isRemotePosting(p) : !isRemotePosting(p))));
}


let telemetryTimer = null;
function scheduleSupplyTelemetry() {
  clearTimeout(telemetryTimer);
  telemetryTimer = setTimeout(() => {
    if (!STATE.role || STATE.selected.size === 0) return;
    const sortedSk = [...STATE.selected].sort();
    const key = `${STATE.country}|${STATE.role}|${STATE.tier}|${sortedSk.join(",")}`;
    if (key === STATE.lastTelemetryKey) return;
    STATE.lastTelemetryKey = key;
    fetch("/api/telemetry", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ country: STATE.country, target_role: STATE.role, experience_tier: STATE.tier, selected_skills: sortedSk }),
    }).catch(() => {});
  }, 1800);
}

function applyLanguage() {
  const dict = (window.SQIL_I18N && window.SQIL_I18N[STATE.lang]) || (window.SQIL_I18N && window.SQIL_I18N.en);
  if (!dict) return;
  const setTxt = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };
  setTxt("heroSub", dict.subtitle);
  const fLabels = document.querySelectorAll(".filter-label");
  if (fLabels[0]) fLabels[0].textContent = dict.marketLabel;
  if (fLabels[1]) fLabels[1].textContent = dict.tierLabel;
  if (fLabels[2]) fLabels[2].textContent = dict.kpiPostings;
  if (fLabels[3]) fLabels[3].textContent = dict.kpiEmployers;
  if (fLabels[4]) fLabels[4].textContent = dict.kpiTopRole;
  if (fLabels[5]) fLabels[5].textContent = dict.roleLabel;
  if (fLabels[6]) fLabels[6].textContent = dict.covLabel;
  const titles = document.querySelectorAll(".sec-title");
  if (titles[0]) titles[0].textContent = dict.checkerTitle;
  if (titles[1]) titles[1].textContent = dict.demandTitle;
  if (titles[2]) titles[2].textContent = dict.aiTitle;
  if (titles[3]) titles[3].textContent = dict.jobsTitle;
  const descs = document.querySelectorAll(".sec-desc");
  if (descs[0]) descs[0].textContent = dict.checkerDesc;
  if (descs[1]) descs[1].textContent = dict.demandDesc;
  if (descs[2]) descs[2].textContent = dict.aiDesc;
  const aiIn = document.getElementById("aiInput"); if (aiIn) aiIn.placeholder = dict.aiPlaceholder;
  setTxt("aiBtn", dict.askBtn);
  const isDark = document.body.getAttribute("data-theme") === "dark";
  setTxt("themeToggle", isDark ? dict.lightMode : dict.darkMode);
}

const langSel = document.getElementById("langSelect");
if (langSel) { langSel.onchange = (e) => { STATE.lang = e.target.value; applyLanguage(); render(); }; }

function render() {
  const fp = filteredPostings();
  document.getElementById("kpiPostings").textContent = fp.length.toLocaleString();
  document.getElementById("kpiEmployers").textContent = new Set(fp.map(p => p.company)).size.toLocaleString();
  const roleMap = {};
  fp.forEach(p => { roleMap[p.role] = (roleMap[p.role] || 0) + 1; });
  const sortedRoles = Object.entries(roleMap).sort((a, b) => b[1] - a[1]);
  document.getElementById("kpiTopRole").textContent = sortedRoles.length ? sortedRoles[0][0] : "None";
  if (!STATE.role || !roleMap[STATE.role]) STATE.role = sortedRoles.length ? sortedRoles[0][0] : null;

  const rPills = document.getElementById("rolePills");
  rPills.innerHTML = "";
  sortedRoles.forEach(([r]) => {
    const b = document.createElement("button");
    b.className = "chip" + (STATE.role === r ? " active" : "");
    b.textContent = r;
    b.onclick = () => { STATE.role = r; render(); };
    rPills.appendChild(b);
  });

  const dBars = document.getElementById("demandBars");
  dBars.innerHTML = "";
  sortedRoles.forEach(([r, cnt]) => {
    const pct = fp.length ? ((cnt / fp.length) * 100).toFixed(1) : 0;
    const row = document.createElement("div");
    row.className = "demand-row";
    row.onclick = () => { STATE.role = r; render(); };
    row.innerHTML = `<div class="demand-head"><span>${r}</span><span>${pct}% (${cnt})</span></div><div class="demand-track"><div class="demand-fill" style="width:${pct}%"></div></div>`;
    dBars.appendChild(row);
  });

  const roleAds = fp.filter(p => p.role === STATE.role);
  let covered = 0, evalCount = 0;
  const single = {}, anyMiss = {};
  roleAds.forEach(ad => {
    if (!ad.skills || ad.skills.length === 0) return;
    evalCount++;
    const miss = ad.skills.filter(s => !STATE.selected.has(s));
    if (miss.length === 0) covered++;
    else {
      miss.forEach(m => { anyMiss[m] = (anyMiss[m] || 0) + 1; });
      if (miss.length === 1) single[miss[0]] = (single[miss[0]] || 0) + 1;
    }
  });

  const covPct = evalCount ? ((covered / evalCount) * 100).toFixed(1) : 0;
  document.getElementById("covStat").textContent = `${covered} of ${evalCount} (${covPct}%)`;
  const noteEl = document.querySelector(".cov-note");
  if (noteEl) noteEl.textContent = `Evaluated across ${evalCount} of ${roleAds.length} sampled ${STATE.role || ""} postings with detected technical skills (not hiring probability).`;
  document.getElementById("covBar").style.width = `${covPct}%`;

  const unlocks = Object.keys(anyMiss).map(s => ({ skill: s, direct: single[s] || 0, mentions: anyMiss[s] })).sort((a, b) => b.direct - a.direct || b.mentions - a.mentions);
  document.getElementById("covNext").textContent = unlocks.length ? `Top unlock: ${unlocks[0].skill} (+${unlocks[0].direct} full-match ads)` : (roleAds.length ? "All extracted requirements covered" : "No ads in slice");

  const uList = document.getElementById("unlockList");
  uList.innerHTML = "";
  unlocks.slice(0, 5).forEach(u => {
    const d = document.createElement("div");
    d.className = "unlock-row";
    d.innerHTML = `<span><strong>${u.skill}</strong> <span style="color:var(--mute)">(in ${u.mentions} uncovered ads)</span></span><span style="font-family:JetBrains Mono,monospace;color:var(--ink);font-weight:700">+${u.direct} direct unlocks</span>`;
    uList.appendChild(d);
  });

  scheduleSupplyTelemetry();
  const jGrid = document.getElementById("jobsGrid");
  if (jGrid) {
    jGrid.innerHTML = "";
    const showAds = roleAds.length ? roleAds : fp;
    document.getElementById("jobsSub").textContent = `Showing ${showAds.length} sampled ${STATE.role || ""} postings. Green tags match your active stack.`;
    showAds.slice(0, 120).forEach(ad => {
      const tags = (ad.skills && ad.skills.length)
        ? ad.skills.map(s => `<span class="tag${STATE.selected.has(s) ? " matched" : ""}">${s}</span>`).join("")
        : `<span class="tag">No keywords matched</span>`;
      const link = ad.redirect_url
        ? `<a class="apply-btn" href="${ad.redirect_url}" target="_blank" rel="noopener">View Official Listing &rarr;</a>`
        : "";
      const card = document.createElement("div");
      card.className = "job-card";
      card.innerHTML = `<div><div class="job-title">${ad.title}</div><div class="job-meta">${ad.company} &middot; ${ad.location} &middot; ${TIER_NAMES[ad.tier] || ad.tier} &middot; ${ad.posted_date} &middot; via ${(ad.source || "").toUpperCase()}</div></div><div class="tag-row">${tags}</div>${link}`;
      jGrid.appendChild(card);
    });
  }
}

async function init() {
  let data;
  try {
    const res = await fetch("/api/market");
    if (!res.ok) throw new Error("HTTP " + res.status);
    data = await res.json();
  } catch (err) {
    document.getElementById("freshness").textContent = "Retrying live connection...";
    setTimeout(init, 2500);
    return;
  }
  STATE.postings = data.postings;
  STATE.skills = data.skills;
  document.getElementById("freshness").innerHTML = `<span class="live-dot"></span>${data.is_live ? "LIVE DB " : "PREVIEW "}${data.last_updated}`;
  const countries = ["ALL", ...new Set(data.postings.map(p => p.country))];
  const cBox = document.getElementById("countryPills");
  countries.forEach(c => {
    const b = document.createElement("button");
    b.className = "chip" + (c === "ALL" ? " active" : "");
    b.textContent = COUNTRY_NAMES[c] || c.toUpperCase();
    b.onclick = () => { STATE.country = c; [...cBox.children].forEach(x => x.classList.remove("active")); b.classList.add("active"); render(); };
    cBox.appendChild(b);
  });
  const tBox = document.getElementById("tierPills");
  Object.entries(TIER_NAMES).forEach(([k, v]) => {
    const b = document.createElement("button");
    b.className = "chip" + (k === "ALL" ? " active" : "");
    b.textContent = v;
    b.onclick = () => { STATE.tier = k; [...tBox.children].forEach(x => x.classList.remove("active")); b.classList.add("active"); render(); };
    tBox.appendChild(b);
  });
  const remBox = document.getElementById("remotePills");
  if (remBox) {
    Object.entries(REMOTE_NAMES).forEach(([k, v]) => {
      const b = document.createElement("button");
      b.className = "chip" + (k === "ALL" ? " active" : "");
      b.textContent = v;
      b.onclick = () => { STATE.remote = k; [...remBox.children].forEach(x => x.classList.remove("active")); b.classList.add("active"); render(); };
      remBox.appendChild(b);
    });
  }
  const sCloud = document.getElementById("skillCloud");
  const activeSkillSet = new Set(data.postings.flatMap(p => p.skills));
  const displaySkills = data.skills.filter(s => activeSkillSet.has(s.name) || STATE.selected.has(s.name));
  (displaySkills.length ? displaySkills : data.skills.slice(0, 120)).forEach(s => {
    const b = document.createElement("button");
    b.className = "sk-chip" + (STATE.selected.has(s.name) ? " on" : "");
    b.textContent = s.name;
    b.onclick = () => { if (STATE.selected.has(s.name)) { STATE.selected.delete(s.name); b.classList.remove("on"); } else { STATE.selected.add(s.name); b.classList.add("on"); } render(); };
    sCloud.appendChild(b);
  });
  applyLanguage();
  render();
}

document.getElementById("aiBtn").onclick = async () => {
  const q = document.getElementById("aiInput").value.trim();
  if (!q) return;
  const box = document.getElementById("aiAns");
  box.style.display = "block";
  box.textContent = "Running grounded database query...";
  const r = await fetch("/api/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question: q }) });
  const d = await r.json();
  box.innerHTML = `<strong>Tool: ${d.tool_used}</strong><br>${d.answer}`;
};


// Pointer spotlight glow across cards and job listings
document.addEventListener("pointermove", (e) => {
  const target = e.target.closest(".card, .job-card");
  if (!target) return;
  const rect = target.getBoundingClientRect();
  target.style.setProperty("--mx", `${e.clientX - rect.left}px`);
  target.style.setProperty("--my", `${e.clientY - rect.top}px`);
}, { passive: true });

// Allow horizontal trackpad/wheel swiping on pill rows
document.querySelectorAll(".pill-row").forEach(row => {
  row.addEventListener("wheel", (e) => {
    if (Math.abs(e.deltaY) > Math.abs(e.deltaX) && row.scrollWidth > row.clientWidth) {
      row.scrollLeft += e.deltaY;
    }
  }, { passive: true });
});

init();

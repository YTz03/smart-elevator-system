/* Smart Elevator 3D Dashboard cockpit controller backed by 005-api */
(function () {
  "use strict";

  const { expandFloors, elevatorMotionState, createRenderer } = window.ElevatorRenderer3D;

  const state = {
    mode: "simulate",
    subTab: "setup",
    reqFilter: "all",
    presetConfig: null,
    draftConfig: null,
    availableAlgorithms: [],
    selectedAlgorithms: ["smart_dd"],
    remoteTargets: [],
    generatorOptions: {
      num_requests: 25,
      duration_s: 30,
      arrival_mode: "uniform",
    },
    simulatorOptions: {
      avg_person_weight_kg: 75,
    },
    uploadedRequestsCsv: null,
    activeRuns: [],
    activeRequestsCsv: null,
    simTime: 0,
    maxTime: 10,
    running: true,
    speed: 1,
  };

  const el = (id) => document.getElementById(id);
  const canvas = el("sim");
  const renderer = createRenderer(canvas);

  function showMsg(node, text, isOk) {
    node.textContent = text;
    node.className = "msg " + (isOk ? "ok" : "err");
  }

  function clearMsg(node) {
    node.textContent = "";
    node.className = "msg";
  }

  function formatFriendlyError(rawText) {
    const text = String(rawText || "").trim();
    if (!text) return "Something went wrong. Please check your settings and try again.";

    // JSON syntax error from browser
    if (text.includes("Unexpected token") || text.includes("JSON.parse") || text.startsWith("Invalid JSON")) {
      return "Invalid JSON file: please check the file format.";
    }

    // Rule 1: duplicate elevator IDs
    if (/Rule 1|duplicate elevator/i.test(text)) {
      return "Each elevator must have a unique ID (e.g., E1, E2).";
    }
    // Rule 2: elevator floor outside building floors
    const r2 = text.match(/Elevator\s+'?([^'\s:]+)'?.*not in building/i) || text.match(/Rule 2[:\s]+([^[\n]+)/i);
    if (r2 && /Rule 2|not in building/i.test(text)) {
      return r2[1] && !r2[1].includes(" ")
        ? `Elevator ${r2[1]}: its served floors must stay inside the building's floor range.`
        : "Each elevator's served floors must stay inside the building's floor range.";
    }
    // Rule 3: initial_floor outside elevator served floors
    const r3 = text.match(/initial_floor\s+(-?\d+).*elevator\s+'?([^'\s.,]+)/i)
      || text.match(/Elevator\s+'?([^'\s:]+)'?.*initial_floor\s+(-?\d+)/i);
    if (/Rule 3|initial_floor/i.test(text)) {
      if (r3 && r3[1] && r3[2]) {
        const isNumFirst = /^-?\d+$/.test(r3[1]);
        const initFl = isNumFirst ? r3[1] : r3[2];
        const eid = isNumFirst ? r3[2] : r3[1];
        return `Elevator ${eid}: Initial floor (${initFl}) must be inside its served floors.`;
      }
      return "An elevator's Initial floor must be inside its served floors.";
    }
    // Rule 4: max < min
    if (/Rule 4|max.*>=.*min|max < min/i.test(text)) {
      return "Invalid floor range: Max Floor must be greater than or equal to Min Floor.";
    }
    // Rule 5: boarding_time_s min > mean
    if (/Rule 5|boarding_time_s/i.test(text)) {
      return "Boarding time error: Min boarding time cannot exceed Mean boarding time.";
    }
    // Rule 6: src == dst or unservable trip
    if (/Rule 6|no elevator serves/i.test(text)) {
      return "Invalid request: start and destination floors must differ and be served by at least one elevator.";
    }
    // Rule 7: lobby_floor outside building
    if (/Rule 7|lobby_floor/i.test(text)) {
      return "Lobby floor must be inside the building's floor range.";
    }
    // Rule 8: ineligible assignment
    if (/Rule 8/i.test(text)) {
      return "Selected elevator does not serve both start and destination floors.";
    }
    // Remote unreachable / timeout
    if (/timed out|transport error|Connection|Failed to fetch/i.test(text)) {
      return "Could not reach the server or remote allocator URL. Check that it is running and reachable.";
    }

    // Fallback: strip Pydantic boilerplate & internal error codes
    let cleaned = text
      .replace(/^\[[A-Z0-9_]+\]\s*/, "")
      .replace(/^\d+\s+validation errors?\s+for\s+[^\n]+\n?/i, "")
      .replace(/Value error,\s*/gi, "")
      .replace(/\[type=[^\]]+\]/g, "")
      .replace(/For further information visit\s+\S+/gi, "")
      .replace(/\s+/g, " ")
      .trim();
    if (cleaned.length > 180) {
      cleaned = cleaned.slice(0, 177).trimEnd() + "...";
    }
    return cleaned || "Invalid configuration. Please check your building and elevator settings.";
  }

  function extractErrorMessage(body, fallback) {
    if (body && body.error && body.error.message) {
      return formatFriendlyError(body.error.message);
    }
    if (body && body.detail) return formatFriendlyError(JSON.stringify(body.detail));
    return formatFriendlyError(fallback);
  }

  async function apiJson(url, options) {
    const resp = await fetch(url, options);
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(extractErrorMessage(data, `HTTP ${resp.status}`));
    }
    return data;
  }

  function downloadText(filename, text) {
    const blob = new Blob([text], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  function computeTimelineMax(runs) {
    let m = 10.0;
    for (const run of runs) {
      if (run.events && run.events.length) {
        m = Math.max(m, run.events[run.events.length - 1].time_s + 2.5);
      }
    }
    return m;
  }

  function renderAlgorithms() {
    const box = el("algoCheckboxes");
    box.innerHTML = "";
    for (const algo of state.availableAlgorithms) {
      const label = document.createElement("label");
      label.className = "algo-chip";
      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.value = algo.key;
      cb.checked = state.selectedAlgorithms.includes(algo.key);
      cb.onchange = () => {
        if (cb.checked) {
          if (!state.selectedAlgorithms.includes(algo.key)) state.selectedAlgorithms.push(algo.key);
        } else {
          state.selectedAlgorithms = state.selectedAlgorithms.filter((k) => k !== algo.key);
        }
      };
      const span = document.createElement("span");
      span.textContent = algo.is_default ? `${algo.display_name} (default)` : algo.display_name;
      label.appendChild(cb);
      label.appendChild(span);
      box.appendChild(label);
    }
  }

  function renderRemoteTargets() {
    const list = el("remoteList");
    el("remoteCountLabel").textContent = `${state.remoteTargets.length} added`;
    list.innerHTML = "";
    if (!state.remoteTargets.length) {
      list.innerHTML = '<div style="font-size:0.73rem;color:#64748b;">No remote allocators added.</div>';
      return;
    }
    state.remoteTargets.forEach((rt, idx) => {
      const card = document.createElement("div");
      card.className = "workload-card";
      card.innerHTML = `
        <div class="plan-head">
          <span>Remote #${idx + 1}</span>
          <button type="button" class="danger rm-remote">Remove</button>
        </div>
        <div class="grid-2">
          <label class="field">Label <input type="text" class="rt-name" value="${rt.name}" /></label>
          <label class="field">Algorithm <input type="text" class="rt-algo" value="${rt.algorithm}" /></label>
          <label class="field">Base URL <input type="text" class="rt-url" value="${rt.base_url}" placeholder="192.168.1.50:8000" /></label>
          <label class="field">Timeout (s) <input type="number" min="1" step="1" class="rt-timeout" value="${rt.timeout_s}" /></label>
        </div>
      `;
      card.querySelector(".rm-remote").onclick = () => {
        state.remoteTargets.splice(idx, 1);
        renderRemoteTargets();
      };
      card.querySelector(".rt-name").oninput = (e) => { rt.name = e.target.value; };
      card.querySelector(".rt-algo").oninput = (e) => { rt.algorithm = e.target.value; };
      card.querySelector(".rt-url").oninput = (e) => { rt.base_url = e.target.value; };
      card.querySelector(".rt-timeout").oninput = (e) => { rt.timeout_s = Number(e.target.value) || 10; };
      list.appendChild(card);
    });
  }

  function updateBuildingSummary() {
    const cfg = state.draftConfig;
    if (!cfg) return;
    const floors = expandFloors(cfg.building.floors);
    el("buildingSummaryTitle").textContent = cfg.building.name || "Building";
    el("buildingSummaryMeta").textContent = `Floors ${floors[0]}..${floors[floors.length - 1]} • Seed ${cfg.seed}`;
  }

  function renderElevators() {
    const cfg = state.draftConfig;
    const list = el("elevList");
    list.innerHTML = "";
    el("elevCountLabel").textContent = String(cfg.building.elevators.length);

    cfg.building.elevators.forEach((elev, idx) => {
      const det = document.createElement("details");
      det.className = "card-box";
      const isList = Array.isArray(elev.floors);
      const fl = expandFloors(elev.floors);
      const minVal = fl[0];
      const maxVal = fl[fl.length - 1];
      const listVal = isList ? elev.floors.join(", ") : "";
      const modeLabel = isList ? `Express (${fl.length} fl)` : `Local (${minVal}..${maxVal})`;

      det.innerHTML = `
        <summary>
          <span>${elev.id} • ${modeLabel}</span>
          <span class="summary-sub">${elev.max_persons} pax • ${elev.max_speed_floors_per_s} fl/s ▾</span>
        </summary>
        <div class="card-inner">
          <div style="display:flex;justify-content:flex-end;margin-bottom:6px;">
            <button type="button" class="danger rm-elev">Remove ${elev.id}</button>
          </div>
          <div class="grid-3">
            <label class="field">ID <input type="text" class="ev-id" value="${elev.id}" /></label>
            <label class="field">Initial Floor <input type="number" step="1" class="ev-init" value="${elev.initial_floor}" /></label>
            <label class="field">Floor Mode
              <select class="ev-fmode">
                <option value="range" ${!isList ? "selected" : ""}>Range</option>
                <option value="list" ${isList ? "selected" : ""}>Express List</option>
              </select>
            </label>
            <label class="field ev-range-box ${isList ? "hidden" : ""}">Min Floor <input type="number" step="1" class="ev-min" value="${minVal}" /></label>
            <label class="field ev-range-box ${isList ? "hidden" : ""}">Max Floor <input type="number" step="1" class="ev-max" value="${maxVal}" /></label>
            <label class="field ev-list-box ${!isList ? "hidden" : ""}" style="grid-column: span 2;">Served Floors (comma-separated)
              <input type="text" class="ev-flist" value="${listVal}" placeholder="0, 10, 11, 12" />
            </label>
            <label class="field">Max Persons <input type="number" min="1" step="1" class="ev-pers" value="${elev.max_persons}" /></label>
            <label class="field">Max Weight (kg) <input type="number" min="1" step="10" class="ev-kg" value="${elev.max_weight_kg}" /></label>
            <label class="field">Speed (fl/s) <input type="number" min="0.1" step="0.1" class="ev-spd" value="${elev.max_speed_floors_per_s}" /></label>
            <label class="field">Accel (fl/s²) <input type="number" min="0.1" step="0.1" class="ev-acc" value="${elev.acceleration_floors_per_s2}" /></label>
            <label class="field">Door Open (s) <input type="number" min="0" step="0.1" class="ev-open" value="${elev.door_open_s}" /></label>
            <label class="field">Door Close (s) <input type="number" min="0" step="0.1" class="ev-close" value="${elev.door_close_s}" /></label>
            <label class="field">Board Mean (s) <input type="number" min="0.1" step="0.1" class="ev-bmean" value="${elev.boarding_time_s.mean}" /></label>
            <label class="field">Board Std (s) <input type="number" min="0" step="0.1" class="ev-bstd" value="${elev.boarding_time_s.std}" /></label>
            <label class="field">Board Min (s) <input type="number" min="0" step="0.1" class="ev-bmin" value="${elev.boarding_time_s.min}" /></label>
          </div>
        </div>
      `;

      det.querySelector(".rm-elev").onclick = () => {
        if (cfg.building.elevators.length <= 1) {
          showMsg(el("feedback"), "At least 1 elevator is required.", false);
          return;
        }
        cfg.building.elevators.splice(idx, 1);
        renderElevators();
      };

      const fmodeEl = det.querySelector(".ev-fmode");
      fmodeEl.onchange = () => {
        if (fmodeEl.value === "list") {
          elev.floors = expandFloors(elev.floors);
        } else {
          const cur = expandFloors(elev.floors);
          elev.floors = { min: cur[0], max: cur[cur.length - 1] };
        }
        renderElevators();
      };

      det.querySelector(".ev-id").oninput = (e) => { elev.id = e.target.value; };
      det.querySelector(".ev-init").oninput = (e) => { elev.initial_floor = parseInt(e.target.value, 10) || 0; };
      det.querySelector(".ev-min").oninput = (e) => {
        if (!Array.isArray(elev.floors)) elev.floors.min = parseInt(e.target.value, 10) || 0;
      };
      det.querySelector(".ev-max").oninput = (e) => {
        if (!Array.isArray(elev.floors)) elev.floors.max = parseInt(e.target.value, 10) || 0;
      };
      det.querySelector(".ev-flist").oninput = (e) => {
        const parsed = e.target.value
          .split(",")
          .map((s) => parseInt(s.trim(), 10))
          .filter((n) => Number.isInteger(n));
        if (parsed.length) elev.floors = parsed;
      };
      det.querySelector(".ev-pers").oninput = (e) => { elev.max_persons = parseInt(e.target.value, 10) || 1; };
      det.querySelector(".ev-kg").oninput = (e) => { elev.max_weight_kg = parseFloat(e.target.value) || 1; };
      det.querySelector(".ev-spd").oninput = (e) => { elev.max_speed_floors_per_s = parseFloat(e.target.value) || 0.1; };
      det.querySelector(".ev-acc").oninput = (e) => { elev.acceleration_floors_per_s2 = parseFloat(e.target.value) || 0.1; };
      det.querySelector(".ev-open").oninput = (e) => { elev.door_open_s = parseFloat(e.target.value) || 0; };
      det.querySelector(".ev-close").oninput = (e) => { elev.door_close_s = parseFloat(e.target.value) || 0; };
      det.querySelector(".ev-bmean").oninput = (e) => { elev.boarding_time_s.mean = parseFloat(e.target.value) || 0.1; };
      det.querySelector(".ev-bstd").oninput = (e) => { elev.boarding_time_s.std = parseFloat(e.target.value) || 0; };
      det.querySelector(".ev-bmin").oninput = (e) => { elev.boarding_time_s.min = parseFloat(e.target.value) || 0; };

      list.appendChild(det);
    });
  }

  function renderBuildingForm() {
    const cfg = state.draftConfig;
    const b = cfg.building;
    const meta = b.metadata || {};
    const floors = expandFloors(b.floors);

    el("bName").value = b.name || "";
    el("bSeed").value = cfg.seed;
    el("bMin").value = Array.isArray(b.floors) ? floors[0] : b.floors.min;
    el("bMax").value = Array.isArray(b.floors) ? floors[floors.length - 1] : b.floors.max;
    el("bType").value = meta.building_type || "office";
    el("bLobby").value = meta.lobby_floor ?? 0;
    el("bOccupants").value = meta.occupants ?? 0;
    el("bAddress").value = b.address || "";
    el("bAvgWeight").value = state.simulatorOptions.avg_person_weight_kg;
    el("gNumReq").value = state.generatorOptions.num_requests ?? "";
    el("gDuration").value = state.generatorOptions.duration_s;
    el("gArrivalMode").value = state.generatorOptions.arrival_mode;

    updateBuildingSummary();
    renderElevators();
  }

  function bindFormInputs() {
    const ensureMeta = () => {
      if (!state.draftConfig.building.metadata) state.draftConfig.building.metadata = {};
      return state.draftConfig.building.metadata;
    };
    el("bName").oninput = (e) => { state.draftConfig.building.name = e.target.value; updateBuildingSummary(); };
    el("bSeed").oninput = (e) => { state.draftConfig.seed = parseInt(e.target.value, 10) || 0; updateBuildingSummary(); };
    el("bMin").oninput = (e) => {
      const val = parseInt(e.target.value, 10) || 0;
      const curMax = Array.isArray(state.draftConfig.building.floors)
        ? Math.max(...state.draftConfig.building.floors)
        : state.draftConfig.building.floors.max;
      state.draftConfig.building.floors = { min: val, max: curMax };
      updateBuildingSummary();
    };
    el("bMax").oninput = (e) => {
      const val = parseInt(e.target.value, 10) || 0;
      const curMin = Array.isArray(state.draftConfig.building.floors)
        ? Math.min(...state.draftConfig.building.floors)
        : state.draftConfig.building.floors.min;
      state.draftConfig.building.floors = { min: curMin, max: val };
      updateBuildingSummary();
    };
    el("bType").onchange = (e) => { ensureMeta().building_type = e.target.value; };
    el("bLobby").oninput = (e) => { ensureMeta().lobby_floor = parseInt(e.target.value, 10) || 0; };
    el("bOccupants").oninput = (e) => { ensureMeta().occupants = Math.max(0, parseInt(e.target.value, 10) || 0); };
    el("bAddress").oninput = (e) => { state.draftConfig.building.address = e.target.value; };
    el("bAvgWeight").oninput = (e) => { state.simulatorOptions.avg_person_weight_kg = Math.max(10, parseFloat(e.target.value) || 75); };
    el("gNumReq").oninput = (e) => {
      const v = e.target.value.trim();
      state.generatorOptions.num_requests = v === "" ? null : Math.max(0, parseInt(v, 10) || 0);
    };
    el("gDuration").oninput = (e) => { state.generatorOptions.duration_s = Math.max(1, parseFloat(e.target.value) || 20); };
    el("gArrivalMode").onchange = (e) => { state.generatorOptions.arrival_mode = e.target.value; };
  }

  function buildComparisonRows(runs) {
    const validTotals = runs.map((r) =>
      r.metrics && r.metrics.completed_count > 0 ? r.metrics.total_time_s.avg : Infinity
    );
    const bestAvg = Math.min(...validTotals);
    const worstAvg = Math.max(...validTotals.filter((x) => Number.isFinite(x)), 0);

    return runs.map((run) => {
      const m = run.metrics;
      const avgTotal = m.total_time_s.avg;
      const isWinner = Number.isFinite(bestAvg) && m.completed_count > 0 && Math.abs(avgTotal - bestAvg) < 1e-6;
      let improvementPct = null;
      if (runs.length >= 2 && worstAvg > 0 && m.completed_count > 0 && avgTotal < worstAvg) {
        improvementPct = ((worstAvg - avgTotal) / worstAvg) * 100;
      }
      return {
        key: run.key,
        display_name: run.display_name,
        source: run.source || "simulate",
        avg_wait_s: m.wait_time_s.avg,
        avg_ride_s: m.ride_time_s.avg,
        avg_total_s: avgTotal,
        max_total_s: m.total_time_s.max,
        completed_count: m.completed_count,
        retries_or_unboarded: run.re_request_count ?? m.unboarded_count ?? 0,
        is_winner: isWinner && runs.length >= 2,
        improvement_pct: improvementPct,
        output_csv: run.output_csv || null,
      };
    });
  }

  function renderMetricsBar() {
    const listEl = el("metricsList");
    const detailEl = el("compareDetail");
    const exportBar = el("csvExportBar");
    exportBar.innerHTML = "";
    listEl.innerHTML = "";
    detailEl.innerHTML = "";

    if (!state.activeRuns.length) {
      listEl.innerHTML = '<div style="font-size:0.76rem;color:#64748b;">No simulation loaded.</div>';
      return;
    }

    if (state.activeRequestsCsv) {
      const reqBtn = document.createElement("button");
      reqBtn.className = "secondary small";
      reqBtn.type = "button";
      reqBtn.textContent = "requests.csv";
      reqBtn.onclick = () => downloadText("requests.csv", state.activeRequestsCsv);
      exportBar.appendChild(reqBtn);
    }

    const rows = buildComparisonRows(state.activeRuns);
    const maxScale = Math.max(1, ...rows.map((r) => r.avg_total_s));

    rows.forEach((row) => {
      if (row.output_csv) {
        const outBtn = document.createElement("button");
        outBtn.className = "secondary small";
        outBtn.type = "button";
        outBtn.textContent = `CSV (${row.key})`;
        outBtn.onclick = () => downloadText(`${row.key.replace(/[^a-z0-9_-]/gi, "_")}_output.csv`, row.output_csv);
        exportBar.appendChild(outBtn);
      }

      const pctWidth = Math.max(6, Math.min(100, (row.avg_total_s / maxScale) * 100));
      const card = document.createElement("div");
      card.className = `metric-card ${row.is_winner ? "winner" : ""}`;
      card.innerHTML = `
        <div class="metric-card-top">
          <strong>${row.display_name}</strong>
          <span>
            ${row.is_winner ? '<span class="badge st-win">WINNER</span>' : ""}
            ${row.improvement_pct !== null && row.is_winner ? `<span style="color:#34d399;font-size:0.71rem;margin-left:4px;">${row.improvement_pct.toFixed(1)}% faster</span>` : ""}
          </span>
        </div>
        <div class="metric-kpis">
          <span>Wait <strong>${row.avg_wait_s.toFixed(1)}s</strong></span>
          <span>Ride <strong>${row.avg_ride_s.toFixed(1)}s</strong></span>
          <span>Total <strong style="color:#38bdf8;">${row.avg_total_s.toFixed(1)}s</strong></span>
          <span>Done ${row.completed_count}</span>
          <span>Retries ${row.retries_or_unboarded}</span>
        </div>
        <div class="bar-track">
          <div class="bar-fill ${row.is_winner ? "winner" : ""}" style="width:${pctWidth.toFixed(1)}%;"></div>
        </div>
      `;
      listEl.appendChild(card);

      const waitPct = Math.max(0, Math.min(100, (row.avg_wait_s / maxScale) * 100));
      const ridePct = Math.max(0, Math.min(100, (row.avg_ride_s / maxScale) * 100));
      const det = document.createElement("div");
      det.className = "workload-card";
      det.innerHTML = `
        <div class="metric-card-top">
          <strong>${row.display_name}</strong>
          ${row.is_winner ? '<span class="badge st-win">BEST TOTAL</span>' : ""}
        </div>
        <div class="metric-kpis" style="margin-bottom:5px;">
          <span>Avg Wait: ${row.avg_wait_s.toFixed(2)}s</span>
          <span>Avg Ride: ${row.avg_ride_s.toFixed(2)}s</span>
          <span>Avg Total: <strong>${row.avg_total_s.toFixed(2)}s</strong></span>
          <span>Max Total: ${row.max_total_s.toFixed(2)}s</span>
        </div>
        <div class="bar-track" style="height:8px;display:flex;gap:1px;">
          <div style="width:${waitPct.toFixed(1)}%;background:#fbbf24;" title="Wait"></div>
          <div style="width:${ridePct.toFixed(1)}%;background:#38bdf8;" title="Ride"></div>
        </div>
      `;
      detailEl.appendChild(det);
    });
  }

  function renderSidePanels(renderInfo) {
    if (state.mode !== "simulate" || state.subTab !== "live") return;
    const t = state.simTime;
    const cfg = state.draftConfig;
    const runs = state.activeRuns;
    if (!cfg || !runs.length) return;

    const elevColorById = renderInfo.elevColorById || {};
    let planHtml = "";
    let reqHtml = "";

    runs.forEach((run) => {
      const events = run.events || [];
      const byReq = {};
      for (const ev of events) {
        if (!byReq[ev.request_id]) byReq[ev.request_id] = {};
        byReq[ev.request_id][ev.event] = ev;
      }

      planHtml += `<div style="font-size:0.73rem;color:#7dd3fc;font-weight:700;margin:6px 0 4px;">${run.display_name}</div>`;
      for (const elev of cfg.building.elevators) {
        const color = elevColorById[elev.id] || "#38bdf8";
        const curFloor = Math.round(elevatorMotionState(elev, t, events).floor);
        const upcoming = [];
        const seen = new Set();
        for (const ev of events) {
          if (ev.elevator_id !== elev.id) continue;
          const r = byReq[ev.request_id];
          if (!r || !r.ASSIGN || t < r.ASSIGN.time_s) continue;
          if (ev.event === "PICKUP" && t < ev.time_s) {
            const key = "P" + ev.floor;
            if (!seen.has(key)) { seen.add(key); upcoming.push("F" + ev.floor + "(in)"); }
          } else if (ev.event === "DROPOFF" && t < ev.time_s) {
            const key = "D" + ev.floor;
            if (!seen.has(key)) { seen.add(key); upcoming.push("F" + ev.floor + "(out)"); }
          }
        }
        planHtml += `
          <div class="plan-card">
            <div class="plan-head">
              <span style="color:${color};">${elev.id} @ F${curFloor}</span>
              <span style="color:#94a3b8;">${upcoming.length ? upcoming.length + " stop(s)" : "Idle"}</span>
            </div>
            <div class="plan-queue">${upcoming.length ? "Next: " + upcoming.join(" -> ") : "No pending stops"}</div>
          </div>
        `;
      }

      const allReqs = Object.entries(byReq)
        .filter(([, r]) => Boolean(r.ASSIGN))
        .map(([rid, r]) => ({ rid, ...r }))
        .sort((a, b) => a.ASSIGN.time_s - b.ASSIGN.time_s);

      const visible = allReqs.filter((r) => {
        if (t < r.ASSIGN.time_s) return false;
        const st = (!r.PICKUP || !r.DROPOFF)
          ? "retry"
          : (t >= r.DROPOFF.time_s ? "done" : (t >= r.PICKUP.time_s ? "ride" : "wait"));
        return state.reqFilter === "all" || state.reqFilter === st;
      });

      reqHtml += `<div style="font-size:0.73rem;color:#7dd3fc;font-weight:700;margin:8px 0 4px;">${run.display_name}</div>`;
      if (!visible.length) {
        reqHtml += '<div style="color:#64748b;font-size:0.74rem;margin-bottom:6px;">No matching requests at this time.</div>';
      } else {
        for (const r of visible) {
          const eid = r.ASSIGN.elevator_id;
          const eColor = elevColorById[eid] || "#38bdf8";
          let stCls = "st-wait";
          let stTxt = "WAIT";
          if (!r.PICKUP || !r.DROPOFF) {
            stCls = "st-retry";
            stTxt = "RETRY";
          } else if (t >= r.DROPOFF.time_s) {
            stCls = "st-done";
            stTxt = "DONE";
          } else if (t >= r.PICKUP.time_s) {
            stCls = "st-ride";
            stTxt = "RIDE";
          }
          reqHtml += `
            <div class="req-row">
              <span><strong>${r.rid}</strong> t=${r.ASSIGN.time_s.toFixed(1)}s</span>
              <span>F${r.ASSIGN.src} -> F${r.ASSIGN.dst}</span>
              <span class="badge" style="background:${eColor}22;color:${eColor};">${eid}</span>
              <span class="badge ${stCls}">${stTxt}</span>
            </div>
          `;
        }
      }
    });

    el("planList").innerHTML = planHtml;
    el("reqLog").innerHTML = reqHtml;
  }

  function applyLoadedSimulation(config, runs, requestsCsv) {
    state.draftConfig = JSON.parse(JSON.stringify(config));
    state.activeRuns = runs;
    state.activeRequestsCsv = requestsCsv;
    state.maxTime = computeTimelineMax(runs);
    state.simTime = 0;
    state.running = true;
    el("toggle").textContent = "Pause";
    el("scrubber").max = String(state.maxTime.toFixed(1));
    el("scrubber").value = "0";
    el("maxTimeLabel").textContent = state.maxTime.toFixed(1) + "s";
    el("title").textContent = `${config.building.name} — 3D Simulation`;
    renderBuildingForm();
    renderMetricsBar();
  }

  async function runSimulation() {
    const feedback = el("feedback");
    clearMsg(feedback);
    if (!state.selectedAlgorithms.length && !state.remoteTargets.length) {
      showMsg(feedback, "Select at least one local algorithm or add a remote allocator URL.", false);
      return;
    }

    const payload = {
      config: state.draftConfig,
      algorithms: [...state.selectedAlgorithms],
      remote_allocators: state.remoteTargets.map((rt) => ({
        name: rt.name,
        base_url: rt.base_url,
        algorithm: rt.algorithm || "smart_dd",
        timeout_s: Number(rt.timeout_s) || 10,
      })),
      simulator_options: { avg_person_weight_kg: state.simulatorOptions.avg_person_weight_kg },
    };
    if (state.uploadedRequestsCsv !== null) {
      payload.requests_csv = state.uploadedRequestsCsv;
    } else {
      payload.generator_options = {
        num_requests: state.generatorOptions.num_requests,
        duration_s: state.generatorOptions.duration_s,
        arrival_mode: state.generatorOptions.arrival_mode,
      };
    }

    el("applyBtn").disabled = true;
    try {
      const res = await apiJson("/api/simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      applyLoadedSimulation(state.draftConfig, res.results, res.requests_csv);
      showMsg(
        feedback,
        `Simulated ${res.request_count} request(s) across ${res.results.length} target(s).`,
        true
      );
    } catch (err) {
      showMsg(feedback, String(err.message || err), false);
    } finally {
      el("applyBtn").disabled = false;
    }
  }

  async function runReplay() {
    const fb = el("replayFeedback");
    clearMsg(fb);
    let parsedCfg;
    try {
      parsedCfg = JSON.parse(el("replayConfigInput").value);
    } catch (err) {
      showMsg(fb, `Invalid config.json: ${err.message}`, false);
      return;
    }
    const csvText = el("replayCsvInput").value;
    if (!csvText.trim()) {
      showMsg(fb, "Please upload or paste an output.csv file.", false);
      return;
    }

    el("runReplayBtn").disabled = true;
    try {
      const res = await apiJson("/api/replay", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ config: parsedCfg, output_csv: csvText }),
      });
      const replayRun = {
        key: "replay",
        display_name: "Uploaded Replay",
        source: "replay",
        metrics: res.metrics,
        re_request_count: res.metrics.unboarded_count,
        events: res.events,
        output_csv: csvText,
      };
      applyLoadedSimulation(parsedCfg, [replayRun], null);
      showMsg(fb, `Validated ${res.event_count} event row(s) (${res.metrics.completed_count} completed).`, true);
    } catch (err) {
      showMsg(fb, String(err.message || err), false);
    } finally {
      el("runReplayBtn").disabled = false;
    }
  }

  function switchMode(mode) {
    state.mode = mode;
    el("modeSimBtn").classList.toggle("active", mode === "simulate");
    el("modeReplayBtn").classList.toggle("active", mode === "replay");
    el("simulatePane").classList.toggle("hidden", mode !== "simulate");
    el("replayPane").classList.toggle("hidden", mode !== "replay");
  }

  function switchSubTab(tab) {
    state.subTab = tab;
    el("tabSetupBtn").classList.toggle("active", tab === "setup");
    el("tabLiveBtn").classList.toggle("active", tab === "live");
    el("tabCompareBtn").classList.toggle("active", tab === "compare");
    el("panelSetup").classList.toggle("hidden", tab !== "setup");
    el("panelLive").classList.toggle("hidden", tab !== "live");
    el("panelCompare").classList.toggle("hidden", tab !== "compare");
  }

  function wireControls() {
    el("modeSimBtn").onclick = () => switchMode("simulate");
    el("modeReplayBtn").onclick = () => switchMode("replay");
    el("tabSetupBtn").onclick = () => switchSubTab("setup");
    el("tabLiveBtn").onclick = () => switchSubTab("live");
    el("tabCompareBtn").onclick = () => switchSubTab("compare");

    el("reqFilters").querySelectorAll(".filter-chip").forEach((btn) => {
      btn.onclick = () => {
        state.reqFilter = btn.dataset.filter || "all";
        el("reqFilters").querySelectorAll(".filter-chip").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
      };
    });

    el("presetSmartBtn").onclick = () => {
      state.selectedAlgorithms = ["smart_dd"];
      renderAlgorithms();
    };
    el("presetAllBtn").onclick = () => {
      state.selectedAlgorithms = state.availableAlgorithms.map((a) => a.key);
      renderAlgorithms();
    };

    el("toggle").onclick = () => {
      if (!state.running && state.simTime >= state.maxTime) {
        state.simTime = 0;
        state.running = true;
        el("toggle").textContent = "Pause";
        return;
      }
      state.running = !state.running;
      el("toggle").textContent = state.running ? "Pause" : "Play";
    };

    el("reset").onclick = () => {
      state.simTime = 0;
      state.running = true;
      el("toggle").textContent = "Pause";
    };

    el("resetCamBtn").onclick = () => renderer.resetCamera();
    el("speedSelect").onchange = (e) => { state.speed = parseFloat(e.target.value) || 1; };

    el("scrubber").oninput = (e) => {
      state.simTime = Math.max(0, Math.min(state.maxTime, parseFloat(e.target.value) || 0));
      state.running = false;
      el("toggle").textContent = "Play";
    };

    el("applyBtn").onclick = runSimulation;
    el("runReplayBtn").onclick = runReplay;

    el("addRemoteBtn").onclick = () => {
      state.remoteTargets.push({
        name: `Remote ${state.remoteTargets.length + 1}`,
        base_url: "http://localhost:8001",
        algorithm: "smart_dd",
        timeout_s: 10,
      });
      renderRemoteTargets();
    };

    el("addElevBtn").onclick = () => {
      const elevs = state.draftConfig.building.elevators;
      const floors = expandFloors(state.draftConfig.building.floors);
      const nextNum = elevs.length + 1;
      const base = elevs[0] ? JSON.parse(JSON.stringify(elevs[0])) : {};
      elevs.push({
        ...base,
        id: "E" + nextNum,
        floors: { min: floors[0], max: floors[floors.length - 1] },
        initial_floor: state.draftConfig.building.metadata?.lobby_floor ?? floors[0],
      });
      renderElevators();
    };

    el("importCfgBtn").onclick = () => el("cfgJsonFile").click();
    el("importReqCsvBtn").onclick = () => el("reqCsvFile").click();
    el("importReplayCfgBtn").onclick = () => el("replayCfgFile").click();
    el("importReplayCsvBtn").onclick = () => el("replayCsvFile").click();

    el("resetPresetBtn").onclick = () => {
      if (!state.presetConfig) return;
      state.draftConfig = JSON.parse(JSON.stringify(state.presetConfig));
      renderBuildingForm();
      showMsg(el("feedback"), "Reset to Ariel Tower preset.", true);
    };

    el("cfgJsonFile").onchange = async (e) => {
      const file = e.target.files && e.target.files[0];
      if (!file) return;
      const fb = el("feedback");
      clearMsg(fb);
      try {
        const parsed = JSON.parse(await file.text());
        await apiJson("/api/validate-config", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(parsed),
        });
        state.draftConfig = parsed;
        renderBuildingForm();
        showMsg(fb, `Loaded building file: ${file.name}`, true);
      } catch (err) {
        showMsg(fb, String(err.message || err), false);
      } finally {
        e.target.value = "";
      }
    };

    el("reqCsvFile").onchange = async (e) => {
      const file = e.target.files && e.target.files[0];
      if (!file) return;
      state.uploadedRequestsCsv = await file.text();
      el("reqCsvStatus").textContent = `File: ${file.name}`;
      el("clearReqCsvBtn").classList.remove("hidden");
    };

    el("clearReqCsvBtn").onclick = () => {
      state.uploadedRequestsCsv = null;
      el("reqCsvFile").value = "";
      el("reqCsvStatus").textContent = "Using generated workload";
      el("clearReqCsvBtn").classList.add("hidden");
    };

    el("useCurrentCfgBtn").onclick = () => {
      el("replayConfigInput").value = JSON.stringify(state.draftConfig, null, 2);
    };

    el("replayCfgFile").onchange = async (e) => {
      const file = e.target.files && e.target.files[0];
      if (file) el("replayConfigInput").value = await file.text();
    };

    el("replayCsvFile").onchange = async (e) => {
      const file = e.target.files && e.target.files[0];
      if (file) el("replayCsvInput").value = await file.text();
    };

    bindFormInputs();
  }

  let lastFrameTs = performance.now();
  let lastLogRefresh = 0;

  function tick(now) {
    const dt = (now - lastFrameTs) / 1000;
    lastFrameTs = now;

    if (state.running && state.activeRuns.length) {
      state.simTime += dt * state.speed;
      if (state.simTime >= state.maxTime) {
        state.simTime = state.maxTime;
        state.running = false;
        el("toggle").textContent = "Replay";
      }
      el("scrubber").value = String(state.simTime.toFixed(1));
    }

    el("clock").textContent = `t = ${state.simTime.toFixed(1)}s`;
    const info = renderer.render(state.draftConfig, state.activeRuns, state.simTime);

    if (state.draftConfig && info.minF !== undefined) {
      el("status").textContent =
        `${state.activeRuns.length} target(s) • ${info.elevCount} elevators • Floors ${info.minF}..${info.maxF} • Waiting: ${info.totalWaiting}`;
    }

    if (now - lastLogRefresh > 160) {
      lastLogRefresh = now;
      renderSidePanels(info);
    }

    requestAnimationFrame(tick);
  }

  async function bootstrap() {
    wireControls();
    renderRemoteTargets();
    try {
      const [presetsRes, algosRes] = await Promise.all([
        apiJson("/api/presets"),
        apiJson("/api/algorithms"),
      ]);
      state.presetConfig = presetsRes.presets[0].config;
      state.draftConfig = JSON.parse(JSON.stringify(state.presetConfig));
      state.availableAlgorithms = algosRes.algorithms;
      state.selectedAlgorithms = [algosRes.default_algorithm || "smart_dd"];
      el("replayConfigInput").value = JSON.stringify(state.presetConfig, null, 2);

      renderAlgorithms();
      renderBuildingForm();
      await runSimulation();
    } catch (err) {
      showMsg(el("feedback"), `Startup failed: ${err.message || err}`, false);
    }
    requestAnimationFrame(tick);
  }

  bootstrap();
})();

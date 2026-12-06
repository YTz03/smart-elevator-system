/* HiDPI 3D transparent glass building & passenger Canvas renderer */
(function (global) {
  "use strict";

  const COLORS = ["#38bdf8", "#f472b6", "#34d399", "#fbbf24", "#a78bfa", "#fb7185"];

  function expandFloors(floorsSpec) {
    if (Array.isArray(floorsSpec)) {
      return [...floorsSpec].sort((a, b) => a - b);
    }
    const out = [];
    for (let f = floorsSpec.min; f <= floorsSpec.max; f++) out.push(f);
    return out;
  }

  function buildElevatorStops(elev, events) {
    const openS = Math.max(0.25, elev.door_open_s || 1.0);
    const closeS = Math.max(0.25, elev.door_close_s || 1.0);
    const boardMeanS = Math.max(
      0.3,
      (elev.boarding_time_s && elev.boarding_time_s.mean) || elev.boarding_mean_s || 1.0
    );
    const assignTimeByReq = {};
    for (const e of events) {
      if (e.event === "ASSIGN") assignTimeByReq[e.request_id] = e.time_s;
    }
    const grouped = [];
    for (const e of events) {
      if (e.elevator_id !== elev.id) continue;
      if (e.event !== "PICKUP" && e.event !== "DROPOFF") continue;
      const assignT = assignTimeByReq[e.request_id] ?? 0;
      const last = grouped[grouped.length - 1];
      if (last && last.floor === e.floor && Math.abs(last.time_s - e.time_s) < 0.01) {
        if (e.event === "PICKUP") last.minAssignT = Math.min(last.minAssignT, assignT);
        last.hasPickup = last.hasPickup || e.event === "PICKUP";
        last.paxCount += 1;
      } else {
        grouped.push({
          floor: e.floor,
          time_s: e.time_s,
          hasPickup: e.event === "PICKUP",
          minAssignT: e.event === "PICKUP" ? assignT : Infinity,
          paxCount: 1,
        });
      }
    }
    const stops = [];
    for (const g of grouped) {
      const prevDepart = stops.length ? stops[stops.length - 1].departT : 0;
      const moveStartT = g.hasPickup && Number.isFinite(g.minAssignT)
        ? Math.max(prevDepart, g.minAssignT)
        : prevDepart;
      const arriveT = Math.max(moveStartT, g.time_s - openS);
      const openEndT = Math.max(arriveT + 0.05, g.time_s);
      const holdS = g.paxCount * boardMeanS;
      const closeStartT = openEndT + holdS;
      const departT = closeStartT + closeS;
      stops.push({ floor: g.floor, moveStartT, arriveT, openEndT, closeStartT, departT });
    }
    return stops;
  }

  function elevatorMotionState(elev, t, events) {
    const stops = buildElevatorStops(elev, events);
    if (!stops.length) return { floor: elev.initial_floor, doorOpen: 0 };
    let prevFloor = elev.initial_floor;
    for (const s of stops) {
      if (t <= s.moveStartT) return { floor: prevFloor, doorOpen: 0 };
      if (t < s.arriveT) {
        const dt = Math.max(0.0001, s.arriveT - s.moveStartT);
        const alpha = Math.max(0, Math.min(1, (t - s.moveStartT) / dt));
        return { floor: prevFloor + (s.floor - prevFloor) * alpha, doorOpen: 0 };
      }
      if (t <= s.departT) {
        let doorOpen = 1;
        if (t < s.openEndT) {
          doorOpen = (t - s.arriveT) / Math.max(0.0001, s.openEndT - s.arriveT);
        } else if (t > s.closeStartT) {
          doorOpen = 1 - (t - s.closeStartT) / Math.max(0.0001, s.departT - s.closeStartT);
        }
        return { floor: s.floor, doorOpen: Math.max(0, Math.min(1, doorOpen)) };
      }
      prevFloor = s.floor;
    }
    return { floor: prevFloor, doorOpen: 0 };
  }

  function createRenderer(canvas) {
    const ctx = canvas.getContext("2d");
    const camera = { yaw: -0.58, pitch: 0.28, zoom: 1.0, dragging: false };
    let viewW = 740;
    let viewH = 500;
    let lastX = 0;
    let lastY = 0;

    function syncCanvasSize() {
      const parent = canvas.parentElement;
      if (!parent) return;
      const rect = parent.getBoundingClientRect();
      if (rect.width < 10 || rect.height < 10) return;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      viewW = rect.width;
      viewH = rect.height;
      const targetW = Math.round(viewW * dpr);
      const targetH = Math.round(viewH * dpr);
      if (canvas.width !== targetW || canvas.height !== targetH) {
        canvas.width = targetW;
        canvas.height = targetH;
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    if (typeof ResizeObserver !== "undefined" && canvas.parentElement) {
      new ResizeObserver(syncCanvasSize).observe(canvas.parentElement);
    }
    syncCanvasSize();

    canvas.addEventListener("mousedown", (e) => {
      camera.dragging = true;
      lastX = e.clientX;
      lastY = e.clientY;
    });
    window.addEventListener("mouseup", () => {
      camera.dragging = false;
    });
    window.addEventListener("mousemove", (e) => {
      if (!camera.dragging) return;
      camera.yaw += (e.clientX - lastX) * 0.008;
      camera.pitch = Math.max(-0.6, Math.min(1.1, camera.pitch + (e.clientY - lastY) * 0.008));
      lastX = e.clientX;
      lastY = e.clientY;
    });
    canvas.addEventListener("wheel", (e) => {
      e.preventDefault();
      camera.zoom = Math.max(0.5, Math.min(2.0, camera.zoom - e.deltaY * 0.0008));
    }, { passive: false });

    function resetCamera() {
      camera.yaw = -0.58;
      camera.pitch = 0.28;
      camera.zoom = 1.0;
    }

    function render(config, runs, simTime) {
      syncCanvasSize();
      ctx.clearRect(0, 0, viewW, viewH);
      if (!config || !config.building) return { totalWaiting: 0 };

      const buildingFloors = expandFloors(config.building.floors);
      const minF = buildingFloors[0];
      const maxF = buildingFloors[buildingFloors.length - 1];
      const span = Math.max(1, maxF - minF);
      const lobbyFloor = (config.building.metadata && config.building.metadata.lobby_floor !== undefined)
        ? config.building.metadata.lobby_floor
        : 0;
      const elevators = config.building.elevators || [];
      const activeRuns = runs && runs.length ? runs : [{ key: "none", display_name: "Ready", events: [] }];

      const elevCount = elevators.length;
      const shaftSpacing = 44;
      const bWidth = Math.max(120, elevCount * shaftSpacing + 44);
      const bHeight = Math.min(340, Math.max(230, viewH * 0.62));
      const bDepth = 110;
      const yBottom = -bHeight / 2;
      const step = span > 18 ? 2 : 1;
      const carH = 18;
      const usableH = bHeight - Math.max(carH + 10, bHeight / (span + 1.5));
      const floorToY = (f) => yBottom + ((f - minF) / span) * usableH;
      const floorsToDrawSet = new Set([minF, maxF]);
      if (lobbyFloor >= minF && lobbyFloor <= maxF) floorsToDrawSet.add(lobbyFloor);
      for (let f = minF; f <= maxF; f += step) floorsToDrawSet.add(f);
      const floorsToDraw = Array.from(floorsToDrawSet).sort((a, b) => a - b);
      const buildingGap = 64;
      const totalSpanW = activeRuns.length * bWidth + (activeRuns.length - 1) * buildingGap;
      const fitScale = Math.min(1.08, (viewW * 0.84) / Math.max(220, totalSpanW + 80));

      function project(x, y, z) {
        const cy = Math.cos(camera.yaw), sy = Math.sin(camera.yaw);
        const cp = Math.cos(camera.pitch), sp = Math.sin(camera.pitch);
        const x1 = x * cy - z * sy;
        const z1 = x * sy + z * cy;
        const y2 = y * cp - z1 * sp;
        const z2 = y * sp + z1 * cp;
        const fov = 680 * camera.zoom * fitScale;
        const dist = 560;
        const scale = fov / (dist + z2);
        return { sx: viewW / 2 + x1 * scale, sy: viewH / 2 - y2 * scale - 8, z: z2 };
      }

      function drawPoly(pts, fill, stroke, lw = 1) {
        ctx.beginPath();
        ctx.moveTo(pts[0].sx, pts[0].sy);
        for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i].sx, pts[i].sy);
        ctx.closePath();
        if (fill) { ctx.fillStyle = fill; ctx.fill(); }
        if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw; ctx.stroke(); }
      }

      function drawBox(cx, cy, cz, w, h, d, faceFill, edgeStroke, lw = 1) {
        const hw = w / 2, hh = h / 2, hd = d / 2;
        const v = [
          project(cx - hw, cy - hh, cz - hd), project(cx + hw, cy - hh, cz - hd),
          project(cx + hw, cy + hh, cz - hd), project(cx - hw, cy + hh, cz - hd),
          project(cx - hw, cy - hh, cz + hd), project(cx + hw, cy - hh, cz + hd),
          project(cx + hw, cy + hh, cz + hd), project(cx - hw, cy + hh, cz + hd),
        ];
        const faces = [
          [v[0], v[1], v[2], v[3]], [v[4], v[5], v[6], v[7]],
          [v[0], v[1], v[5], v[4]], [v[2], v[3], v[7], v[6]],
          [v[0], v[3], v[7], v[4]], [v[1], v[2], v[6], v[5]],
        ];
        faces.sort((a, b) =>
          (b[0].z + b[1].z + b[2].z + b[3].z) - (a[0].z + a[1].z + a[2].z + a[3].z)
        );
        for (const f of faces) drawPoly(f, faceFill, edgeStroke, lw);
        return project(cx, cy, cz);
      }

      function drawSlidingDoors(cx, cy, cz, w, h, d, openRatio, color) {
        const hw = w / 2, hh = h / 2, zFront = cz + d / 2 + 0.5;
        const panelW = hw * (1 - openRatio * 0.85);
        if (panelW <= 0.5) return;
        drawPoly(
          [
            project(cx - hw, cy - hh, zFront),
            project(cx - hw + panelW, cy - hh, zFront),
            project(cx - hw + panelW, cy + hh, zFront),
            project(cx - hw, cy + hh, zFront),
          ],
          color + "ee",
          "#e2e8f0",
          1.0
        );
        drawPoly(
          [
            project(cx + hw - panelW, cy - hh, zFront),
            project(cx + hw, cy - hh, zFront),
            project(cx + hw, cy + hh, zFront),
            project(cx + hw - panelW, cy + hh, zFront),
          ],
          color + "ee",
          "#e2e8f0",
          1.0
        );
      }

      function drawStickFigure(x, y, z, color, walkPhase = 0) {
        const stride = Math.sin(walkPhase) * 2.5;
        const head = project(x, y + 11, z);
        const neck = project(x, y + 8.5, z);
        const hip = project(x, y + 4, z);
        const lHand = project(x - 3, y + 6.5, z + stride * 0.5);
        const rHand = project(x + 3, y + 6.5, z - stride * 0.5);
        const lFoot = project(x - 2, y, z - stride);
        const rFoot = project(x + 2, y, z + stride);

        ctx.strokeStyle = color;
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.moveTo(neck.sx, neck.sy); ctx.lineTo(hip.sx, hip.sy);
        ctx.moveTo(neck.sx, neck.sy); ctx.lineTo(lHand.sx, lHand.sy);
        ctx.moveTo(neck.sx, neck.sy); ctx.lineTo(rHand.sx, rHand.sy);
        ctx.moveTo(hip.sx, hip.sy); ctx.lineTo(lFoot.sx, lFoot.sy);
        ctx.moveTo(hip.sx, hip.sy); ctx.lineTo(rFoot.sx, rFoot.sy);
        ctx.stroke();

        ctx.beginPath();
        ctx.arc(head.sx, head.sy, 2.6, 0, Math.PI * 2);
        ctx.fillStyle = color;
        ctx.fill();
      }

      function drawThoughtBubble(x, y, z, label, borderColor) {
        const anchor = project(x, y + 18, z);
        const bx = anchor.sx, by = anchor.sy - 8;
        ctx.fillStyle = "#f8fafc";
        ctx.beginPath(); ctx.arc(bx, by + 11, 1.5, 0, Math.PI * 2); ctx.fill();
        ctx.beginPath(); ctx.arc(bx + 1, by + 7, 2.2, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = "rgba(15, 23, 42, 0.92)";
        ctx.strokeStyle = borderColor;
        ctx.lineWidth = 1.3;
        ctx.beginPath();
        ctx.roundRect(bx - 13, by - 9, 26, 14, 6);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = borderColor;
        ctx.font = "bold 9px sans-serif";
        ctx.fillText(label, bx - 7, by + 1);
      }

      const elevColorById = {};
      elevators.forEach((e, i) => { elevColorById[e.id] = COLORS[i % COLORS.length]; });

      let totalWaiting = 0;

      activeRuns.forEach((run, runIdx) => {
        const bx = -totalSpanW / 2 + bWidth / 2 + runIdx * (bWidth + buildingGap);
        const events = run.events || [];
        const finishT = events.length ? events[events.length - 1].time_s : 0;

        const topLbl = project(bx, bHeight / 2 + 24, 0);
        ctx.fillStyle = "#f8fafc";
        ctx.font = "bold 12px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(run.display_name || run.key, topLbl.sx, topLbl.sy);
        if (events.length && simTime >= finishT) {
          ctx.fillStyle = "#34d399";
          ctx.font = "bold 10px monospace";
          ctx.fillText("Done in " + finishT.toFixed(1) + "s", topLbl.sx, topLbl.sy + 14);
        }
        ctx.textAlign = "start";

        for (const f of floorsToDraw) {
          const y = floorToY(f);
          const isLobby = f === lobbyFloor;
          drawPoly(
            [
              project(bx - bWidth / 2, y, -bDepth / 2),
              project(bx + bWidth / 2, y, -bDepth / 2),
              project(bx + bWidth / 2, y, bDepth / 2),
              project(bx - bWidth / 2, y, bDepth / 2),
            ],
            isLobby ? "rgba(56, 189, 248, 0.14)" : "rgba(148, 163, 184, 0.04)",
            isLobby ? "rgba(56, 189, 248, 0.5)" : "rgba(148, 163, 184, 0.16)",
            isLobby ? 1.5 : 0.8
          );
          const lbl = project(bx - bWidth / 2 - 18, y, 0);
          ctx.fillStyle = isLobby ? "#38bdf8" : "#64748b";
          ctx.font = "10px monospace";
          ctx.fillText("F" + f, lbl.sx - 8, lbl.sy + 3);
        }

        const cars = elevators.map((elev, i) => {
          const x = bx + (i - (elevCount - 1) / 2) * shaftSpacing;
          const motion = elevatorMotionState(elev, simTime, events);
          const y = floorToY(motion.floor);
          const served = expandFloors(elev.floors);
          const isExpress = served.length < buildingFloors.length;
          return { elev, i, x, y, motion, served, isExpress, z: project(x, y, 0).z };
        });
        cars.sort((a, b) => b.z - a.z);

        const byReq = {};
        for (const ev of events) {
          if (!byReq[ev.request_id]) byReq[ev.request_id] = {};
          byReq[ev.request_id][ev.event] = ev;
        }

        const onboardCount = {};
        for (const rid of Object.keys(byReq)) {
          const r = byReq[rid];
          if (r.PICKUP && r.DROPOFF && simTime >= r.PICKUP.time_s && simTime < r.DROPOFF.time_s) {
            const eid = r.ASSIGN.elevator_id;
            onboardCount[eid] = (onboardCount[eid] || 0) + 1;
          }
        }

        const elevXById = {};
        for (const c of cars) {
          elevXById[c.elev.id] = c.x;
          const color = elevColorById[c.elev.id];
          drawBox(c.x, 0, 0, 26, bHeight, 26, "rgba(148, 163, 184, 0.04)", "rgba(148, 163, 184, 0.22)", 0.8);

          if (c.isExpress) {
            for (const sf of c.served) {
              const sy = floorToY(sf);
              const dot = project(c.x - 13, sy, 13);
              ctx.fillStyle = color;
              ctx.fillRect(dot.sx - 1.5, dot.sy - 1.5, 3, 3);
            }
          }

          const carCenterY = c.y + carH / 2;
          const p = drawBox(c.x, carCenterY, 0, 20, carH, 20, color + "55", "#ffffff", 1.0);
          drawSlidingDoors(c.x, carCenterY, 0, 20, carH, 20, c.motion.doorOpen, color);
          const cnt = onboardCount[c.elev.id] || 0;
          ctx.fillStyle = "#f8fafc";
          ctx.font = "bold 9px sans-serif";
          ctx.fillText(c.elev.id + (c.isExpress ? "*" : "") + " (" + cnt + ")", p.sx - 15, p.sy - 11);
        }

        const floorWaitIdx = {};
        for (const rid of Object.keys(byReq)) {
          const r = byReq[rid];
          if (!r.ASSIGN) continue;
          const eid = r.ASSIGN.elevator_id;
          const ex = elevXById[eid] ?? bx;
          const eColor = elevColorById[eid] ?? "#fbbf24";
          const enterDur = 0.8, exitDur = 0.9;

          if (!r.PICKUP || !r.DROPOFF) {
            if (simTime >= r.ASSIGN.time_s && simTime < r.ASSIGN.time_s + 2.5) {
              const y = floorToY(r.ASSIGN.floor);
              drawStickFigure(ex + 10, y, 26, "#f87171", 0);
              drawThoughtBubble(ex + 10, y, 26, "!", "#f87171");
            }
            continue;
          }

          if (simTime >= r.ASSIGN.time_s && simTime < r.PICKUP.time_s) {
            if (runIdx === 0) totalWaiting++;
            const fl = r.ASSIGN.floor;
            const waitKey = fl + ":" + eid;
            const slot = floorWaitIdx[waitKey] || 0;
            floorWaitIdx[waitKey] = slot + 1;
            const y = floorToY(fl);
            const px = ex + ((slot % 3) - 1) * 9;
            const pz = 26 + Math.floor(slot / 3) * 10;
            drawStickFigure(px, y, pz, "#fbbf24", 0);
            drawThoughtBubble(px, y, pz, eid, eColor);
          } else if (simTime >= r.PICKUP.time_s && simTime < r.PICKUP.time_s + enterDur) {
            const alpha = (simTime - r.PICKUP.time_s) / enterDur;
            const y = floorToY(r.PICKUP.floor);
            drawStickFigure(ex, y, 26 * (1 - alpha), "#34d399", simTime * 14);
          } else if (simTime >= r.PICKUP.time_s + enterDur && simTime < r.DROPOFF.time_s) {
            const elevObj = elevators.find((e) => e.id === eid);
            if (elevObj) {
              const curF = elevatorMotionState(elevObj, simTime, events).floor;
              const y = floorToY(curF);
              drawStickFigure(ex, y, 0, "#ffffff", 0);
            }
          } else if (simTime >= r.DROPOFF.time_s && simTime < r.DROPOFF.time_s + exitDur) {
            const alpha = (simTime - r.DROPOFF.time_s) / exitDur;
            const y = floorToY(r.DROPOFF.floor);
            drawStickFigure(ex, y, 30 * alpha, "#a78bfa", simTime * 14);
          }
        }

        drawBox(bx, 0, 0, bWidth, bHeight, bDepth, "rgba(56, 189, 248, 0.06)", "rgba(125, 211, 252, 0.55)", 1.4);
      });

      return { totalWaiting, minF, maxF, elevCount, elevColorById };
    }

    return { camera, resetCamera, render };
  }

  global.ElevatorRenderer3D = {
    COLORS,
    expandFloors,
    buildElevatorStops,
    elevatorMotionState,
    createRenderer,
  };
})(window);

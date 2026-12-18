"use strict";

const $ = (id) => document.getElementById(id);
const pages = {
  overview: "CR MINER",
  compute: "CR Compute",
  wallet: "CR Wallet",
  receipts: "Receipts",
  explorer: "CR Explorer",
  network: "CR Node",
  analytics: "Telemetry",
  logs: "Logs",
};
let pending = false;
$("start").onclick = () => control("start");
$("stop").onclick = () => control("stop");

function showPage(id) {
  const target = id === "analytics" ? "overview" : id;
  for (const pane of document.querySelectorAll(".page"))
    pane.classList.toggle("hidden", pane.id !== target);
  for (const button of $("nav").children) {
    const active = button.dataset.page === target;
    button.classList.toggle("active", active);
    if (active) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  $("title").textContent = target === "overview" ? "Mining dashboard" : pages[target];
  if (target === "overview") resizeCharts();
  if (id === "analytics") {
    $("telemetry").focus();
    $("telemetry").scrollIntoView({ block: "center" });
  }
}
for (const [id, label] of Object.entries(pages)) {
  const button = document.createElement("button");
  button.dataset.page = id;
  button.textContent = label;
  button.onclick = () => {
    if (id === "compute" || id === "receipts") {
      location.href = id === "compute" ? "compute.html" : "compute.html#receipts";
      return;
    }
    showPage(id);
  };
  $("nav").append(button);
}
function resizeCharts() {
  const history = lastHistory;
  if (!history.length) return;
  const peak = Math.max(...history.map((point) => point.rate));
  chart("rate", history, ["rate"], Math.max(4, 4 * Math.ceil((peak * 1.1) / 4)));
  chart("cpu", history, ["cpu", "memory"], 100);
}
let lastHistory = [];
showPage("overview");
window.addEventListener("resize", resizeCharts);

function health(v) {
  return v >= 85 ? "#ef4444" : v >= 70 ? "#f97316" : v >= 40 ? "#eab308" : "#22c55e";
}
function chart(id, h, keys, max) {
  let c = $(id);
  if (!c.clientWidth) return;
  let w = c.clientWidth,
    ht = 220;
  c.width = w * devicePixelRatio;
  c.height = ht * devicePixelRatio;
  let g = c.getContext("2d");
  g.scale(devicePixelRatio, devicePixelRatio);
  g.font = "10px monospace";
  for (let i = 0; i < 5; i++) {
    let y = 10 + i * 45;
    g.strokeStyle = "#293547";
    g.beginPath();
    g.moveTo(45, y);
    g.lineTo(w, y);
    g.stroke();
    g.fillStyle = "#8998af";
    g.fillText(Math.round(max * (1 - i / 4)), 0, y + 4);
  }
  keys.forEach((k, j) => {
    g.strokeStyle = ["#ff5000", "#56c6a0"][j];
    g.beginPath();
    h.forEach((v, i) => {
      let x = 45 + (i * (w - 50)) / Math.max(1, h.length - 1),
        y = 190 - (v[k] / max) * 180;
      i ? g.lineTo(x, y) : g.moveTo(x, y);
    });
    g.stroke();
    if (j === 0 && keys.length === 1 && h.length > 1) {
      g.lineTo(w - 5, 190);
      g.lineTo(45, 190);
      g.closePath();
      g.fillStyle = "#ff500018";
      g.fill();
    }
  });
  g.fillStyle = "#8998af";
  g.fillText(h[0]?.time || "", 45, 210);
  g.fillText(h.at(-1)?.time || "", w - 60, 210);
}
async function control(action) {
  if (pending) return;
  pending = true;
  $("start").disabled = true;
  $("stop").disabled = true;
  $("controlmsg").textContent = "Sending command…";
  try {
    let r = await fetch("/api/control", {
      method: "POST",
      signal: AbortSignal.timeout(5000),
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        action,
        workers: +$("workers").value,
        duty: +$("duty").value,
      }),
    });
    let d = await r.json();
    if (!r.ok || d.error) throw Error(d.error || "Command failed");
    $("controlmsg").textContent = "Command accepted. Waiting for the engine.";
  } catch (e) {
    $("controlmsg").textContent = e.message;
  } finally {
    pending = false;
  }
}
async function update() {
  try {
    let r = await fetch("/api/status", {
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    if (!r.ok) throw Error("Offline");
    let s = await r.json(),
      h = s.history,
      last = h.at(-1) || { cpu: 0, memory: 0, cores: [] };
    $("state").textContent = s.stopping
      ? "STOPPING"
      : s.running
        ? "● MINING ACTIVE"
        : "● NODE IDLE";
    $("state").className = s.running ? "green" : "amber";
    $("nodeStatus").textContent = s.valid ? "Verified" : "Invalid";
    $("nodeHeight").textContent = s.height;
    $("nodePeers").textContent = s.peers;
    $("gauge").style.setProperty("--health", health(last.cpu));
    $("ramValue").textContent = h.length ? last.memory.toFixed(1) + "%" : "—";
    $("ramBar").style.width = last.memory + "%";
    $("ramBar").style.setProperty("--health", health(last.memory));
    $("temp").textContent = Number.isFinite(s.temperature) ? s.temperature.toFixed(1) + " °C" : "—";
    $("temp").style.color = Number.isFinite(s.temperature)
      ? s.temperature >= 90
        ? "#ef4444"
        : s.temperature >= 80
          ? "#f97316"
          : s.temperature >= 65
            ? "#eab308"
            : "#22c55e"
      : "";
    $("tempSource").textContent = s.temperature_source || "Sensor unavailable";
    $("gauge").style.setProperty("--pct", (h.length ? last.cpu : 0) + "%");
    $("gaugeValue").textContent = h.length ? last.cpu.toFixed(0) + "%" : "—";
    $("mineRate").textContent = ((s.running ? s.rate : 0) / 1000).toFixed(2) + " kH/s";
    $("mineBlocks").textContent = s.height;
    $("mineReward").textContent = s.balance + " points";
    $("chainStatus").textContent = s.valid ? "Local chain verified" : "Local chain invalid";
    $("peerCount").textContent = s.peers + " peers";
    if (
      !pending &&
      ($("controlmsg").textContent.startsWith("Command accepted") ||
        $("controlmsg").textContent === "Stopping workers…")
    )
      $("controlmsg").textContent = s.stopping ? "Stopping workers…" : "";
    $("start").disabled = pending || s.running || s.stopping;
    $("stop").disabled = pending || !s.running || s.stopping;
    $("workers").disabled = s.running || s.stopping || pending;
    $("duty").disabled = s.running || s.stopping || pending;
    $("liveMetrics").innerHTML = [
      ["HASH RATE", ((s.running ? s.rate : 0) / 1000).toFixed(2) + " kH/s"],
      ["BLOCK HEIGHT", s.height],
      ["MINING REWARDS", s.balance + " points"],
      ["SYSTEM CPU", h.length ? last.cpu.toFixed(1) + "%" : "—"],
    ]
      .map(([k, v]) => `<div class="panel"><h3>${k}</h3><div class="value">${v}</div></div>`)
      .join("");
    if (h.length)
      $("liveMetrics").lastElementChild.querySelector(".value").style.color = health(last.cpu);
    if ($("cores").children.length !== last.cores.length * 2) {
      $("cores").innerHTML = last.cores
        .map((v, i) => `<small></small><div class="bar"><i></i></div>`)
        .join("");
    }
    last.cores.forEach((v, i) => {
      $("cores").children[i * 2].textContent = `CORE ${i + 1} / ${v.toFixed(0)}%`;
      $("cores").children[i * 2 + 1].firstChild.style.width = v + "%";
      $("cores").children[i * 2 + 1].firstChild.style.setProperty("--health", health(v));
    });
    $("proof").textContent = `Difficulty: ${s.difficulty} leading zeros`;
    for (let text of [
      `Expected hashes: ${s.expected.toLocaleString()}`,
      `Mean block time: ${s.running && s.rate > 0 ? (s.expected / s.rate / 60).toFixed(1) + " min" : "Unavailable"}`,
      `Reported hashes: ${s.hashes.toLocaleString()}`,
      `Workers: ${s.workers} / duty ${(s.duty * 100).toFixed(0)}%`,
      `Chain: ${s.valid ? "Verified" : "Invalid"}`,
      `RAM: ${last.memory}%`,
    ]) {
      let p = document.createElement("p");
      p.textContent = text;
      $("proof").append(p);
    }
    lastHistory = h;
    resizeCharts();
    $("blocks").innerHTML = "";
    for (let b of s.blocks) {
      let tr = document.createElement("tr");
      for (let v of [b.index, b.hash, b.nonce, b.reward]) {
        let td = document.createElement("td");
        td.textContent = v;
        tr.append(td);
      }
      $("blocks").append(tr);
    }
    $("recentRows").replaceChildren();
    for (const b of s.blocks.slice(0, 5)) {
      const tr = document.createElement("tr");
      for (const v of [b.index, b.hash, b.reward + " points"]) {
        const td = document.createElement("td");
        td.textContent = v;
        td.title = String(v);
        tr.append(td);
      }
      $("recentRows").append(tr);
    }
    $("recentEvents").textContent =
      s.logs
        .slice(-5)
        .map((x) => x.time + "  " + x.message)
        .join("\n") || "No engine events yet";
    $("balance").textContent = s.balance + " points";
    $("events").textContent = !s.logs.length
      ? "No engine events yet"
      : s.logs.map((x) => x.time + "  " + x.message).join("\n");
  } catch (e) {
    $("state").textContent = "DISCONNECTED · DATA STALE";
    $("state").className = "amber";
    $("nodeStatus").textContent = "Disconnected";
    $("chainStatus").textContent = "Connection lost · data stale";
    $("start").disabled = true;
    $("stop").disabled = true;
  } finally {
    setTimeout(update, 1000);
  }
}
update();

// Decorative globe: orthographic projection of a stylized geographic mesh.
(() => {
  const c = document.getElementById("earth"),
    g = c.getContext("2d"),
    r = 194,
    mid = 200;
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const shapes = [
    [
      [-168, 65],
      [-140, 70],
      [-100, 72],
      [-55, 50],
      [-80, 25],
      [-100, 15],
      [-120, 35],
      [-150, 55],
    ],
    [
      [-82, 12],
      [-50, 8],
      [-35, -10],
      [-55, -55],
      [-72, -40],
    ],
    [
      [-18, 35],
      [10, 37],
      [45, 12],
      [35, -35],
      [15, -35],
      [-5, 0],
    ],
    [
      [-10, 38],
      [5, 60],
      [45, 72],
      [100, 75],
      [165, 60],
      [145, 35],
      [105, 5],
      [80, 10],
      [60, 30],
      [35, 35],
    ],
    [
      [112, -12],
      [153, -15],
      [150, -40],
      [115, -35],
    ],
    [
      [-55, 60],
      [-20, 75],
      [-40, 83],
      [-65, 75],
    ],
  ];
  function inside(x, y, p) {
    let b = false;
    for (let i = 0, j = p.length - 1; i < p.length; j = i++) {
      let a = p[i],
        z = p[j];
      if (a[1] > y != z[1] > y && x < ((z[0] - a[0]) * (y - a[1])) / (z[1] - a[1]) + a[0]) b = !b;
    }
    return b;
  }
  const pts = [];
  for (let lat = -78; lat <= 82; lat += 2.5)
    for (let lon = -180; lon < 180; lon += 2.5)
      if (shapes.some((p) => inside(lon, lat, p)))
        pts.push([(lon * Math.PI) / 180, (lat * Math.PI) / 180]);
  let last = 0;
  function draw(t) {
    if (document.hidden) {
      requestAnimationFrame(draw);
      return;
    }
    if (t - last < 40 && !reduced.matches) {
      requestAnimationFrame(draw);
      return;
    }
    last = t;
    g.clearRect(0, 0, 400, 400);
    let a = reduced.matches ? 0 : t * 0.00012;
    function project(lon, lat) {
      let x = Math.cos(lat) * Math.sin(lon + a),
        y = Math.sin(lat),
        z = Math.cos(lat) * Math.cos(lon + a);
      return [mid + r * x, mid - r * (y * 0.97 - z * 0.24), z * 0.97 + y * 0.24];
    }
    for (let [lon, lat] of pts) {
      let [x, y, z] = project(lon, lat);
      if (z > 0) {
        g.fillStyle = "rgba(73,178,247," + (0.18 + 0.7 * z) + ")";
        g.fillRect(x, y, 1.8, 1.8);
      }
    }
    g.strokeStyle = "#63bfff22";
    for (let lat = -60; lat <= 60; lat += 30) {
      g.beginPath();
      let pen = false;
      for (let lon = -180; lon <= 180; lon += 3) {
        let [x, y, z] = project((lon * Math.PI) / 180, (lat * Math.PI) / 180);
        if (z > 0) {
          pen ? g.lineTo(x, y) : g.moveTo(x, y);
          pen = true;
        } else pen = false;
      }
      g.stroke();
    }
    if (!reduced.matches) requestAnimationFrame(draw);
  }
  requestAnimationFrame(draw);
})();

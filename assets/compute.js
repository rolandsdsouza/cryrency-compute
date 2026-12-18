"use strict";

const byId = (id) => document.getElementById(id);
const local =
  location.pathname === "/compute.html" &&
  ["127.0.0.1", "localhost"].includes(location.hostname) &&
  location.port === "8765";
const operations = { "sobel-gray-v1": "Sobel edges", "invert-gray-v1": "Inverted" };
let job,
  loading = 0;

function draw(canvas, width, height, pixels) {
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d");
  const image = ctx.createImageData(width, height);
  pixels.forEach((v, i) => {
    image.data.fill(v, i * 4, i * 4 + 3);
    image.data[i * 4 + 3] = 255;
  });
  ctx.putImageData(image, 0, 0);
}

function transform({ type, width: w, height: h, pixels: p }) {
  if (type === "invert-gray-v1") return p.map((v) => 255 - v);
  const out = new Uint8Array(w * h);
  for (let y = 1; y < h - 1; ++y) {
    for (let x = 1; x < w - 1; ++x) {
      const i = y * w + x,
        a = i - w,
        b = i + w;
      const gx = p[a + 1] - p[a - 1] + 2 * (p[i + 1] - p[i - 1]) + p[b + 1] - p[b - 1];
      const gy = p[b - 1] - p[a - 1] + 2 * (p[b] - p[a]) + p[b + 1] - p[a + 1];
      out[i] = Math.min(255, Math.abs(gx) + Math.abs(gy));
    }
  }
  return out;
}

function preview() {
  job.type = byId("algorithm").value;
  const { width, height, pixels } = job;
  draw(byId("source"), width, height, pixels);
  draw(byId("output"), width, height, transform(job));
  byId("dimensions").textContent = width + " × " + height + " px";
  byId("method").textContent = operations[job.type];
  byId("image-error").textContent = "";
}

function sample() {
  ++loading;
  // Quantized relief gives the edge detector real, repeatable contours.
  const width = 464,
    height = 320,
    pixels = [];
  for (let row = 0; row < height; ++row) {
    for (let col = 0; col < width; ++col) {
      const x = col / width,
        y = row / height;
      const ridge = (cx, cy, r) => Math.exp(-((x - cx) ** 2 + (y - cy) ** 2) / r);
      const z =
        0.75 * ridge(0.28, 0.66, 0.05) +
        0.96 * ridge(0.74, 0.25, 0.065) +
        0.46 * ridge(0.91, 0.86, 0.04) +
        0.06 * Math.sin(14 * x + 7 * y + 2 * Math.cos(10 * y)) +
        0.08 * Math.cos(12 * y - 6 * x) +
        0.025 * Math.cos(24 * x + 17 * y);
      pixels.push(22 + 14 * Math.floor(Math.min(1, Math.max(0, z)) * 16));
    }
  }
  job = { width, height, pixels };
  byId("origin").textContent = "Sample";
  preview();
}

async function loadImage(file) {
  if (!file) return;
  const version = ++loading;
  let image;
  try {
    if (!["image/png", "image/jpeg"].includes(file.type) || file.size > 4000000) throw Error();
    image = await createImageBitmap(file);
    if (version !== loading) return;
    const scale = Math.min(1, 512 / Math.max(image.width, image.height));
    const width = Math.max(1, Math.round(scale * image.width));
    const height = Math.max(1, Math.round(scale * image.height));
    const buffer = document.createElement("canvas");
    buffer.width = width;
    buffer.height = height;
    const ctx = buffer.getContext("2d");
    ctx.fillStyle = "white";
    ctx.fillRect(0, 0, width, height);
    ctx.drawImage(image, 0, 0, width, height);
    const rgba = ctx.getImageData(0, 0, width, height).data,
      pixels = [];
    for (let i = 0; i < rgba.length; i += 4) {
      pixels.push((77 * rgba[i] + 150 * rgba[i + 1] + 29 * rgba[i + 2] + 128) >> 8);
    }
    job = { width, height, pixels };
    byId("origin").textContent = "Grayscale";
    preview();
  } catch {
    if (version === loading)
      byId("image-error").textContent =
        "Choose a valid PNG or JPEG up to 4 MB. The previous image is still selected.";
  } finally {
    image?.close();
  }
}

function download() {
  const url = URL.createObjectURL(new Blob([JSON.stringify(job)], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "cr-job.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
  byId("instructions").open = true;
}

function textElement(tag, value) {
  const element = document.createElement(tag);
  element.textContent = value;
  return element;
}

function renderReport(report) {
  const address = (v) => typeof v === "string" && /^0x[\da-f]{40}$/i.test(v);
  const hash = (v) => typeof v === "string" && /^0x[\da-f]{64}$/i.test(v);
  const completed = new Date(report.completed);
  if (
    report.chainId !== 31337 ||
    !Number.isFinite(completed.getTime()) ||
    !address(report.escrow) ||
    !address(report.token) ||
    !Array.isArray(report.verifiers) ||
    report.verifiers.length !== 2 ||
    !report.verifiers.every(address) ||
    new Set(report.verifiers.map((s) => s.toLowerCase())).size !== 2 ||
    !Array.isArray(report.jobs) ||
    ![1, 2].includes(report.jobs.length)
  )
    throw Error();
  const items = report.jobs.map((item) => {
    if (
      !Object.hasOwn(operations, item.task) ||
      !address(item.worker) ||
      ![item.inputDigest, item.resultDigest, item.settlement].every(hash) ||
      ![item.id, item.block].every((n) => Number.isSafeInteger(n) && n > 0) ||
      !Array.isArray(item.size) ||
      item.size.length !== 2 ||
      !item.size.every((n) => Number.isInteger(n) && n > 0 && n <= 512)
    )
      throw Error();
    const p = item.payouts;
    if (
      p.worker !== "90" ||
      p.verifierA !== "2.5" ||
      p.verifierB !== "2.5" ||
      p.treasury !== "4" ||
      p.founder !== "1"
    )
      throw Error();
    const row = document.createElement("details"),
      title = document.createElement("summary");
    row.className = "record";
    title.append(
      textElement("small", "#" + item.id),
      textElement("b", operations[item.task]),
      textElement("small", item.size.join(" × ") + " px"),
      textElement("strong", "Worker +" + p.worker + " test CR"),
    );
    row.append(
      title,
      textElement(
        "p",
        "Test CR paid · Verifiers " +
          p.verifierA +
          " + " +
          p.verifierB +
          " · Treasury " +
          p.treasury +
          " · Founder " +
          p.founder,
      ),
    );
    const fields = [
      ["Settlement at block " + item.block, item.settlement],
      ["Worker", item.worker],
      ["Input · Keccak-256", item.inputDigest],
      ["Output · SHA-256", item.resultDigest],
      ["Verifier A", report.verifiers[0]],
      ["Verifier B", report.verifiers[1]],
      ["Escrow", report.escrow],
      ["Test CR", report.token],
    ];
    for (const [label, value] of fields)
      row.append(textElement("p", label), textElement("code", value));
    return row;
  });
  byId("summary").textContent =
    "Anvil · " + completed.toLocaleString() + " · Saved local report, not independently verified";
  byId("records").replaceChildren(...items);
}

let requestId = 0;
async function receipts(file) {
  const id = ++requestId;
  byId("records").replaceChildren();
  byId("summary").textContent = "Reading receipt…";
  try {
    if (!file) {
      if (!local) throw Error();
      const response = await fetch("/api/compute/receipt", {
        cache: "no-store",
        signal: AbortSignal.timeout(5000),
      });
      if (id !== requestId) return;
      if (response.status === 404) {
        byId("summary").textContent =
          "No completed jobs yet. Run python local_cycle.py in the compute folder, then refresh.";
        return;
      }
      if (!response.ok) throw Error();
      file = await response.blob();
    }
    if (file.size > 16384) throw Error();
    const report = JSON.parse(await file.text());
    if (id === requestId) renderReport(report);
  } catch {
    if (id === requestId)
      byId("summary").textContent =
        "Could not read a local CR Compute receipt. Open a last-cycle.json file from a successful run.";
  }
}

byId("algorithm").onchange = preview;
byId("reset").onclick = sample;
byId("download").onclick = download;
byId("load").onclick = () => byId("file").click();
byId("file").onchange = (e) => {
  loadImage(e.target.files[0]);
  e.target.value = "";
};
byId("open").onclick = () => byId("receipt-file").click();
byId("receipt-file").onchange = (e) => {
  if (e.target.files[0]) receipts(e.target.files[0]);
  e.target.value = "";
};
byId("refresh").onclick = () => receipts();
sample();
if (local) {
  byId("miner").hidden = byId("refresh").hidden = false;
  receipts();
}

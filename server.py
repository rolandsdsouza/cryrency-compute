import hashlib
import json
import multiprocessing as mp
import os
import platform
import queue
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

import psutil
from flask import Flask, jsonify, request, send_from_directory


def temperature():
    try:
        sensors = getattr(psutil, "sensors_temperatures", lambda: {})()
        for key in ("coretemp", "k10temp", "cpu_thermal", "soc_thermal"):
            readings = [
                x.current
                for x in sensors.get(key, [])
                if x.current is not None and 0 < x.current < 130
            ]
            if readings:
                return max(readings), key
        if platform.system() == "Darwin" and shutil.which("osx-cpu-temp"):
            raw = subprocess.check_output(
                ["osx-cpu-temp"], text=True, timeout=2
            ).strip()
            m = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)\s*°?C", raw)
            if m and 0 < float(m[1]) < 130:
                return float(m[1]), "osx-cpu-temp"
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return None, None


ROOT = Path(__file__).resolve().parent
DIFFICULTY = 6
REWARD = 10
TARGET = "0" * DIFFICULTY
FILE = ROOT / "devnet-v04.json"


def digest(b):
    return hashlib.sha256(
        json.dumps(
            {k: v for k, v in b.items() if k != "hash"},
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()


def genesis():
    b = dict(
        index=0, timestamp=0, previous_hash="0", nonce=0, reward=0, miner="GENESIS"
    )
    b["hash"] = digest(b)
    return b


def valid(chain):
    return (
        bool(chain)
        and chain[0] == genesis()
        and all(
            b["index"] == i
            and b["previous_hash"] == chain[i - 1]["hash"]
            and b["reward"] == REWARD
            and b["hash"] == digest(b)
            and b["hash"].startswith(TARGET)
            for i, b in enumerate(chain)
            if i
        )
    )


def worker(base, offset, stride, duty, stop, out):
    b = dict(base)
    b["nonce"] = offset
    count = 0
    last = time.monotonic()
    while not stop.is_set():
        t = time.monotonic()
        for _ in range(1000):
            h = digest(b)
            count += 1
            if h.startswith(TARGET):
                out.put(("found", dict(b, hash=h), count))
                return
            b["nonce"] += stride
        stop.wait(max(0, (time.monotonic() - t) * (1 - duty) / duty))
        if time.monotonic() - last >= 0.5:
            out.put(("count", count))
            count = 0
            last = time.monotonic()
    out.put(("count", count))


class Miner:
    def __init__(self):
        self.chain = json.loads(FILE.read_text()) if FILE.exists() else [genesis()]
        if not valid(self.chain):
            raise ValueError("Invalid v0.4 chain")
        self.lock = threading.RLock()
        self.running = False
        self.stopping = False
        self.hashes = 0
        self.rate = 0
        self.logs = []
        self.history = []
        self.workers = 2
        self.duty = 0.35
        self.started = 0
        self.job = None
        self.temperature = None
        self.temperature_source = None

    def log(self, msg):
        self.logs = (self.logs + [{"time": time.strftime("%H:%M:%S"), "message": msg}])[
            -100:
        ]

    def start(self, n, duty):
        with self.lock:
            if self.running or self.stopping:
                return
            self.workers = n
            self.duty = duty
            self.running = True
            self.started = time.time()
            self.log("Mining started")
            threading.Thread(target=self.loop, daemon=True).start()

    def stop(self):
        with self.lock:
            if self.running:
                self.running = False
                self.stopping = True
            if self.job:
                self.job.set()

    def loop(self):
        ctx = mp.get_context("spawn")
        try:
            while self.running:
                with self.lock:
                    if not self.running:
                        break
                    base = dict(
                        index=len(self.chain),
                        timestamp=time.time_ns(),
                        previous_hash=self.chain[-1]["hash"],
                        reward=REWARD,
                        miner="CR-DEMO-MINER-001",
                    )
                    stop = ctx.Event()
                    self.job = stop
                out = ctx.Queue()
                procs = [
                    ctx.Process(
                        target=worker,
                        args=(base, i, self.workers, self.duty, stop, out),
                        daemon=True,
                    )
                    for i in range(self.workers)
                ]
                for p in procs:
                    p.start()
                found = None
                try:
                    while (
                        self.running and any(p.is_alive() for p in procs) and not found
                    ):
                        try:
                            m = out.get(timeout=0.2)
                        except queue.Empty:
                            continue
                        with self.lock:
                            self.hashes += m[-1]
                            if m[0] == "found":
                                found = m[1]
                finally:
                    stop.set()
                    for p in procs:
                        p.join(2)
                        if p.is_alive():
                            p.terminate()
                            p.join()
                    while True:
                        try:
                            m = out.get_nowait()
                        except queue.Empty:
                            break
                        with self.lock:
                            self.hashes += m[-1]
                            if m[0] == "found" and found is None:
                                found = m[1]
                    out.close()
                    out.join_thread()
                with self.lock:
                    if found and self.running and valid(self.chain + [found]):
                        self.chain.append(found)
                        tmp = FILE.with_suffix(".tmp")
                        tmp.write_text(json.dumps(self.chain))
                        tmp.replace(FILE)
                        self.log("Accepted block " + str(found["index"]))
        except Exception as e:
            with self.lock:
                self.log("Engine error: " + str(e))
        finally:
            with self.lock:
                self.running = False
                self.stopping = False
                self.job = None
                self.log("Mining stopped")

    def sample(self):
        old = 0
        t = time.monotonic()
        last_temp = 0
        while True:
            time.sleep(1)
            now = time.monotonic()
            cores = psutil.cpu_percent(percpu=True)
            mem = psutil.virtual_memory().percent
            if now - last_temp >= 5:
                temp, source = temperature()
                last_temp = now
                with self.lock:
                    self.temperature = temp
                    self.temperature_source = source
            with self.lock:
                self.rate = (self.hashes - old) / (now - t) if self.running else 0
                old = self.hashes
                t = now
                self.history = (
                    self.history
                    + [
                        dict(
                            time=time.strftime("%H:%M:%S"),
                            rate=round(self.rate),
                            cpu=sum(cores) / len(cores),
                            memory=mem,
                            cores=cores,
                            temperature=self.temperature,
                        )
                    ]
                )[-120:]


app = Flask(__name__, static_folder="assets")
miner = None
app.config.update(TRUSTED_HOSTS=["localhost", "127.0.0.1"], MAX_CONTENT_LENGTH=4096)
RECEIPT = ROOT / "compute" / ".local" / "last-cycle.json"


@app.after_request
def local_headers(response):
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/compute.html")
def compute_page():
    return send_from_directory(ROOT, "compute.html")


@app.get("/api/compute/receipt")
def compute_receipt():
    try:
        with RECEIPT.open("rb") as stream:
            raw = stream.read(16385)
        if len(raw) > 16384:
            raise ValueError
        report = json.loads(raw)
        if not isinstance(report, dict) or report.get("chainId") != 31337:
            raise ValueError
        return jsonify(report)
    except FileNotFoundError:
        return jsonify(error="No local receipt"), 404
    except (OSError, ValueError, RecursionError):
        return jsonify(error="Invalid local receipt"), 422


@app.get("/")
def index():
    return send_from_directory(ROOT, "index.html")


@app.get("/api/status")
def status():
    with miner.lock:
        return jsonify(
            running=miner.running,
            stopping=miner.stopping,
            rate=miner.rate,
            hashes=miner.hashes,
            height=len(miner.chain) - 1,
            balance=(len(miner.chain) - 1) * REWARD,
            difficulty=DIFFICULTY,
            expected=16**DIFFICULTY,
            workers=miner.workers,
            duty=miner.duty,
            history=miner.history,
            blocks=miner.chain[-30:][::-1],
            logs=miner.logs,
            valid=valid(miner.chain),
            peers=0,
            temperature=miner.temperature,
            temperature_source=miner.temperature_source,
            uptime=max(0, int(time.time() - miner.started)) if miner.running else 0,
        )


@app.post("/api/control")
def control():
    if request.headers.get("Origin") not in (
        None,
        "http://127.0.0.1:8765",
        "http://localhost:8765",
    ):
        return jsonify(error="Local requests only"), 403
    d = request.get_json()
    if not isinstance(d, dict):
        return jsonify(error="Expected JSON object"), 400
    if d.get("action") == "stop":
        miner.stop()
    elif d.get("action") == "start":
        n, duty = d.get("workers"), d.get("duty")
        if (
            type(n) is not int
            or type(duty) not in (int, float)
            or not 1 <= n <= min(8, os.cpu_count() or 1)
            or not 0.05 <= duty <= 0.75
        ):
            return jsonify(error="Invalid limits"), 400
        miner.start(n, duty)
    else:
        return jsonify(error="Unknown action"), 400
    return jsonify(ok=True)


if __name__ == "__main__":
    mp.freeze_support()
    miner = Miner()
    threading.Thread(target=miner.sample, daemon=True).start()
    app.run(host="127.0.0.1", port=8765, debug=False, use_reloader=False)

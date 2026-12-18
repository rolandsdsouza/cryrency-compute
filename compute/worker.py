"""Bounded, deterministic, integer-only grayscale tasks. No executable inputs."""

import hashlib
import json
import sys

MAX_INPUT = 2_000_000


def validate(job):
    if type(job) is not dict or job.keys() != {"type", "width", "height", "pixels"}:
        raise ValueError("invalid job fields")
    if job["type"] not in ("invert-gray-v1", "sobel-gray-v1"):
        raise ValueError("unsupported task")
    w, h, pixels = job["width"], job["height"], job["pixels"]
    if (
        type(w) is not int
        or type(h) is not int
        or not (1 <= w <= 512 and 1 <= h <= 512)
    ):
        raise ValueError("invalid dimensions")
    if (
        type(pixels) is not list
        or len(pixels) != w * h
        or any(type(p) is not int or not 0 <= p <= 255 for p in pixels)
    ):
        raise ValueError("invalid pixels")
    return w, h, pixels


def canonical(job):
    validate(job)
    return json.dumps(job, sort_keys=True, separators=(",", ":")).encode("ascii")


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


def decode(raw):
    if len(raw) > MAX_INPUT:
        raise ValueError("input too large")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    except RecursionError as exc:
        raise ValueError("excessive nesting") from exc


def _sobel(w, h, p):
    # Zero output border. Interior uses saturating L1 gradient magnitude.
    out = bytearray(w * h)
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            i = y * w + x
            a, b = i - w, i + w
            gx = p[a + 1] - p[a - 1] + 2 * (p[i + 1] - p[i - 1]) + p[b + 1] - p[b - 1]
            gy = p[b - 1] - p[a - 1] + 2 * (p[b] - p[a]) + p[b + 1] - p[a + 1]
            out[i] = min(255, abs(gx) + abs(gy))
    return bytes(out)


def execute(job):
    w, h, pixels = validate(job)
    if job["type"] == "invert-gray-v1":
        result = bytes(255 - p for p in pixels)
    else:
        result = _sobel(w, h, pixels)
    return {"pixels": list(result), "sha256": hashlib.sha256(result).hexdigest()}


if __name__ == "__main__":
    try:
        print(json.dumps(execute(decode(sys.stdin.buffer.read(MAX_INPUT + 1)))))
    except ValueError as error:
        raise SystemExit("Invalid input: " + str(error)) from None

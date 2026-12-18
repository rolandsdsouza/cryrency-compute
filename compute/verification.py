"""Reference implementation for recomputing worker output on a verifier."""

import hashlib

from worker import validate


def reference(job):
    width, height, pixels = validate(job)
    if job["type"] == "invert-gray-v1":
        return bytes(value ^ 255 for value in pixels)

    kernel = ((-1, 0, 1), (-2, 0, 2), (-1, 0, 1))
    output = bytearray(width * height)
    for row in range(1, height - 1):
        for col in range(1, width - 1):
            dx = dy = 0
            for i in range(3):
                for j in range(3):
                    value = pixels[(row + i - 1) * width + col + j - 1]
                    dx += value * kernel[i][j]
                    dy += value * kernel[j][i]
            output[row * width + col] = min(abs(dx) + abs(dy), 255)
    return bytes(output)


def verify(job, output):
    expected = reference(job)
    if output != expected:
        raise ValueError("incorrect output")
    return hashlib.sha256(expected).digest()

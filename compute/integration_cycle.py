"""Run explicitly after forge build. Uses real local transactions, never an external RPC."""

import json
import tempfile
import unittest
from pathlib import Path

from local_cycle import example_jobs, run, save_report


class CycleTests(unittest.TestCase):
    def test_two_workers_and_distinct_verifier_payments(self):
        report = run(example_jobs())
        self.assertEqual(len(set(report["verifiers"])), 2)
        self.assertEqual(len({j["worker"] for j in report["jobs"]}), 2)
        self.assertEqual([j["id"] for j in report["jobs"]], [1, 2])
        for job in report["jobs"]:
            self.assertEqual(
                job["payouts"],
                {
                    "worker": "90",
                    "verifierA": "2.5",
                    "verifierB": "2.5",
                    "treasury": "4",
                    "founder": "1",
                },
            )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "last-cycle.json"
            save_report(report, path)
            self.assertEqual(json.loads(path.read_text()), report)

    def test_single_job_delivers_image(self):
        job = {"type": "invert-gray-v1", "width": 2, "height": 1, "pixels": [0, 255]}
        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / "output.pgm"
            run([job], image)
            self.assertEqual(image.read_bytes(), b"P5\n2 1\n255\n\xff\x00")

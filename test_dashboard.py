import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import server
from scripts.build_site import build


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.client = server.app.test_client()
        self.miner = Mock()
        miner_patch = patch.object(server, "miner", self.miner)
        miner_patch.start()
        self.addCleanup(miner_patch.stop)

    def test_browsing_only_reads(self):
        for url in (
            "/",
            "/compute.html",
            "/assets/miner.css",
            "/assets/miner.js",
            "/assets/compute.css",
            "/assets/compute.js",
            "/assets/cr-logo.svg",
        ):
            with self.client.get(url) as response:
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(self.client.post("/api/compute/receipt").status_code, 405)
        self.assertEqual(
            self.client.get("/compute/.local/last-cycle.json").status_code, 404
        )
        self.miner.start.assert_not_called()

    def test_local_receipt_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / "receipt.json"
            with patch.object(server, "RECEIPT", receipt):
                self.assertEqual(
                    self.client.get("/api/compute/receipt").status_code, 404
                )
                for content in (b"x" * 16385, b'{"chainId":8453}', b"[]", b"no"):
                    receipt.write_bytes(content)
                    self.assertEqual(
                        self.client.get("/api/compute/receipt").status_code, 422
                    )
                receipt.write_text('{"chainId":31337,"jobs":[]}')
                response = self.client.get("/api/compute/receipt")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json["chainId"], 31337)
                self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_reject_foreign_hosts_origins_and_bad_limits(self):
        url = "/api/control"
        good = {"action": "start", "workers": 1, "duty": 0.1}
        self.assertEqual(
            self.client.post(
                url, json=good, headers={"Host": "bad.example"}
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                url, json=good, headers={"Origin": "https://bad.example"}
            ).status_code,
            403,
        )
        for body in (
            [],
            dict(good, workers=True),
            dict(good, workers=99),
            dict(good, workers=1.2),
            dict(good, duty=0.9),
            dict(good, duty=False),
            dict(good, duty=0),
            {},
        ):
            self.assertEqual(self.client.post(url, json=body).status_code, 400)
        self.assertEqual(
            self.client.post(url, json={"extra": "x" * 5000}).status_code, 413
        )
        self.miner.start.assert_not_called()
        self.assertEqual(self.client.post(url, json=good).status_code, 200)
        self.miner.start.assert_called_once_with(1, 0.1)
        self.assertEqual(
            self.client.post(url, json={"action": "stop"}).status_code, 200
        )
        self.miner.stop.assert_called_once()

    def test_static_bundle_allowlist(self):
        with tempfile.TemporaryDirectory() as directory:
            site = build(Path(directory))
            self.assertEqual(
                {str(p.relative_to(site)) for p in site.rglob("*") if p.is_file()},
                {
                    "index.html",
                    "assets/cr-logo.svg",
                    "assets/compute.js",
                    "assets/compute.css",
                },
            )

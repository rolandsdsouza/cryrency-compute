import hashlib
import random
import socket
import struct
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from eth_account import Account
from web3 import Web3

import check_sepolia
from demo_cycle import AMOUNT, ESCROW, FOUNDER, WORKER, funded_job
from local_chain import PRICE, connect, require_local
from peers import funded, read_frame, receipt, sign, write_frame
from verification import verify
from worker import MAX_INPUT, canonical, decode, execute

JOB = {"type": "sobel-gray-v1", "width": 3, "height": 3, "pixels": list(range(9))}


class TaskTests(unittest.TestCase):
    def test_known_sobel_vector(self):
        expected = bytes([0, 0, 0, 0, 32, 0, 0, 0, 0])
        output = execute(JOB)
        self.assertEqual(bytes(output["pixels"]), expected)
        self.assertEqual(verify(JOB, expected).hex(), output["sha256"])
        self.assertEqual(hashlib.sha256(expected).hexdigest(), output["sha256"])

    def test_reference_agrees_on_boundaries_and_random_images(self):
        generator = random.Random(7)
        for w, h in [(1, 3), (3, 2), (4, 7), (51, 33), (512, 512)]:
            job = dict(JOB, width=w, height=h, pixels=list(generator.randbytes(w * h)))
            output = execute(job)
            self.assertEqual(
                verify(job, bytes(output["pixels"])).hex(), output["sha256"]
            )

    def test_canonical_bytes_and_mismatched_output(self):
        self.assertEqual(canonical(JOB), canonical(dict(reversed(list(JOB.items())))))
        self.assertNotEqual(canonical(JOB), canonical(dict(JOB, type="invert-gray-v1")))
        for wrong in (b"", bytes(9), bytes(10)):
            with self.assertRaises(ValueError):
                verify(JOB, wrong)

    def test_invalid_job_rejected_before_hash(self):
        for change in (
            {"width": True},
            {"height": -1},
            {"width": 513},
            {"command": "x"},
            {"pixels": [True] * 9},
            {"pixels": [0.0] * 9},
            {"pixels": [1] * 8},
            {"pixels": [-1] * 9},
            {"type": "unknown"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                canonical(dict(JOB, **change))

    def test_bad_input_frames(self):
        for raw in (
            b'{"type":"x","type":"y"}',
            b"\xff",
            b"[" * 3000,
            b"0" * (MAX_INPUT + 1),
        ):
            with self.assertRaises(ValueError):
                decode(raw)
        a, b = socket.socketpair()
        with a, b:
            write_frame(a, canonical(JOB))
            self.assertEqual(decode(read_frame(b)), JOB)
            for size in (0, MAX_INPUT + 1):
                a.sendall(struct.pack(">I", size))
                with self.assertRaises(ValueError):
                    read_frame(b)
            a.sendall(struct.pack(">I", 2) + b"A")
            a.close()
            with self.assertRaises(EOFError):
                read_frame(b)


class BindingTests(unittest.TestCase):
    def test_refuse_unfunded_task_or_wrong_worker(self):
        escrow = Mock()
        escrow.address = ESCROW
        escrow.functions.jobs.return_value.call.return_value = (
            FOUNDER,
            WORKER,
            Web3.keccak(canonical(JOB)),
            PRICE,
            123,
            0,
        )
        for job, worker in ((dict(JOB, pixels=[9] * 9), WORKER), (JOB, FOUNDER)):
            with self.assertRaises(ValueError):
                funded(escrow, 1, job, worker)
        escrow.functions.receiptDigest.assert_not_called()

    def test_reject_late_closed_and_underfunded_jobs(self):
        escrow = Mock()
        escrow.w3.eth.get_block.return_value.timestamp = 100
        for amount, deadline, state in [
            (PRICE, 100, 0),
            (PRICE, 110, 1),
            (PRICE - 1, 110, 0),
        ]:
            escrow.functions.jobs.return_value.call.return_value = (
                FOUNDER,
                WORKER,
                Web3.keccak(canonical(JOB)),
                amount,
                deadline,
                state,
            )
            with self.assertRaises(ValueError):
                funded(escrow, 1, JOB, WORKER)

    def test_local_domain_must_match_contract_digest(self):
        escrow = Mock()
        escrow.address = ESCROW
        escrow.functions.jobs.return_value.call.return_value = (
            FOUNDER,
            WORKER,
            Web3.keccak(canonical(JOB)),
            PRICE,
            123,
            0,
        )
        escrow.functions.receiptDigest.return_value.call.return_value = bytes(32)
        escrow.w3.eth.get_block.return_value.timestamp = 100
        typed, digest = receipt(escrow, funded(escrow, 1, JOB, WORKER), bytes(32))
        with self.assertRaises(ValueError):
            sign(Account.create(), typed, digest)

    @patch("demo_cycle.cast", return_value="created")
    def test_filter_funded_job_from_receipt(self, _cast):
        log = {
            "address": ESCROW,
            "topics": ["created", "0x2a", FOUNDER, WORKER],
            "data": "0xabc" + f"{AMOUNT:064x}",
        }
        self.assertEqual(
            funded_job({"logs": [dict(log, address=WORKER), log]}, "0xabc"), 42
        )
        for logs in ([], [dict(log, data="0x")], [log, log]):
            with self.assertRaises(RuntimeError):
                funded_job({"logs": logs}, "0xabc")

    def test_refuse_non_local_chain_and_ports(self):
        for chain_id, version in (
            (8453, "anvil/test"),
            (84532, "anvil/test"),
            (31337, "other"),
        ):
            with self.assertRaises(RuntimeError):
                require_local(
                    SimpleNamespace(
                        eth=SimpleNamespace(chain_id=chain_id), client_version=version
                    )
                )
        for port in (80, True, 65536, "localhost"):
            with self.assertRaises(ValueError):
                connect(port)


class SepoliaTests(unittest.TestCase):
    def test_mock_read_only_check(self):
        rpc = Mock(side_effect=[hex(84532), "0x42", "0xab", "0x" + format(6, "064x")])
        self.assertEqual(check_sepolia.check(rpc)["block"], 66)
        self.assertEqual(rpc.call_args.args[1][0]["data"], "0x313ce567")
        with self.assertRaises(ValueError):
            check_sepolia.request("eth_sendTransaction", [])

    def test_mock_wrong_chain_token_or_decimals(self):
        for replies in (
            [hex(8453)],
            [hex(84532), "0x42", "0x"],
            [hex(84532), "0x42", "0xab", "0x" + format(18, "064x")],
        ):
            with self.assertRaises(ValueError):
                check_sepolia.check(Mock(side_effect=replies))

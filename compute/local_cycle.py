"""Run customer-funded CR jobs on a fresh, disposable Anvil chain."""

import argparse
import json
import os
import socket
import subprocess
import tempfile
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from web3 import Web3
from web3.logs import DISCARD

from local_chain import CHAIN_ID, PRICE, ROOT, UNIT, connect, deploy, send
from peers import compute, local_peers
from worker import MAX_INPUT, canonical, decode, validate

REPORT = ROOT / ".local" / "last-cycle.json"


@contextmanager
def disposable_anvil():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    command = [
        "anvil",
        "--silent",
        "--no-cors",
        "--mnemonic-random",
        "--threads",
        "2",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--chain-id",
        str(CHAIN_ID),
    ]
    with subprocess.Popen(
        command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    ) as node:
        try:
            for _ in range(100):
                if node.poll() is not None:
                    raise RuntimeError("Anvil failed to start")
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                        break
                except OSError:
                    time.sleep(0.05)
            else:
                raise TimeoutError("Anvil startup timeout")
            w3 = connect(port)
            if node.poll() is not None:
                raise RuntimeError("Anvil exited")
            yield port, w3
        finally:
            node.terminate()
            try:
                node.wait(timeout=3)
            except subprocess.TimeoutExpired:
                node.kill()


def example_jobs():
    n = 128
    pixels = [
        (x * 2 + y + 80 * ((x // 32 + y // 32) % 2)) % 256
        for y in range(n)
        for x in range(n)
    ]
    return [
        {"type": kind, "width": n, "height": n, "pixels": pixels}
        for kind in ("sobel-gray-v1", "invert-gray-v1")
    ]


def single_event(event, tx, address):
    logs = [
        e for e in event.process_receipt(tx, errors=DISCARD) if e.address == address
    ]
    if len(logs) != 1:
        raise RuntimeError("Expected exactly one matching escrow event")
    return logs[0].args


def run(jobs, output_path=None):
    if not 1 <= len(jobs) <= 2:
        raise ValueError("expected one or two jobs")
    if output_path is not None and len(jobs) != 1:
        raise ValueError("one output requires one job")
    for job in jobs:
        validate(job)
    with disposable_anvil() as (port, w3), local_peers(port, len(jobs)) as peers:
        workers, verifiers, addresses = peers
        reserve, customer, treasury, founder, relay, standby = w3.eth.accounts[:6]
        committee = addresses[-2:] + [standby]
        token = deploy(w3, reserve, "CRToken", reserve)
        escrow = deploy(
            w3, reserve, "QuorumEscrow", token.address, committee, treasury, founder
        )
        if token.functions.totalSupply().call() != 100_000_000 * UNIT:
            raise RuntimeError("Unexpected CR supply")
        send(w3, reserve, token.functions.transfer(customer, PRICE * len(jobs)))
        records = []
        for job, channel, worker in zip(
            jobs, workers, addresses[: len(jobs)], strict=True
        ):
            task = Web3.keccak(canonical(job))
            send(w3, customer, token.functions.approve(escrow.address, PRICE))
            deadline = w3.eth.get_block("latest").timestamp + 600
            funded = send(
                w3, customer, escrow.functions.create(worker, task, PRICE, deadline)
            )
            created = single_event(escrow.events.Created(), funded, escrow.address)
            if (created.customer, created.worker, created.task, created.amount) != (
                customer,
                worker,
                task,
                PRICE,
            ):
                raise RuntimeError("Unexpected funded job")
            job_id = created.id
            result, signature, votes, pixels = compute(
                escrow, job_id, job, worker, channel, verifiers
            )
            if output_path is not None:
                with output_path.open("xb") as stream:
                    stream.write(
                        f"P5\n{job['width']} {job['height']}\n255\n".encode("ascii")
                    )
                    stream.write(pixels)
            paid = send(
                w3, relay, escrow.functions.settle(job_id, result, signature, *votes)
            )
            settled = single_event(escrow.events.Settled(), paid, escrow.address)
            attested = single_event(escrow.events.Attested(), paid, escrow.address)
            if (settled.id, settled.result, attested.id) != (
                job_id,
                result,
                job_id,
            ) or ({attested.first, attested.second} != set(committee[:2])):
                raise RuntimeError("Unexpected settlement")
            payouts = {}
            for name, recipient, amount in (
                ("worker", worker, 90 * UNIT),
                ("verifierA", committee[0], 5 * UNIT // 2),
                ("verifierB", committee[1], 5 * UNIT // 2),
                ("treasury", treasury, 4 * UNIT),
                ("founder", founder, UNIT),
            ):
                before = token.functions.balanceOf(recipient).call()
                send(w3, relay, escrow.functions.withdrawFor(recipient))
                delta = token.functions.balanceOf(recipient).call() - before
                if delta != amount or escrow.functions.credit(recipient).call() != 0:
                    raise RuntimeError("Payout mismatch")
                payouts[name] = str(Web3.from_wei(delta, "ether"))
            records.append(
                {
                    "id": job_id,
                    "task": job["type"],
                    "size": [job["width"], job["height"]],
                    "worker": worker,
                    "inputDigest": Web3.to_hex(task),
                    "resultDigest": Web3.to_hex(result),
                    "settlement": Web3.to_hex(paid.transactionHash),
                    "block": paid.blockNumber,
                    "payouts": payouts,
                }
            )
        if any(
            token.functions.balanceOf(who).call()
            for who in (escrow.address, customer, standby)
        ):
            raise RuntimeError("Unexpected balance remaining")
        return {
            "chainId": CHAIN_ID,
            "completed": datetime.now(UTC).isoformat(),
            "escrow": escrow.address,
            "token": token.address,
            "verifiers": committee[:2],
            "jobs": records,
        }


def save_report(report, destination=REPORT):
    destination.parent.mkdir(mode=0o700, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", dir=destination.parent, delete=False
    ) as stream:
        json.dump(report, stream, indent=2)
    os.replace(stream.name, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", type=Path, help="one local JSON job instead of the two samples"
    )
    parser.add_argument("--output", type=Path, help="new PGM image path for --input")
    args = parser.parse_args()
    if args.output and not args.input:
        parser.error("--output requires --input")
    jobs = example_jobs()
    if args.input:
        with args.input.open("rb") as stream:
            jobs = [decode(stream.read(MAX_INPUT + 1))]
    report = run(jobs, args.output)
    save_report(report)
    for record in report["jobs"]:
        print(
            f"Job {record['id']} {record['task']} | worker +{record['payouts']['worker']} test CR"
            f" | settlement {record['settlement']}"
        )
    print("Disposable Anvil stopped. Local receipt saved to", REPORT)


if __name__ == "__main__":
    main()

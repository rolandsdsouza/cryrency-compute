"""Local Anvil demo only. Explicit execution; no private keys or public RPC."""

import json
import subprocess
import urllib.request

from verification import verify
from worker import execute

RPC = "http://127.0.0.1:8545"
FOUNDER = "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"
VERIFIER = "0x70997970C51812dc3A010C7d01b50e0d17dc79C8"
WORKER = "0x90F79bf6EB2c4f870365E785982E1f101E93b906"
TOKEN = "0x5FbDB2315678afecb367f032d93F642f64180aa3"
ESCROW = "0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512"
AMOUNT = 100 * 10**18


def cast(*args):
    return subprocess.check_output(
        ["cast", *map(str, args)], text=True, timeout=60
    ).strip()


def call(addr, sig, *args):
    return cast("call", addr, sig, *args, "--rpc-url", RPC)


def number(value):
    return int(value.split()[0])


def send(addr, sig, *args, sender):
    receipt = json.loads(
        cast(
            "send",
            addr,
            sig,
            *args,
            "--from",
            sender,
            "--unlocked",
            "--rpc-url",
            RPC,
            "--json",
        )
    )
    if str(receipt.get("status")).lower() not in ("0x1", "1", "true"):
        raise RuntimeError("Transaction failed")
    print("Confirmed:", receipt.get("transactionHash"))
    return receipt


def funded_job(receipt, task):
    """Select our actual event even if other jobs were created concurrently."""
    event = cast("keccak", "Created(uint256,address,address,bytes32,uint256)")
    matches = []
    for log in receipt["logs"]:
        topics = log["topics"]
        if (
            log["address"].lower() == ESCROW.lower()
            and len(topics) == 4
            and topics[0] == event
            and int(topics[2], 16) == int(FOUNDER, 16)
            and int(topics[3], 16) == int(WORKER, 16)
            and log["data"].lower() == task.lower() + f"{AMOUNT:064x}"
        ):
            matches.append(int(topics[1], 16))
    if len(matches) != 1:
        raise RuntimeError("Missing or ambiguous funded job")
    return matches[0]


def main():
    if cast("chain-id", "--rpc-url", RPC) != "31337":
        raise RuntimeError("Local chain required")
    if call(TOKEN, "symbol()(string)").strip('"') != "CR":
        raise RuntimeError("Unexpected token")
    for sig, expected in [
        ("payment", TOKEN),
        ("verifier", VERIFIER),
        ("founder", FOUNDER),
    ]:
        if call(ESCROW, sig + "()(address)").lower() != expected.lower():
            raise RuntimeError("Unexpected escrow configuration")
    if number(call(ESCROW, "credit(address)(uint256)", WORKER)) != 0:
        raise RuntimeError("Withdraw existing worker credit before demo")
    before = number(call(TOKEN, "balanceOf(address)(uint256)", WORKER))
    job = {
        "type": "invert-gray-v1",
        "width": 4,
        "height": 2,
        "pixels": [0, 25, 50, 75, 100, 150, 200, 255],
    }
    payload = json.dumps(job, sort_keys=True, separators=(",", ":"))
    task = cast("keccak", "0x" + payload.encode().hex())
    request = urllib.request.Request(
        RPC,
        data=json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "eth_getBlockByNumber",
                "params": ["latest", False],
            }
        ).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        block = json.load(response).get("result")
    if not isinstance(block, dict) or "timestamp" not in block:
        raise RuntimeError("Unable to read local block timestamp")
    timestamp = int(block["timestamp"], 16)
    send(TOKEN, "approve(address,uint256)", ESCROW, AMOUNT, sender=FOUNDER)
    created = send(
        ESCROW,
        "create(address,bytes32,uint256,uint64)",
        WORKER,
        task,
        AMOUNT,
        timestamp + 3600,
        sender=FOUNDER,
    )
    job_id = funded_job(created, task)
    result = execute(job)
    if result["sha256"] != verify(json.loads(payload), bytes(result["pixels"])).hex():
        raise RuntimeError("Verification failed")
    print("Task", job_id, "result", result["sha256"])
    send(
        ESCROW,
        "settle(uint256,bytes32)",
        job_id,
        "0x" + result["sha256"],
        sender=VERIFIER,
    )
    send(ESCROW, "withdraw()", sender=WORKER)
    after = number(call(TOKEN, "balanceOf(address)(uint256)", WORKER))
    if after - before != AMOUNT * 90 // 100:
        raise RuntimeError("Unexpected payment")
    print("Worker earned:", (after - before) // 10**18, "test CR")
    print("Worker balance:", after // 10**18, "test CR")


if __name__ == "__main__":
    main()

"""Anvil-only I/O. No remote endpoint, signing wallet or fallback network."""

import json
from pathlib import Path

import requests
from web3 import Web3

ROOT = Path(__file__).resolve().parent
CHAIN_ID = 31337
UNIT = 10**18
PRICE = 100 * UNIT


def require_local(w3):
    if w3.eth.chain_id != CHAIN_ID or not w3.client_version.lower().startswith(
        "anvil/"
    ):
        raise RuntimeError("Requires local Anvil on chain 31337")


def connect(port):
    if type(port) is not int or not 1024 <= port <= 65535:
        raise ValueError("invalid local port")
    session = requests.Session()
    session.trust_env = False
    provider = Web3.HTTPProvider(
        f"http://127.0.0.1:{port}",
        session=session,
        request_kwargs={"timeout": 5, "allow_redirects": False},
        exception_retry_configuration=None,
    )
    w3 = Web3(provider)
    require_local(w3)
    return w3


def contract(w3, name, address=None):
    path = ROOT / "out" / (name + ".sol") / (name + ".json")
    if not path.is_file():
        raise RuntimeError(
            "Missing contract artifacts. Run forge build in compute first."
        )
    artifact = json.loads(path.read_text())
    return w3.eth.contract(
        address=address, abi=artifact["abi"], bytecode=artifact["bytecode"]["object"]
    )


def send(w3, sender, operation):
    require_local(w3)
    tx = operation.transact({"from": sender})
    receipt = w3.eth.wait_for_transaction_receipt(tx, timeout=15, poll_latency=0.1)
    if receipt.status != 1:
        raise RuntimeError("Local transaction failed")
    return receipt


def deploy(w3, sender, name, *args):
    factory = contract(w3, name)
    receipt = send(w3, sender, factory.constructor(*args))
    if not receipt.contractAddress or not w3.eth.get_code(receipt.contractAddress):
        raise RuntimeError("Local deployment failed")
    return contract(w3, name, receipt.contractAddress)

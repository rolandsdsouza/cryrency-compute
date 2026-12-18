"""Read-only Base Sepolia RPC smoke check. No accounts or transaction methods."""

import json
import sys

import requests
from web3 import Web3

RPC = "https://sepolia.base.org"
CHAIN_ID = 84532
USDC = "0x036CbD53842c5426634e7929541eC2318f3dCF7e"
READS = {"eth_chainId", "eth_blockNumber", "eth_getCode", "eth_call"}


def request(method, params):
    if method not in READS:
        raise ValueError("not a read-only method")
    response = requests.post(
        RPC,
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
        timeout=10,
        allow_redirects=False,
    )
    response.raise_for_status()
    if response.status_code != 200:
        raise ValueError("unexpected RPC response")
    payload = response.json()
    if (
        not isinstance(payload, dict)
        or payload.get("jsonrpc") != "2.0"
        or payload.get("id") != 1
        or "error" in payload
        or not isinstance(payload.get("result"), str)
    ):
        raise ValueError("invalid or failed RPC result")
    return payload["result"]


def check(rpc=request):
    if int(rpc("eth_chainId", []), 16) != CHAIN_ID:
        raise ValueError("wrong network")
    block = rpc("eth_blockNumber", [])
    if int(block, 16) <= 0:
        raise ValueError("invalid block")
    code = rpc("eth_getCode", [USDC, block])
    if not code.startswith("0x") or not bytes.fromhex(code[2:]):
        raise ValueError("missing token code")
    data = Web3.to_hex(Web3.keccak(text="decimals()")[:4])
    decimals = rpc("eth_call", [{"to": USDC, "data": data}, block])
    if decimals.lower() != "0x" + format(6, "064x"):
        raise ValueError("unexpected token decimals")
    return {
        "chainId": CHAIN_ID,
        "block": int(block, 16),
        "testUSDC": USDC,
        "decimals": 6,
    }


if __name__ == "__main__":
    try:
        print(json.dumps(check(), indent=2))
    except (requests.RequestException, ValueError) as exc:
        sys.exit(
            f"Base Sepolia check failed ({type(exc).__name__}). No transactions were sent."
        )

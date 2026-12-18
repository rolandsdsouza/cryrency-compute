"""One-shot local peer links. Only bounded data frames cross the sockets."""

import hashlib
import json
import struct
from contextlib import contextmanager
from multiprocessing import get_context
from socket import socketpair

from eth_account import Account
from eth_account.messages import encode_typed_data
from web3 import Web3

from local_chain import CHAIN_ID, PRICE, connect, contract
from verification import verify
from worker import MAX_INPUT, canonical, decode, execute

TYPES = {
    "Receipt": [
        {"name": name, "type": kind}
        for name, kind in (
            ("jobId", "uint256"),
            ("customer", "address"),
            ("worker", "address"),
            ("task", "bytes32"),
            ("amount", "uint256"),
            ("deadline", "uint64"),
            ("result", "bytes32"),
        )
    ]
}


def write_frame(sock, data):
    if not 0 < len(data) <= MAX_INPUT:
        raise ValueError("invalid frame size")
    sock.sendall(struct.pack(">I", len(data)) + data)


def _read(sock, size):
    data = bytearray()
    while len(data) < size:
        part = sock.recv(size - len(data))
        if not part:
            raise EOFError("peer disconnected")
        data.extend(part)
    return bytes(data)


def read_frame(sock, limit=MAX_INPUT):
    (size,) = struct.unpack(">I", _read(sock, 4))
    if not 0 < size <= limit:
        raise ValueError("invalid frame size")
    return _read(sock, size)


def funded(escrow, job_id, job, worker_address):
    customer, worker, task, amount, deadline, state = escrow.functions.jobs(
        job_id
    ).call()
    if (
        state != 0
        or worker != worker_address
        or amount != PRICE
        or task != Web3.keccak(canonical(job))
        or escrow.w3.eth.get_block("latest").timestamp >= deadline
    ):
        raise ValueError("funded job mismatch")
    return {
        "jobId": job_id,
        "customer": customer,
        "worker": worker,
        "task": task,
        "amount": amount,
        "deadline": deadline,
    }


def receipt(escrow, assignment, result):
    # Recheck liveness after computation and bind the exact terms read before work.
    digest = escrow.functions.receiptDigest(assignment["jobId"], result).call()
    domain = {
        "name": "Cryrency Compute",
        "version": "1",
        "chainId": CHAIN_ID,
        "verifyingContract": escrow.address,
    }
    typed = encode_typed_data(domain, TYPES, dict(assignment, result=result))
    return typed, digest


def sign(identity, typed, digest):
    signed = identity.sign_message(typed)
    if signed.message_hash != digest:
        raise ValueError("EIP-712 digest mismatch")
    return signed.signature


def work(identity, escrow, control, links, job_id, worker):
    if worker != identity.address:
        raise ValueError("wrong worker assignment")
    job = decode(read_frame(control))
    assignment = funded(escrow, job_id, job, worker)
    output = bytes(execute(job)["pixels"])
    typed, digest = receipt(escrow, assignment, hashlib.sha256(output).digest())
    signature = sign(identity, typed, digest)
    for link in links:
        write_frame(link, canonical(job))
        write_frame(link, output)
        write_frame(link, signature)
    write_frame(control, output)
    write_frame(control, signature)


def attest(identity, escrow, control, links, job_id, worker):
    if not escrow.functions.isVerifier(identity.address).call():
        raise ValueError("unknown committee")
    (link,) = links
    job = decode(read_frame(link))
    output = read_frame(link, 512 * 512)
    signature = read_frame(link, 65)
    assignment = funded(escrow, job_id, job, worker)
    result = verify(job, output)
    typed, digest = receipt(escrow, assignment, result)
    if Account.recover_message(typed, signature=signature) != worker:
        raise ValueError("wrong worker signature")
    write_frame(control, sign(identity, typed, digest))


def _run(role, port, control, links):
    # Fresh ephemeral keys never cross a process boundary.
    for sock in [control, *links]:
        sock.settimeout(45)
    identity = Account.create()
    write_frame(control, identity.address.encode())
    w3 = connect(port)
    for job_links in [links] if role == work else [[link] for link in links]:
        address, job_id, worker = decode(read_frame(control, 256))
        escrow = contract(w3, "QuorumEscrow", address)
        role(identity, escrow, control, job_links, job_id, worker)


@contextmanager
def local_peers(port, count=2):
    """Two parallel verification peers, each directly connected to each worker."""
    if not 1 <= count <= 2:
        raise ValueError("worker count out of range")
    ctx = get_context("spawn")
    workers, verifiers, children, sockets = [], [], [], []

    def pair():
        local, remote = socketpair()
        sockets.extend((local, remote))
        local.settimeout(45)
        return local, remote

    def start(role, links):
        local, remote = pair()
        p = ctx.Process(target=_run, args=(role, port, remote, links))
        p.start()
        children.append(p)
        remote.close()
        for link in links:
            link.close()
        return local

    try:
        matrix = [[pair() for _ in range(2)] for _ in range(count)]
        for row in matrix:
            workers.append(start(work, [pair[0] for pair in row]))
        for column in zip(*matrix):
            verifiers.append(start(attest, [pair[1] for pair in column]))
        addresses = [
            read_frame(sock, 42).decode("ascii") for sock in workers + verifiers
        ]
        yield workers, verifiers, addresses
        for child in children:
            child.join(10)
            if child.exitcode != 0:
                raise RuntimeError("peer failed or timed out")
    finally:
        for sock in sockets:
            sock.close()
        for child in children:
            if child.is_alive():
                child.terminate()
            child.join(2)
            if child.is_alive():
                child.kill()
                child.join()


def compute(escrow, job_id, job, worker, channel, verifiers):
    assignment = json.dumps([escrow.address, job_id, worker]).encode()
    for sock in [channel, *verifiers]:
        write_frame(sock, assignment)
    write_frame(channel, canonical(job))
    output = read_frame(channel, 512 * 512)
    worker_sig = read_frame(channel, 65)
    votes = [read_frame(sock, 65) for sock in verifiers]
    # The local customer checks delivery before relaying the signed receipt.
    return verify(job, output), worker_sig, votes, output

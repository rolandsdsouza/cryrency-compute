# Local compute and settlement

Follow the [fresh setup](../README.md#setup-in-vs-code) once. Tested here on Linux with Python 3.12, Foundry 1.7.1, Solidity 0.8.24, OpenZeppelin Contracts 5.2.0 and forge-std 1.9.6. The Mac instructions use a native virtual environment, with no VM or Docker. Apple Silicon hardware has not been tested in this checkout.

On a Mac with 8 GB RAM, close any running VM and keep the legacy miner stopped while running the compute demo. The demo starts up to two worker processes, two verifier processes and a temporary two-thread Anvil node. Each task is at most 512 × 512 pixels. It processes the paid jobs sequentially. Both verifiers can check a job concurrently.

## Repeat a run

From the repository root, activate the environment in each terminal.

```sh
source .venv/bin/activate
cd compute
forge build
python local_cycle.py
```

The script chooses a spare loopback port, uses fresh local accounts and closes its own Anvil instance on exit. It does not use or modify a separate chain on port 8545. No signing key or mnemonic is needed. The two sample jobs should each print a **90 test CR** worker payout and a settlement hash. The report in `.local/last-cycle.json` is replaced only after success. If a subsequent run fails, the older receipt remains. Check the timestamp.

In another terminal from the root, start `source .venv/bin/activate` and then `python server.py`. Visit [CR Compute](http://127.0.0.1:8765/compute.html). Refresh the receipt list after each new run.

## Process an image

Choose a non-sensitive PNG or JPEG up to 4 MB and download the job. The page flattens transparency onto white, resizes proportionally to fit 512 × 512 and converts to grayscale. The JSON contains the resulting pixels. For a first Mac run with the default download name, execute this from `compute/`.

```sh
python local_cycle.py --input "$HOME/Downloads/cr-job.json" --output result.pgm
```

The PGM file contains the verified raw grayscale result. Existing files are never overwritten by this option. Use a new output filename for repeat runs. A file can be written before settlement succeeds, so confirm the payment report separately. The demo price is fixed at 100 test CR. Never put a key into the JSON.

For a CPU-only check without any blockchain, pipe the exact four-field schema to the worker.

```sh
echo '{"type":"invert-gray-v1","width":2,"height":1,"pixels":[0,255]}' | python worker.py
```

The expected output pixels are `[255,0]`. The other supported operation is `sobel-gray-v1`. See [the protocol](../docs/protocol.md) for the integer algorithm and receipt format.

## Optional Base Sepolia checks

```sh
python check_sepolia.py
FOUNDRY_TEST=integration forge test --match-contract BaseSepoliaTest -vv
```

The first command reads the chain ID, block height, token code and decimals. The second creates a local fork, supplies a simulated 100 test USDC balance, settles an 80-unit job and refunds an expired 20-unit job. The fork uses synthetic result bytes to test payments. It does not execute the Python workers or broadcast a transaction. The public RPC can time out or rate-limit. A failed RPC check is inconclusive and must be rerun. Neither check requires a wallet, faucet or paid service.

## Compatibility

`demo_cycle.py` remains available for the original local Anvil setup with CRToken and single-verifier ComputeEscrow at the existing demo addresses. It uses the standard JSON-RPC block timestamp and finds the job ID from the matching Created event. It intentionally rejects a different network, token configuration or outstanding worker credit. Use `local_cycle.py` for a fresh self-contained run.

If the compiler or imports are missing, verify that your shell is in `compute/`, that the dependencies are under `compute/lib/` and that `forge build` succeeds. If a peer disconnects, inspect the first error, confirm Anvil is installed, and rerun with a small example. Do not point the local scripts at a remote provider.

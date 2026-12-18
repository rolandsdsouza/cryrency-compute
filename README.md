# <img src="assets/cr-logo.svg" width="36" alt=""> Cryrency Compute

**Image verification and ERC-20 payments on a local blockchain**

A Python worker applies a filter to an image. Two verifier processes repeat the calculation and compare every pixel. A Solidity contract checks the signed result before it releases a deposit of **100 test CR**. The worker receives **90 CR**, the verifiers share **5 CR**, and the remaining **5 CR** goes to the treasury and founder test accounts.

[Quick start](#quick-start) · [VS Code setup](#setup-in-vs-code) · [Payment demo](#run-the-payment-experiment) · [Protocol](docs/protocol.md) · [Tests](#tests-and-results) · [Troubleshooting](#troubleshooting)

![CR Compute dashboard showing a grayscale sample, its Sobel edges, the payment split and two local settlement receipts](docs/images/compute-dashboard.png)

*The preview shows the built-in sample. The two receipts below it come from separate 128 × 128 test jobs on Anvil.*

> **Completed academic prototype · Local use only**
>
> All processes run on one computer. The demo creates temporary accounts and uses test tokens with no monetary value. There is no public deployment or token sale. Never enter a private key, seed phrase or real funds.

## Quick start

From the project folder, try a two-pixel grayscale inversion with Python 3.12. This check needs no third-party packages, wallet or blockchain.

```sh
echo '{"type":"invert-gray-v1","width":2,"height":1,"pixels":[0,255]}' | python3.12 compute/worker.py
```

Look for `"pixels": [255, 0]` and a SHA-256 digest. For a visual demo, follow the [setup guide](#setup-in-vs-code), [open the dashboard](#open-the-dashboard) and [process your own image](#process-your-own-image).

## Choose a demonstration

| What you want to see | What you need | What you can check |
| --- | --- | --- |
| One image operation in the terminal | Python 3.12 | Two grayscale pixels change from `[0, 255]` to `[255, 0]` |
| Browser preview and CR MINER | Python, Flask, psutil, browser | Compare input and output, download a job or observe CPU hashing |
| Full CR Compute experiment | Python dependencies, Forge and Anvil | Inspect two signed jobs and the test token payments |
| Optional compatibility test | Full setup and internet access | Exercise an escrow payment and refund on a local copy of Base Sepolia state |

For a short demo, open the dashboard, run the payment experiment in a second terminal and expand a receipt to see how the contract split the 100 CR deposit.

<details>
<summary>Quick start for the original miner only</summary>

From the folder containing `server.py`, run these commands on macOS.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python server.py
```

Visit [CR MINER](http://127.0.0.1:8765/). Follow the [miner experiment](#cr-miner-experiment) below. This path does not require Foundry. For verified image jobs, continue with the full setup below in the same project folder.

</details>

## Setup in VS Code

These commands use a macOS terminal with zsh or bash. Install [Git](https://git-scm.com/downloads/mac) and [VS Code](https://code.visualstudio.com/) first. The first setup needs internet access to download tools and dependencies.

### 1. Open a separate copy

Choose **Terminal → New Terminal** in VS Code. Use one of the following options to create a new folder in your home directory. Both leave existing checkouts untouched.

**Clone the repository**

```sh
cd "$HOME"
git clone --branch main https://github.com/rolandsdsouza/cryrency-compute.git cryrency-compute
cd cryrency-compute
open -a "Visual Studio Code" .
```

<details>
<summary>Open a downloaded Git bundle instead</summary>

If you received the project as a Git bundle, save it to Downloads and run these commands once.

```sh
cd "$HOME"
git clone --branch main "$HOME/Downloads/Cryrency-Compute.bundle" cryrency-compute
cd cryrency-compute
open -a "Visual Studio Code" .
```

</details>

If you already have the full version, use **File → Open Folder** instead. Select the folder containing `server.py`, `compute.html` and `compute/`. Open a new terminal there. All commands below start from this project folder unless stated otherwise.

```sh
git branch --show-current
python3.12 --version
```

The expected branch is `main`. If Python 3.12 is missing, install it from [Python.org](https://www.python.org/downloads/macos/) or run `brew install python@3.12` with [Homebrew](https://formulae.brew.sh/formula/python@3.12). Reopen the terminal after installation.

### 2. Create the Python environment

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

With the VS Code Python extension installed, press **Cmd + Shift + P**, choose **Python: Select Interpreter** and select `.venv/bin/python`. In each new terminal, run `source .venv/bin/activate` from the project folder.

### 3. Check the worker

Run the [two-pixel example](#quick-start). The worker reads one job from standard input. The first pixel becomes white and the second becomes black.

## Open the dashboard

In **Terminal 1**, with the environment active, run

```sh
python server.py
```

Keep this terminal open. The Flask development server listens on your own machine. Open the links in your browser after the terminal shows the server address.

| Page | What to try |
| --- | --- |
| [CR Compute](http://127.0.0.1:8765/compute.html) | Switch between **Sobel edge detection** and **Invert grayscale**. Inspect the two previews side by side. |
| [CR MINER](http://127.0.0.1:8765/) | View the CPU, memory, hash rate, recent blocks and event log. Mining starts only when requested. |

The image preview runs in the browser. **Download job JSON** saves the pixel data. Neither action creates a blockchain transaction. An empty receipt list is normal before the first successful payment run.

## Run the payment experiment

### 1. Install the additional tools once

Open **Terminal 2** in the project folder. Install [Foundry](https://getfoundry.sh/introduction/installation/) if Forge or Anvil is missing. With Foundryup installed, `foundryup --install 1.7.1` selects the version used for the recorded tests.

```sh
source .venv/bin/activate
python -m pip install -r compute/requirements.txt
forge --version
anvil --version
```

Install the two Solidity libraries in `compute/lib/`. Skip the install commands if these exact versions are already present.

```sh
cd compute
forge install --root "$PWD" --no-git --shallow OpenZeppelin/openzeppelin-contracts@v5.2.0
forge install --root "$PWD" --no-git --shallow foundry-rs/forge-std@v1.9.6
forge build
cd ..
```

### 2. Start the local jobs

```sh
python compute/local_cycle.py
```

The script starts a temporary Anvil blockchain on a free loopback port, creates test accounts and runs two 128 × 128 jobs. It shuts down its own node afterwards. You do not need to start Anvil manually.

On success, the terminal prints one settlement hash per job. The important parts of the two lines are

```text
Job 1 sobel-gray-v1 | worker +90 test CR
Job 2 invert-gray-v1 | worker +90 test CR
```

Return to **CR Compute → Settlement receipts → Refresh**. Expand either row to inspect the worker address, input and output hashes, verifier addresses, payout amounts and settlement transaction. The two workers receive **180 test CR in total**.

### 3. Repeat or stop

- Run `python compute/local_cycle.py` again to create a fresh experiment. Each run uses new accounts and a new local chain. Balances do not accumulate across runs.
- The last successful report is `compute/.local/last-cycle.json`. A failed run can leave an older report visible. Check its timestamp. Save a separate copy before rerunning if you need it for a presentation.
- To stop the dashboard, click **Stop mining** if active, then press **Ctrl + C** in Terminal 1. Run `deactivate` to leave a Python environment.
- Next time, open the same folder, activate `.venv` in each terminal and run only `python server.py` and `python compute/local_cycle.py`. Rebuild the contracts if their source changes or `compute/out/` is missing.

## Process your own image

1. In CR Compute, click **Choose image** and select a non-sensitive PNG or JPEG up to 4 MB.
2. Select an operation. The browser converts the image to grayscale and scales it proportionally to fit within 512 × 512 pixels.
3. Click **Download job JSON**. The file contains the image pixels. Keep personal images and exported jobs out of Git.
4. In Terminal 2, use the actual download path. For the default macOS download name, run

```sh
python compute/local_cycle.py --input "$HOME/Downloads/cr-job.json" --output result.pgm
```

Open `result.pgm` in an image viewer that supports Portable Graymap. The script creates a new file and refuses to overwrite an existing one. Omit `--output` if you only need the receipt. Confirm settlement separately because the output file can be written before the payment succeeds.

**Input rules.** Jobs contain exactly `type`, `width`, `height` and `pixels`. Both dimensions must be integers from 1 to 512. Supply one integer from 0 to 255 per pixel, left to right, row by row. The worker rejects duplicate fields, extra fields, unsupported operations and inputs over 2,000,000 bytes.

| Operation | Calculation |
| --- | --- |
| `invert-gray-v1` | Subtract each pixel value from 255. |
| `sobel-gray-v1` | Use two 3 × 3 filters to estimate horizontal and vertical changes in brightness. Add the absolute gradients and cap the value at 255. Set the outer border to zero. |

## How verification works

The blockchain records who should be paid, how much was deposited and which result the signers accepted. Python handles the image data and calculations.

```mermaid
flowchart TD
    A["Customer deposits 100 test CR"] --> B["Escrow records an open job"]
    B --> C["Worker processes the image and signs the result"]
    C --> D["Verifier A recomputes the image"]
    C --> E["Verifier B recomputes the image"]
    D --> F["Relay submits the worker and verifier signatures"]
    E --> F
    F --> G{"Valid signatures before the deadline?"}
    G -->|Yes| H["Escrow credits recipients once"]
    H --> I["Relay withdraws to the credited addresses"]
    G -->|No| J["Job stays open until settled or refunded"]
    B --> K["Deadline reached while still open"]
    J --> K
    K --> L["Anyone can request a full customer refund"]
```

1. **Create the test environment.** Anvil runs an Ethereum-compatible blockchain on chain ID `31337`. The script creates CRToken and QuorumEscrow on that temporary chain. The reserve sends the customer enough test CR for the selected jobs.
2. **Fund the task.** The customer approves and deposits 100 test CR per job. The contract records the customer, worker, amount, input hash and a deadline 600 seconds after the latest block timestamp. The script reads the assigned job ID from the confirmed `Created` event.
3. **Compute off-chain.** The worker checks the funded terms, processes the pixels and signs the result. The worker sends the input, output and signature directly to each verifier through a local socket pair. The sample jobs run in sequence with different workers. The two verifiers can check the same job concurrently.
4. **Check the output.** Both verifier processes run a separate reference implementation and compare every output byte. They check the worker signature before signing. The coordinator also checks the returned image.
5. **Settle once.** A relay submits the worker signature and two distinct verifier signatures. The contract checks the signatures and deadline, marks the job paid and records the amounts owed. The relay triggers withdrawals and checks the recipient balances and remaining escrow balance.

### What the signatures cover

- The task hash is Keccak-256 of the validated JSON with sorted keys and no extra whitespace. The result hash is SHA-256 of the raw output pixels.
- The EIP-712 receipt includes the job ID, customer, worker, task hash, amount, deadline and result hash. The signing domain includes the chain ID and escrow address.
- The committee has three fixed addresses. Two verifier signatures are required, alongside the worker signature. The demo uses two active verifier processes and a standby address.
- The contract checks signatures. It cannot inspect the image or establish that the signers belong to independent operators. A worker and two dishonest verifiers could agree on an incorrect result.

### Test token accounting

The Cryrency (CR) token contract creates **100,000,000 CR** with 18 decimals once per local deployment. It has no additional mint function or transfer tax. Job payments come from the customer's deposit. The worker earns no newly minted CR.

| Recipient | One completed job | Two sample jobs |
| --- | ---: | ---: |
| Workers combined | 90 CR | 180 CR |
| Verifier A | 2.5 CR | 5 CR |
| Verifier B | 2.5 CR | 5 CR |
| Treasury test address | 4 CR | 8 CR |
| Founder test address | 1 CR | 2 CR |
| **Total distributed** | **100 CR** | **200 CR** |

The founder address receives a preset share and has no approval or settlement privilege. The contract rounds percentage fees down to whole base units and leaves the remainder with the worker. For an odd verification fee, the higher numerical verifier address receives the extra base unit.

If a job is still open at its deadline, settlement closes and anyone can call `refund`. The full deposit becomes customer credit. Neither a refund nor a withdrawal runs on a timer. A transaction must trigger it. The normal sample shows successful payments. The tests exercise refunds.

## CR MINER experiment

On the [miner dashboard](http://127.0.0.1:8765/), select one worker and **10% · Eco**, then click **Start mining**. Observe the hash rate and per-core CPU activity. Click **Stop mining** when finished. On an 8 GB laptop, run the miner and the payment experiment separately.

The miner varies a number called the nonce and hashes each candidate block with SHA-256. A valid hash starts with six hexadecimal zeros. This takes about 16,777,216 attempts on average, so a short demonstration may finish without a block. A successful block earns 10 local mining points.

The server checks the starting block, block order, previous hashes, rewards and proof of work. It stores accepted blocks in `devnet-v04.json` across restarts. Mining starts only on request. The duty setting controls approximate CPU activity per worker. It does not change difficulty. Temperature readings depend on available sensors.

**The miner's points and ERC-20 test CR are separate.** A mined block never changes the CRToken balance. The experiment does not mine Ethereum or Base.

## Tools and source files

| Technology | Role in the experiment |
| --- | --- |
| Python 3.12, multiprocessing and sockets | Coordinate local worker and verifier processes and exchange bounded messages |
| Flask and psutil | Serve the local dashboard and collect CPU and memory readings |
| HTML, CSS, JavaScript and Canvas | Render controls, draw previews, export job JSON and display saved reports |
| Solidity 0.8.24 and OpenZeppelin Contracts 5.2.0 | Implement the token, safe transfers, reentrancy protection and signature checks |
| Foundry, Forge, Anvil and forge-std 1.9.6 | Compile contracts, run tests and start a disposable blockchain |
| Web3.py 7.16.0 and eth-account 0.14.0 | Read contract state, submit local transactions and sign typed receipts |
| Cast and Requests | Support the earlier payment demo and optional read-only network checks |

All paths are relative to the project folder on `main`.

| File or directory | Responsibility |
| --- | --- |
| `server.py`, `index.html`, `assets/miner.js`, `assets/miner.css` | Miner, proof-of-work validation, telemetry, browser controls and local API |
| `compute.html`, `assets/compute.js`, `assets/compute.css`, `assets/cr-logo.svg` | CR Compute dashboard, browser image processing and CR logo |
| `compute/worker.py`, `compute/verification.py` | Input validation, image operations and reference calculations |
| `compute/peers.py` | Local communication, job checks and signed receipts |
| `compute/local_chain.py`, `compute/local_cycle.py` | Anvil connection, deployments, job orchestration, payouts and report generation |
| `compute/src/CRToken.sol` | Fixed-supply ERC-20 contract |
| `compute/src/EscrowBase.sol` | Deposits, job state, credits, withdrawals and refunds |
| `compute/src/QuorumEscrow.sol` | Worker and two-of-three verifier approval |
| `compute/src/ComputeEscrow.sol`, `compute/demo_cycle.py` | Earlier single-verifier example for a preconfigured local chain. The self-contained demo uses `local_cycle.py`. |
| `compute/test/`, `compute/integration/`, `compute/test_*.py`, `compute/integration_cycle.py`, `test_dashboard.py` | Contract, fork, worker, integration and server tests |
| `scripts/check.sh`, `scripts/build_site.py` | Run the checks or export the browser-only preview |

### Local API

The server binds to `127.0.0.1:8765`. Keep the server and Anvil on loopback. The API provides no remote job submission or payment endpoint.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/` | Miner dashboard |
| GET | `/compute.html` | Compute dashboard |
| GET | `/api/status` | Miner status, chain validity, recent blocks, events and resource usage |
| GET | `/api/compute/receipt` | Latest local payment report. Returns 404 for a missing file and 422 for unreadable, oversized or wrong-chain reports. |
| POST | `/api/control` | Explicit start or stop of the local CPU miner |

For a start request the dashboard sends `{"action":"start","workers":1,"duty":0.1}` as JSON. A stop request sends `{"action":"stop"}`. The server permits one through eight workers, limited by the machine's CPU count, and a duty fraction from 0.05 to 0.75.

## Tests and results

With the virtual environment active and the contracts installed, run the local checks from the project folder.

```sh
sh scripts/check.sh
```

| Local checks | Tests | What they cover |
| --- | ---: | --- |
| Flask dashboard | 4 | Read-only pages, receipt errors, control limits and static export |
| Solidity | 14 | Supply, accounting, signatures, expiry, replay, refunds and failed withdrawals |
| Python worker and protocol | 14 | Deterministic output, input limits, funded terms, message framing and network checks |
| Python end-to-end | 2 | Two worker payments and a single job that writes a verified image |
| **Local total** | **34** | **All passed on Linux with Python 3.12 and Foundry 1.7.1** |

Two Solidity tests each use 256 randomized inputs. These iterations are included in the 14 Solidity tests. These checks ran on Linux. The macOS setup has not been tested on Apple Silicon.

<details>
<summary>Optional Base Sepolia fork test</summary>

```sh
sh scripts/check.sh --sepolia
```

This repeats the local suite and checks the Base Sepolia chain ID, latest block, test USDC contract code and decimals through a public RPC endpoint. Forge then uses a local fork to simulate a 100-unit balance. It settles an 80-unit job, pays 72 units to the worker and refunds a separate expired 20-unit job. This is an integration test with synthetic output. All balance changes stay on the local fork.

The additional fork test passed at block 73,007,782 on 17 December 2026. It is excluded from the 34 local tests. Future runs depend on the availability of the public endpoint.

</details>

<details>
<summary>Optional browser-only export</summary>

```sh
site=$(python scripts/build_site.py)
python -m http.server 8080 --bind 127.0.0.1 --directory "$site"
```

Open the [static preview](http://127.0.0.1:8080/). It contains the HTML, CSS, JavaScript and logo. You can preview images, download a job and import a saved report through **Open receipt**. The static version has no miner or settlement backend. Stop the preview with **Ctrl + C**.

</details>

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `compute.html` or `local_cycle.py` is missing | Check `git branch --show-current`. Open the full experiment in its own folder using the setup commands. |
| `ModuleNotFoundError` | Activate `.venv` in the current terminal and run `python -m pip install -r requirements.txt -r compute/requirements.txt` from the project folder. |
| `forge` or `anvil` is missing | Finish the Foundry installation, open a new terminal and check both version commands. |
| Solidity imports or contract artifacts are missing | Check `compute/lib/` for both pinned libraries. Run `forge build` inside `compute/`. |
| Dashboard does not open | Keep `python server.py` running. Use port 8765. If the port is busy, check for a previous server in another terminal. |
| Empty or old receipts | Confirm the command finished successfully, check the report timestamp and click **Refresh**. A browser preview alone does not generate a receipt. |
| `FileExistsError` when saving a PGM | Use a new filename such as `result-2.pgm`. |
| CPU temperature unavailable | The machine has no supported sensor reading. This is independent of hash rate and job verification. |
| Optional fork test times out | Run `sh scripts/check.sh` for the local suite. The extra test requires an available public RPC endpoint. |

## Scope and conclusion

The experiment demonstrates that a local program can bind a payment to a specific job, compare independently computed outputs and distribute a fixed deposit once. Repeating a calculation makes errors easier to detect but consumes extra CPU time. Running several processes on one laptop also leaves them under the same operator's control.

CR Wallet shows local mining points. CR Explorer lists recent blocks, and CR Node shows the local chain height, validation status and peer count. There is no public peer discovery. CR Swap, public liquidity, persistent wallet custody, decentralized hosting and production deployment are outside the completed project. Historical design and roadmap files describe earlier proposals. No further development or launch is planned.

The software has no independent security audit. Saved receipt JSON can be edited and serves only as a demonstration record. Use non-sensitive sample data and test assets only. Keep generated files, credentials and wallet material out of Git.

See the [project milestones](docs/roadmap.md) for the final scope and the [protocol notes](docs/protocol.md) for the trust assumptions. Individual files retain their license notices. No project-wide license has been specified.

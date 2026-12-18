# Project milestones and design notes

**Academic project completed.** The proposal sections describe ideas that were outside the scope of the experiment. No public deployment or further development is planned.

Recorded 17 December 2026. The [v0.5 design](compute-network-v05.md) records the original proposal. The [current protocol](protocol.md) describes the working prototype and its trust boundaries.

## Completed locally

- [x] Keep CR MINER v0.4 separate. CPU work is opt-in, with telemetry, local validation and a demo ledger.
- [x] Create CRToken with one 100 million CR issuance and ordinary ERC-20 transfers. Preserve the single-verifier payment demo and JSON-RPC timestamp fix.
- [x] Add signed receipts for a worker and two of three fixed verifier accounts. Support permissionless relay, payment withdrawal and deadline refunds. The founder can receive a fee without taking action.
- [x] Run two local worker processes, two independent verifier processes and two image operations. Confirm customer funding, each recipient's token balance change and an empty escrow after withdrawal.
- [x] Add browser previews, job export, PGM output, receipt inspection and a four-file static export.
- [x] Check Base Sepolia through read-only RPC and exercise test USDC settlement and refund on a local fork.

## Proposed multi-host trial

- Run a CR Node on each of two separate test machines. Use an established authenticated transport such as libp2p, explicit bootstrap peers and versioned signed offers. Bind offers to a chain, escrow, job ID, price, worker, nonce, limits and deadline.
- Verify known escrow code and payment token before accepting work. Add per-peer resource budgets, OS isolation and a cancellation path. Test stalled connections and malformed frames.
- Persist accepted job IDs, handle restarts and chain reorganizations, and make settlement retries idempotent. Measure time, memory, energy and verification cost on an 8 GB M3 laptop.
- Demonstrate independent verifier operation, failover to the third seat, evidence retention, correct output delivery, refunds after disconnects and relay without any founder service.

## Proposed Base Sepolia pilot

- Isolate test-only signer custody. Review the fixed committee, treasury, reserve allocation and fee recipients. Require explicit chain and contract checks in every transaction path.
- Test missing data, collusion, self-dealing, key loss, escrow accounting, dispute handling and token restrictions. Resolve release-blocking findings before accepting untrusted participants.
- Use free test gas only. Verify and record deployed contract addresses, chain, source, parameters and bytecode. Publish reproducible examples of paid and refunded test jobs. No public contracts have been deployed by this work.
- Add CR Wallet using external wallet signing, CR Explorer using verified events and CR Node health using measured peers. Test the static site on IPFS with independent pins and content verification.

## Commercial questions outside the project scope

- Compare useful customer workloads against direct execution, including verification, transfer and gas costs. Confirm paid demand before treating the current 1% founder allocation as sustainable.
- Model a finite, vested CR reserve and capped incentives for eligible customer-funded work. No extra minting. Set rules against self-funded reward extraction.
- Design governance, verifier replacement, censorship resistance, operational recovery and an exit path independent of the founder.
- Evaluate CR Swap with test assets, quoted routes for ETH/WETH, USDC and approved pairs, explicit allowances, deadlines, price impact and slippage limits. No liquidity or listing is assumed.
- Complete independent audit, remediation, retesting and relevant legal review. Mainnet, real funds, paid services and liquidity require separate explicit authorization.

## Dashboard and documentation

On 18 December 2026, the dashboard was updated to show local chain status, mining points and settlement receipts. The [setup guide](../README.md#setup-in-vs-code) includes a screenshot of the working demo and a two-pixel example.

## Validation record

On 17 December 2026, `sh scripts/check.sh --sepolia` passed 14 local Solidity tests, including two fuzz tests at 256 runs each, 20 Python tests including two end-to-end Anvil cycles, and one separate fork test at Base Sepolia block 73,007,782. That fork paid 72 test USDC to the worker from an 80-unit job and refunded a separate 20-unit job. The test balance was simulated locally.

The original Anvil demo also paid 90 test CR twice on consecutive jobs. Chromium checks at desktop and phone widths compared browser preview pixels with the Python worker, exercised file download and receipt import, checked invalid reports and verified the static build made no API requests. These are development checks on Linux. Apple Silicon, public networking, public settlement and IPFS availability remain unverified.

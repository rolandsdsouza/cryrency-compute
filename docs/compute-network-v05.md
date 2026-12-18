# Cryrency Compute — proposed v0.5 architecture

Status: design only; no mainnet deployment, no real funds, no production security claims.

## Goal
A permissionless compute marketplace with ERC-20 CR on Base, preserving the v0.4 local SHA-256 demo separately. Workers explicitly opt in to execute bounded useful tasks. Ethereum consensus is not mined by workers.

## MVP
Start on local EVM and Base Sepolia. Fixed supply candidate 100 million CR, no transfer tax, no unrestricted minting. Use OpenZeppelin ERC20 and vesting. Separate USDC job escrow from CR incentive reserve. No real funds until independent review.

## Peer protocol
Use libp2p authenticated peer identities, discovery and signed job offers. Jobs include chain ID, escrow ID, task type/version, input digest, resource limits, deadline and nonce. Start with deterministic integer image transforms on public non-sensitive data. No arbitrary executable payloads, shell access or customer secrets. Sandbox workers, enforce CPU/memory/time limits and explicit consent. Store inputs and outputs off-chain by digest; availability requires online peers.

## Verification
MVP uses independent re-execution and explicitly trusted testnet verifier quorum; not trustless. Prevent replay and duplicate settlement. Production requires Sybil-resistant assignment, dispute resolution, verifier incentives and independently reviewed proof or challenge scheme. Never assume matching outputs from identities alone establish correctness.

## Settlement
Customer funds escrow in test USDC; contract records job, deadline and agreed price. Verified completion allows permissionless finalization, with pull withdrawals; expiry refunds uncompleted jobs. Proposed split 90% worker, 5% verification, 4% treasury, 1% founder, subject to testing and approval. CR bonuses from finite pre-funded reserve, bounded per epoch and only for eligible verified paid jobs; no perpetual emissions or rewards for idle time. Self-dealing resistance required. Smart contracts require external transactions and gas; automation is not guaranteed.

## Trading
After audit and legal review, consider CR/USDC or CR/WETH liquidity on a supported DEX. No listing guarantee, no price promises. Native ETH swaps use wrapping/routing; gas applies. No liquidity provision or deployment authorized by this design.

## Milestones
1. Local contract tests: supply, escrow, refunds, replay, authorization, accounting invariants.
2. Two-worker local P2P test and deterministic tasks; reject malicious inputs.
3. Testnet settlement and dashboard, explicit test-token labeling.
4. Independent security review, economics and legal review; evaluate paid pilot demand.
5. Only then consider mainnet and liquidity.

## Open decisions
Final supply and allocation, verifier trust model, service fees, governance and emergency controls, legal jurisdiction, paid customer demand. Founder-independent operation is a goal, not a current capability. Network needs active peers, funding, gas and maintenance.
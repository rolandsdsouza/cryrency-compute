# CR Compute v0.6 protocol and security limits

## Local execution

A customer funds one worker address, task commitment, amount and deadline. The coordinator reads the job ID from the confirmed escrow event. Each worker and verifier reads the chain separately, checks the assigned worker, open state, price, input commitment and deadline before computation, then checks the contract receipt digest before releasing a signature.

Workers and verifiers are separate Python processes on one host. Each worker has a direct socket pair to each verifier. The coordinator sends the input only to its assigned worker. The worker sends that input, raw output and signature to both verifiers. Each verifier recomputes the output using a separate implementation, checks every byte and recovers the worker address. The coordinator also verifies the output before it relays the signatures. No founder signature is used.

Socket frames use a four-byte unsigned big-endian length followed by exactly that many bytes. Maximum lengths are 256 bytes for control assignments, 2,000,000 for job JSON, 262,144 for raw output and 65 for a signature. Sockets time out after 45 seconds of inactivity per operation. There is no public peer listener. Never forward local sockets or unlocked RPC to the internet.

## Canonical work

UTF-8 JSON must contain exactly `type`, `width`, `height` and `pixels`. Duplicate fields, booleans in numeric fields, floats, unknown operations and extra fields are rejected. Dimensions are integers from 1 through 512. Pixels are a row-major array of width × height integers in [0, 255].

- `invert-gray-v1` returns 255 minus each pixel.
- `sobel-gray-v1` writes a zero outer border. The horizontal kernel has rows [-1,0,1], [-2,0,2], [-1,0,1]. The vertical kernel is its transpose. Each interior output is min(255, |Gx| + |Gy|). Images smaller than three pixels in either dimension yield all zeros.
- The task commitment is Ethereum Keccak-256 of validated JSON with sorted keys and no whitespace, encoded as ASCII. The output commitment is SHA-256 over raw output bytes. Dimensions and operation are bound through the task field.

## Signatures and accounting

QuorumEscrow uses [OpenZeppelin EIP712 and ECDSA](https://docs.openzeppelin.com/contracts/5.x/api/utils/cryptography). The [EIP-712](https://eips.ethereum.org/EIPS/eip-712) domain has name `Cryrency Compute`, version `1`, current chain ID and the escrow address. The exact type string is

```text
Receipt(uint256 jobId,address customer,address worker,bytes32 task,uint256 amount,uint64 deadline,bytes32 result)
```

One worker signature and two distinct registered verifier signatures are required. The three committee addresses are fixed at construction. They cannot also be the treasury or founder, or act as customer or worker on this escrow. One seat is a standby in the demo. The prototype uses ordinary ECDSA accounts. Contract wallet signatures are unsupported. Neither founder nor treasury has an administrative override.

Only an open job can settle, with a nonzero result strictly before its deadline. From the deadline onward anyone may refund an open job to the customer. Terminal states reject further settlement and refunds. The chain, contract, ID and terms bind the receipt. Identical forks or a chain reset at the same ID and contract address can invalidate assumptions about uniqueness. The disposable demo rotates addresses each run.

The escrow credits 5% verification, 4% treasury and 1% founder, rounding each fee down in base units. The worker gets the remainder. The higher numeric verifier address gets any odd base unit from the verifier split. Minimum job size is 100 base units, a technical floor only. `withdraw()` claims the caller's credit. `withdrawFor(recipient)` lets a relayer cover gas while always paying the credited recipient. A failed transfer reverts the credit change. Refunds and withdrawals require transactions.

## Trust and release risks

| Risk | Existing control | Remaining work |
| --- | --- | --- |
| Dishonest operators | Distinct signers and deterministic re-execution | One operator can own many addresses. A worker and two colluding verifiers can approve false output. Develop independent assignment, disputes and stronger proofs. |
| Liveness | Permissionless relay and expiry refund | Two unavailable verifiers can block payment. No rotation or protection against withholding near expiry. |
| Delivery | Demo customer checks the output | The contract cannot prove the customer obtained it. Design retrievability and fair delivery. |
| Costly work | Small integer tasks, frame bounds and no executable payloads | Add OS isolation, CPU and memory quotas, absolute deadlines, rate limits and pricing before accepting unknown peers. |
| Payment accounting | Exact incoming balance delta, SafeERC20, guarded withdrawals and fuzz tests | Use only reviewed tokens. Transfer fees, rebasing, blocked accounts, pauses and upgrades can affect withdrawals. A fork test is a snapshot. |
| Identity and privacy | Ephemeral signing keys and no browser wallet access | Separate hosts and durable test-only signer custody are needed. A local report is editable. Treat images, hashes and metadata as potentially sensitive. |
| Economics | Fixed supply and explicit customer-funded fees | No anti-self-dealing scheme, reserve release policy or sustainable demand evidence. Re-execution costs more CPU than doing each job once. |

The v0.5 ComputeEscrow allows a lone verifier to authorize any nonzero result. It exists for compatibility only. No audit or commercial readiness is implied.

## Network references

[Base configuration](https://docs.base.org/get-started/connect-to-base) lists Base Sepolia as chain 84532. The fork uses [Circle's test USDC address](https://developers.circle.com/stablecoins/usdc-contract-addresses) `0x036CbD53842c5426634e7929541eC2318f3dCF7e`. Recheck the address, chain, code and implementation before a future testnet deployment. The application sends transactions only to local Anvil on chain 31337.

// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {ECDSA} from "@openzeppelin/contracts/utils/cryptography/ECDSA.sol";
import {EIP712} from "@openzeppelin/contracts/utils/cryptography/EIP712.sol";
import {EscrowBase} from "./EscrowBase.sol";

/// @notice Local/testnet experiment. Two of three fixed EOAs attest computation.
/// Signatures authorize payouts. They do not prove correctness or delivery.
contract QuorumEscrow is EscrowBase, EIP712 {
    bytes32 private constant RECEIPT_TYPEHASH = keccak256(
        "Receipt(uint256 jobId,address customer,address worker,bytes32 task,uint256 amount,uint64 deadline,bytes32 result)"
    );
    mapping(address => bool) public isVerifier;
    event VerifierRegistered(address indexed signer);
    event Attested(uint256 indexed id, address indexed first, address indexed second);

    constructor(IERC20 p, address[3] memory committee, address t, address f)
        EscrowBase(p, t, f)
        EIP712("Cryrency Compute", "1")
    {
        require(t != f, "overlapping fees");
        for (uint256 i; i < committee.length; ++i) {
            address v = committee[i];
            require(v != address(0) && v != t && v != f && !isVerifier[v], "invalid verifier");
            isVerifier[v] = true;
            emit VerifierRegistered(v);
        }
    }

    function _checkParticipants(address customer, address worker) internal view override {
        require(!isVerifier[customer] && !isVerifier[worker], "verifier conflict");
    }

    function receiptDigest(uint256 id, bytes32 result) public view returns (bytes32) {
        Job storage j = _open(id);
        return _hashTypedDataV4(
            keccak256(abi.encode(RECEIPT_TYPEHASH, id, j.customer, j.worker, j.task, j.amount, j.deadline, result))
        );
    }

    /// @notice Submit a worker receipt and two distinct committee signatures in either order.
    function settle(uint256 id, bytes32 result, bytes calldata workerSig, bytes calldata a, bytes calldata b)
        external
        nonReentrant
    {
        bytes32 digest = receiptDigest(id, result);
        require(ECDSA.recover(digest, workerSig) == jobs[id].worker, "wrong worker");
        address first = ECDSA.recover(digest, a);
        address second = ECDSA.recover(digest, b);
        require(first != second && isVerifier[first] && isVerifier[second], "no quorum");
        if (first > second) (first, second) = (second, first);
        _pay(id, result, first, second);
        emit Attested(id, first, second);
    }
}

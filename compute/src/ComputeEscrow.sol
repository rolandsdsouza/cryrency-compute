// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {EscrowBase} from "./EscrowBase.sol";

/// @notice Legacy local demo. One trusted account can approve any result.
contract ComputeEscrow is EscrowBase {
    address public immutable verifier;

    constructor(IERC20 p, address v, address t, address f) EscrowBase(p, t, f) {
        require(v != address(0), "zero address");
        verifier = v;
    }

    function settle(uint256 id, bytes32 result) external nonReentrant {
        require(msg.sender == verifier && result != bytes32(0), "invalid verification");
        _pay(id, result, verifier, verifier);
    }
}

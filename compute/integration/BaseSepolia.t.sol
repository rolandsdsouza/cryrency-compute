// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import {Test} from "forge-std/Test.sol";
import {IERC20Metadata} from "@openzeppelin/contracts/token/ERC20/extensions/IERC20Metadata.sol";
import {QuorumEscrow} from "../src/QuorumEscrow.sol";

/// @notice Optional local fork of Base Sepolia. No signing wallet or broadcast.
contract BaseSepoliaTest is Test {
    IERC20Metadata constant USDC = IERC20Metadata(0x036CbD53842c5426634e7929541eC2318f3dCF7e);
    address customer = makeAddr("fork customer");
    address treasury = makeAddr("fork treasury");
    address founder = makeAddr("fork founder");
    address worker;
    uint256 workerKey;
    address[3] committee;
    uint256[2] keys;
    QuorumEscrow escrow;

    function setUp() public {
        vm.createSelectFork("https://sepolia.base.org");
        require(block.chainid == 84532 && USDC.decimals() == 6, "wrong test network or token");
        emit log_named_uint("Base Sepolia fork block", block.number);
        (worker, workerKey) = makeAddrAndKey("fork worker");
        (committee[0], keys[0]) = makeAddrAndKey("fork verifier one");
        (committee[1], keys[1]) = makeAddrAndKey("fork verifier two");
        committee[2] = makeAddr("fork standby");
        escrow = new QuorumEscrow(USDC, committee, treasury, founder);
        // Forge changes the balance only in the in-memory fork.
        deal(address(USDC), customer, 100e6);
        vm.prank(customer);
        USDC.approve(address(escrow), 100e6);
    }

    function _signature(uint256 key, bytes32 digest) private pure returns (bytes memory) {
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(key, digest);
        return abi.encodePacked(r, s, v);
    }

    function testTestUsdcSettlementAndExpiry() public {
        uint64 end = uint64(block.timestamp + 600);
        vm.startPrank(customer);
        uint256 id = escrow.create(worker, keccak256("sample"), 80e6, end);
        uint256 other = escrow.create(worker, keccak256("timeout"), 20e6, end);
        vm.stopPrank();
        bytes32 result = sha256("local fork output");
        bytes32 digest = escrow.receiptDigest(id, result);
        escrow.settle(
            id, result, _signature(workerKey, digest), _signature(keys[0], digest), _signature(keys[1], digest)
        );
        escrow.withdrawFor(worker);
        escrow.withdrawFor(committee[0]);
        escrow.withdrawFor(committee[1]);
        escrow.withdrawFor(treasury);
        escrow.withdrawFor(founder);
        vm.warp(end);
        escrow.refund(other);
        escrow.withdrawFor(customer);
        assertEq(USDC.balanceOf(worker), 72e6);
        assertEq(USDC.balanceOf(committee[0]), 2e6);
        assertEq(USDC.balanceOf(committee[1]), 2e6);
        assertEq(USDC.balanceOf(treasury), 3_200_000);
        assertEq(USDC.balanceOf(founder), 800_000);
        assertEq(USDC.balanceOf(customer), 20e6);
        assertEq(USDC.balanceOf(address(escrow)), 0);
    }
}

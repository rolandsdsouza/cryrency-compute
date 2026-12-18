// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import {Test} from "forge-std/Test.sol";
import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {CRToken} from "../src/CRToken.sol";
import {QuorumEscrow} from "../src/QuorumEscrow.sol";

contract DeductingToken is ERC20 {
    constructor() ERC20("Fee test", "FEE") {
        _mint(msg.sender, 1000);
    }

    function transferFrom(address from, address to, uint256 amount) public override returns (bool) {
        return super.transferFrom(from, to, amount - 1);
    }
}

contract WithdrawalTestToken is ERC20 {
    bool public blocked = true;
    bool public nestedWithdrawal;

    constructor() ERC20("Withdrawal test", "TEST") {
        _mint(msg.sender, 1000);
    }

    function unblock() external {
        blocked = false;
    }

    function transfer(address to, uint256 amount) public override returns (bool) {
        if (blocked) return false;
        // Try paying another credited address while the outer withdrawal runs.
        QuorumEscrow caller = QuorumEscrow(msg.sender);
        if (to != caller.founder()) {
            try caller.withdrawFor(caller.founder()) {
                nestedWithdrawal = true;
            } catch {}
        }
        return super.transfer(to, amount);
    }
}

contract QuorumTest is Test {
    QuorumEscrow escrow;
    CRToken token;
    address[3] committee;
    address treasury = makeAddr("treasury");
    address founder = makeAddr("founder");
    address relayer = makeAddr("relayer");
    address worker;
    uint256 workerKey;
    uint256[3] keys;
    bytes32 constant TASK = keccak256("task");
    bytes32 immutable RESULT = sha256("result");
    uint64 deadline;

    function setUp() public {
        (worker, workerKey) = makeAddrAndKey("worker");
        for (uint256 i; i < 3; i++) {
            (committee[i], keys[i]) = makeAddrAndKey(vm.toString(i));
        }
        token = new CRToken(address(this));
        escrow = new QuorumEscrow(token, committee, treasury, founder);
        token.approve(address(escrow), type(uint256).max);
        deadline = uint64(block.timestamp + 100);
    }

    function _sign(uint256 key, bytes32 digest) private pure returns (bytes memory) {
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(key, digest);
        return abi.encodePacked(r, s, v);
    }

    function _sigs(uint256 id, bytes32 result) private view returns (bytes memory, bytes memory, bytes memory) {
        bytes32 digest = escrow.receiptDigest(id, result);
        return (_sign(workerKey, digest), _sign(keys[0], digest), _sign(keys[2], digest));
    }

    function _create() private returns (uint256) {
        return escrow.create(worker, TASK, 1000, deadline);
    }

    function testRelayerCannotRedirectWithdrawOrSettleTwice() public {
        uint256 id = _create();
        (bytes memory w, bytes memory a, bytes memory b) = _sigs(id, RESULT);
        vm.startPrank(relayer);
        escrow.settle(id, RESULT, w, b, a);
        assertEq(escrow.credit(committee[0]), 25);
        assertEq(escrow.credit(committee[1]), 0);
        assertEq(escrow.credit(committee[2]), 25);
        assertEq(escrow.credit(founder), 10);
        assertEq(escrow.credit(treasury), 40);
        escrow.withdrawFor(worker);
        assertEq(token.balanceOf(worker), 900);
        assertEq(token.balanceOf(relayer), 0);
        vm.expectRevert("no credit");
        escrow.withdrawFor(worker);
        vm.expectRevert("not open");
        escrow.settle(id, RESULT, w, a, b);
        vm.warp(deadline);
        vm.expectRevert("not refundable");
        escrow.refund(id);
        vm.stopPrank();
    }

    function testNoDuplicateOutsideOrMissingVotes() public {
        uint256 id = _create();
        (bytes memory w, bytes memory a, bytes memory b) = _sigs(id, RESULT);
        vm.expectRevert("no quorum");
        escrow.settle(id, RESULT, w, a, a);
        vm.expectRevert("no quorum");
        escrow.settle(id, RESULT, w, a, w);
        vm.expectRevert("wrong worker");
        escrow.settle(id, RESULT, a, a, b);
        vm.expectRevert();
        escrow.settle(id, RESULT, w, a, "");
        (w, a, b) = _sigs(id, 0);
        vm.expectRevert("empty result");
        escrow.settle(id, 0, w, a, b);
        assertEq(escrow.credit(worker), 0);
    }

    function testSignaturesBindResultJobChainAndContract() public {
        uint256 id = _create();
        (bytes memory w, bytes memory a, bytes memory b) = _sigs(id, RESULT);
        vm.expectRevert("wrong worker");
        escrow.settle(id, bytes32(uint256(1)), w, a, b);
        (bytes memory otherWorkerSig,,) = _sigs(id, TASK);
        vm.expectRevert("no quorum");
        escrow.settle(id, TASK, otherWorkerSig, a, b);
        uint256 next = _create();
        vm.expectRevert("wrong worker");
        escrow.settle(next, RESULT, w, a, b);
        QuorumEscrow other = new QuorumEscrow(token, committee, treasury, founder);
        token.approve(address(other), 1000);
        other.create(worker, TASK, 1000, deadline);
        vm.expectRevert("wrong worker");
        other.settle(id, RESULT, w, a, b);
        vm.chainId(block.chainid + 1);
        vm.expectRevert("wrong worker");
        escrow.settle(id, RESULT, w, a, b);
    }

    function testDeadlineRefundIsExclusiveAndPermissionless() public {
        uint256 id = _create();
        (bytes memory w, bytes memory a, bytes memory b) = _sigs(id, RESULT);
        vm.warp(deadline - 1);
        vm.expectRevert("not refundable");
        escrow.refund(id);
        vm.warp(deadline);
        vm.startPrank(relayer);
        vm.expectRevert("not open");
        escrow.settle(id, RESULT, w, a, b);
        escrow.refund(id);
        vm.expectRevert("not refundable");
        escrow.refund(id);
        vm.expectRevert("not open");
        escrow.settle(id, RESULT, w, a, b);
        vm.stopPrank();
        escrow.withdraw();
        assertEq(token.balanceOf(address(this)), token.SUPPLY());
    }

    function testInvalidJobDoesNotMoveTokens() public {
        vm.expectRevert("invalid job");
        escrow.create(worker, TASK, 99, deadline);
        vm.expectRevert("invalid job");
        escrow.create(address(this), TASK, 100, deadline);
        vm.expectRevert("invalid job");
        escrow.create(worker, 0, 100, deadline);
        vm.expectRevert("invalid job");
        escrow.create(worker, TASK, 100, uint64(block.timestamp));
        vm.expectRevert("verifier conflict");
        escrow.create(committee[1], TASK, 100, deadline);
        vm.prank(committee[1]);
        vm.expectRevert("verifier conflict");
        escrow.create(worker, TASK, 100, deadline);
        vm.expectRevert("not refundable");
        escrow.refund(0);
        assertEq(escrow.nextId(), 0);
        assertEq(token.balanceOf(address(escrow)), 0);
    }

    function testInvalidCommittee() public {
        committee[1] = committee[0];
        vm.expectRevert("invalid verifier");
        new QuorumEscrow(token, committee, treasury, founder);
        committee[1] = founder;
        vm.expectRevert("invalid verifier");
        new QuorumEscrow(token, committee, treasury, founder);
        committee[1] = address(0);
        vm.expectRevert("invalid verifier");
        new QuorumEscrow(token, committee, treasury, founder);
    }

    function testBlockedWithdrawalRetainsCreditAndCallbackCannotWithdraw() public {
        WithdrawalTestToken payment = new WithdrawalTestToken();
        QuorumEscrow other = new QuorumEscrow(payment, committee, treasury, founder);
        payment.approve(address(other), 1000);
        uint256 id = other.create(worker, TASK, 1000, deadline);
        bytes32 digest = other.receiptDigest(id, RESULT);
        other.settle(id, RESULT, _sign(workerKey, digest), _sign(keys[0], digest), _sign(keys[1], digest));
        vm.expectRevert();
        other.withdrawFor(worker);
        assertEq(other.credit(worker), 900);
        payment.unblock();
        other.withdrawFor(worker);
        assertFalse(payment.nestedWithdrawal());
        assertEq(payment.balanceOf(worker), 900);
        assertEq(other.credit(founder), 10);
        other.withdrawFor(founder);
        assertEq(payment.balanceOf(founder), 10);
    }

    function testShortDepositRollsBack() public {
        DeductingToken fee = new DeductingToken();
        QuorumEscrow other = new QuorumEscrow(fee, committee, treasury, founder);
        fee.approve(address(other), 1000);
        vm.expectRevert("unsupported payment token");
        other.create(worker, TASK, 1000, deadline);
        assertEq(other.nextId(), 0);
        assertEq(fee.balanceOf(address(this)), 1000);
    }

    function testFuzzNoTransferTax(uint256 amount) public {
        amount = bound(amount, 0, token.SUPPLY());
        assertTrue(token.transfer(worker, amount));
        assertEq(token.balanceOf(worker), amount);
        assertEq(token.totalSupply(), 100_000_000 ether);
        assertEq(token.balanceOf(address(this)), token.totalSupply() - amount);
    }

    function testFuzzConservationAcrossJobs(uint256 amount) public {
        uint256 refundId = _create();
        amount = bound(amount, 100, token.SUPPLY() - 1000);
        uint256 id = escrow.create(worker, TASK, amount, deadline);
        (bytes memory w, bytes memory a, bytes memory b) = _sigs(id, RESULT);
        escrow.settle(id, RESULT, w, a, b);
        vm.warp(deadline);
        escrow.refund(refundId);
        uint256 v = escrow.credit(committee[0]) + escrow.credit(committee[2]);
        assertEq(v, amount * 5 / 100);
        assertEq(escrow.credit(treasury), amount * 4 / 100);
        assertEq(escrow.credit(founder), amount / 100);
        assertEq(escrow.credit(worker), amount - v - amount * 4 / 100 - amount / 100);
        escrow.withdrawFor(worker);
        escrow.withdrawFor(committee[0]);
        escrow.withdrawFor(committee[2]);
        escrow.withdrawFor(treasury);
        escrow.withdrawFor(founder);
        assertEq(token.balanceOf(address(escrow)), 1000);
        escrow.withdraw();
        assertEq(token.balanceOf(address(escrow)), 0);
        assertEq(token.balanceOf(address(this)), token.SUPPLY() - amount);
    }
}

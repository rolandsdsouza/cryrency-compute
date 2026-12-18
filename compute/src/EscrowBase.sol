// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {SafeERC20} from "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";
import {ReentrancyGuard} from "@openzeppelin/contracts/utils/ReentrancyGuard.sol";
import {Math} from "@openzeppelin/contracts/utils/math/Math.sol";

/// @dev Only use a reviewed, exact-transfer, non-rebasing test token.
abstract contract EscrowBase is ReentrancyGuard {
    using SafeERC20 for IERC20;

    IERC20 public immutable payment;
    address public immutable treasury;
    address public immutable founder;
    uint256 public nextId;

    enum State {
        Open,
        Paid,
        Refunded
    }

    struct Job {
        address customer;
        address worker;
        bytes32 task;
        uint256 amount;
        uint64 deadline;
        State state;
    }

    mapping(uint256 => Job) public jobs;
    mapping(address => uint256) public credit;

    event Created(uint256 indexed id, address indexed customer, address indexed worker, bytes32 task, uint256 amount);
    event Settled(uint256 indexed id, bytes32 result);
    event Refunded(uint256 indexed id);
    event Withdrawn(address indexed recipient, uint256 amount);

    constructor(IERC20 p, address t, address f) {
        require(address(p).code.length > 0 && t != address(0) && f != address(0), "invalid configuration");
        payment = p;
        treasury = t;
        founder = f;
    }

    function create(address worker, bytes32 task, uint256 amount, uint64 deadline)
        external
        nonReentrant
        returns (uint256 id)
    {
        require(
            worker != address(0) && worker != msg.sender && worker != address(this) && task != bytes32(0)
                && amount >= 100 && deadline > block.timestamp,
            "invalid job"
        );
        _checkParticipants(msg.sender, worker);
        id = ++nextId;
        jobs[id] = Job(msg.sender, worker, task, amount, deadline, State.Open);
        uint256 beforeBalance = payment.balanceOf(address(this));
        payment.safeTransferFrom(msg.sender, address(this), amount);
        require(payment.balanceOf(address(this)) - beforeBalance == amount, "unsupported payment token");
        emit Created(id, msg.sender, worker, task, amount);
    }

    function _checkParticipants(address customer, address worker) internal view virtual {}

    function _open(uint256 id) internal view returns (Job storage j) {
        j = jobs[id];
        require(j.customer != address(0) && j.state == State.Open && block.timestamp < j.deadline, "not open");
    }

    /// @dev 90/5/4/1 with percentage rounding remainder to worker.
    /// The single-verifier demo supplies the same payee twice.
    function _pay(uint256 id, bytes32 result, address first, address second) internal {
        Job storage j = _open(id);
        require(result != 0, "empty result");
        j.state = State.Paid;
        uint256 v = Math.mulDiv(j.amount, 5, 100);
        uint256 t = Math.mulDiv(j.amount, 4, 100);
        uint256 f = j.amount / 100;
        credit[first] += v / 2;
        credit[second] += v - v / 2;
        credit[treasury] += t;
        credit[founder] += f;
        credit[j.worker] += j.amount - v - t - f;
        emit Settled(id, result);
    }

    function refund(uint256 id) external nonReentrant {
        Job storage j = jobs[id];
        require(j.customer != address(0) && j.state == State.Open && block.timestamp >= j.deadline, "not refundable");
        j.state = State.Refunded;
        credit[j.customer] += j.amount;
        emit Refunded(id);
    }

    function withdraw() external {
        withdrawFor(msg.sender);
    }

    /// @notice Anyone may cover gas. The payee cannot be redirected.
    function withdrawFor(address recipient) public nonReentrant {
        uint256 amount = credit[recipient];
        require(amount > 0, "no credit");
        credit[recipient] = 0;
        payment.safeTransfer(recipient, amount);
        emit Withdrawn(recipient, amount);
    }
}

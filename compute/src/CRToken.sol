// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;
import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
contract CRToken is ERC20 {
    uint256 public constant SUPPLY = 100_000_000 ether;
    constructor(address reserve) ERC20("Cryrency", "CR") {
        require(reserve != address(0), "zero reserve");
        _mint(reserve, SUPPLY);
    }
}

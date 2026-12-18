// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;
import "forge-std/Test.sol";
import "../src/CRToken.sol";
import "../src/ComputeEscrow.sol";
contract ComputeTest is Test {
    CRToken token;
    ComputeEscrow escrow;
    address worker=address(11);
    address verifier=address(12);
    address treasury=address(13);
    address founder=address(14);
    function setUp() public {
        token=new CRToken(address(this));
        escrow=new ComputeEscrow(token,verifier,treasury,founder);
        token.approve(address(escrow),type(uint256).max);
    }
    function testSupply() public view {
        assertEq(token.totalSupply(),100_000_000 ether);
    }
    function testSettlement() public {
        uint256 id=escrow.create(worker,keccak256("task"),1000,uint64(block.timestamp+100));
        vm.prank(verifier);
        escrow.settle(id,keccak256("result"));
        assertEq(escrow.credit(worker),900);
        assertEq(escrow.credit(verifier),50);
        assertEq(escrow.credit(treasury),40);
        assertEq(escrow.credit(founder),10);
        vm.prank(worker);
        escrow.withdraw();
        assertEq(token.balanceOf(worker),900);
        vm.prank(verifier);
        vm.expectRevert();
        escrow.settle(id,keccak256("result"));
    }
    function testRefund() public {
        uint256 id=escrow.create(worker,keccak256("task"),1000,uint64(block.timestamp+100));
        vm.warp(block.timestamp+100);
        escrow.refund(id);
        assertEq(escrow.credit(address(this)),1000);
        escrow.withdraw();
        assertEq(token.balanceOf(address(escrow)),0);
    }
    function testUnauthorizedSettlement() public {
        uint256 id=escrow.create(worker,keccak256("task"),1000,uint64(block.timestamp+100));
        vm.expectRevert();
        escrow.settle(id,keccak256("result"));
    }
}

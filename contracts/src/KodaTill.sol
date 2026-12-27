// SPDX-License-Identifier: MIT
pragma solidity >=0.8.26;

interface IERC20 {
    function balanceOf(address who) external view returns (uint256);
}

/// @title The till of Koda: takes a payment for an order and passes it on at once.
/// @notice It has no owner, no switch and no balance. Nobody can change where the money goes,
///         and nothing is ever stored here that could be stolen.
contract KodaTill {
    /// @notice Where every payment goes.
    address payable public immutable treasury;

    /// @param order  the number of the order in the game
    /// @param token  what was paid with, the zero address for the chain's own coin
    /// @param amount what the treasury really received
    event Paid(bytes32 indexed order, address indexed payer, address indexed token, uint256 amount);

    error NoTreasury();
    error NothingPaid();
    error PaymentFailed();

    constructor(address payable treasury_) {
        if (treasury_ == address(0)) revert NoTreasury();
        treasury = treasury_;
    }

    /// @notice Pay an order with the chain's own coin.
    function payCoin(bytes32 order) external payable {
        if (msg.value == 0) revert NothingPaid();
        (bool ok, ) = treasury.call{value: msg.value}("");
        if (!ok) revert PaymentFailed();
        emit Paid(order, msg.sender, address(0), msg.value);
    }

    /// @notice Pay an order with a token. The till must be allowed to move the amount first.
    /// @dev Counts what arrived, so tokens that keep a fee can't pretend. Old tokens that return
    ///      nothing from transferFrom work as well.
    function payToken(bytes32 order, address token, uint256 amount) external {
        uint256 before = IERC20(token).balanceOf(treasury);
        (bool ok, bytes memory said) = token.call(abi.encodeWithSelector(0x23b872dd, msg.sender, treasury, amount));
        if (!ok || token.code.length == 0 || (said.length != 0 && !abi.decode(said, (bool)))) revert PaymentFailed();
        uint256 got = IERC20(token).balanceOf(treasury) - before;
        if (got == 0) revert NothingPaid();
        emit Paid(order, msg.sender, token, got);
    }
}

// SPDX-License-Identifier: MIT
pragma solidity >=0.8.26;

/// Play money and play prices for the test chain. Never deployed anywhere else.
contract TestToken {
    string public symbol;
    uint8 public immutable decimals;
    bool private immutable silent; // like USDT: returns nothing and wants an allowance set to zero first
    uint256 public immutable fee; // percent kept on every transfer
    mapping(address => uint256) public balanceOf;
    mapping(address => mapping(address => uint256)) public allowance;

    constructor(string memory s, uint8 d, bool silent_, uint256 fee_) { symbol = s; decimals = d; silent = silent_; fee = fee_; }

    function mint(address to, uint256 n) external { balanceOf[to] += n; }

    function approve(address who, uint256 n) external {
        require(!silent || n == 0 || allowance[msg.sender][who] == 0, "zero first");
        allowance[msg.sender][who] = n;
        _yes();
    }

    function transferFrom(address a, address b, uint256 n) external {
        allowance[a][msg.sender] -= n;
        balanceOf[a] -= n;
        balanceOf[b] += n - (n * fee) / 100;
        _yes();
    }

    function _yes() private view {
        if (silent) return;
        assembly { mstore(0, 1) return(0, 32) }
    }
}

contract TestFeed {
    int256 public price;
    uint256 public time;
    uint8 public constant decimals = 8;

    constructor(int256 p) { set(p, block.timestamp); }

    function set(int256 p, uint256 t) public { price = p; time = t; }

    function latestRoundData() external view returns (uint80, int256, uint256, uint256, uint80) { return (1, price, time, time, 1); }
}

contract Stubborn { // a treasury that refuses money
    receive() external payable { revert("no"); }
}

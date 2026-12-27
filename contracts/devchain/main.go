package main

import (
	"fmt"

	"github.com/ethereum/go-ethereum/crypto"
)

func main() {
	fmt.Println(crypto.Keccak256Hash([]byte("Paid(bytes32,address,address,uint256)")).Hex())
}

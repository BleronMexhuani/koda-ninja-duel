// Package chain reads payments and prices from a blockchain. It only ever reads:
// the server holds no key and can move nobody's money.
package chain

import (
	"bytes"
	"context"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"math/big"
	"net/http"
	"os"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"sync/atomic"
	"time"
)

// Selectors and the event of KodaTill, as contracts/build prints them. contracts/devchain checks them.
const (
	paidTopic   = "0x37db9851b6c9a32f8ddcf4734e6526de7c85268ef735f7883ea70dc8a39c9c85"
	latestRound = "0xfeaf968c"
	treasuryOf  = "0x61d027b3"
)

// Coin is something an order can be paid with.
type Coin struct {
	Symbol   string `json:"symbol"`
	Name     string `json:"name"`
	Address  string `json:"address"` // empty for the chain's own coin
	Decimals int    `json:"decimals"`
	Feed     string `json:"feed,omitempty"` // price in dollars; without one a coin counts as a dollar
	Digits   int    `json:"digits"`         // how many of its decimals a price shows
}

// Config is read from the file CRYPTO points at.
type Config struct {
	Name     string `json:"name"`      // as a player reads it
	ChainID  int64  `json:"chainId"`   // the number wallets know the network by
	RPC      string `json:"rpc"`       // where the server asks; stays on the server
	Wallet   string `json:"walletRpc"` // offered to wallets that don't know the network
	Explorer string `json:"explorer"`  // for links to a payment
	Till     string `json:"till"`      // the KodaTill contract
	Confirm  int64  `json:"confirm"`   // blocks on top of a payment before it counts
	EurFeed  string `json:"eurFeed"`   // dollars per euro
	MaxAge   int64  `json:"maxAge"`    // seconds after which a price is too old
	Test     bool   `json:"test"`      // play money
	Coins    []Coin `json:"coins"`
}

// Chain talks to one network.
type Chain struct {
	Config
	hc *http.Client
	n  atomic.Int64
}

// Errors a quote can end in.
var (
	ErrCoin   = errors.New("that coin is not accepted")
	ErrPrices = errors.New("prices can't be read right now, try again in a minute")
)

var addressRe = regexp.MustCompile(`^0x[0-9a-fA-F]{40}$`)

// Open reads the config and checks that the network and the contract are what it says.
func Open(ctx context.Context, file string) (*Chain, error) {
	raw, err := os.ReadFile(file)
	if err != nil {
		return nil, err
	}
	c := &Chain{hc: &http.Client{Timeout: 12 * time.Second}}
	d := json.NewDecoder(bytes.NewReader(raw))
	d.DisallowUnknownFields()
	if err := d.Decode(&c.Config); err != nil {
		return nil, fmt.Errorf("%s: %w", file, err)
	}
	if c.MaxAge == 0 {
		c.MaxAge = 26 * 3600 // price feeds report at least once a day
	}
	feeds := []string{c.Till, c.EurFeed}
	seen := map[string]bool{}
	for i := range c.Coins {
		x := &c.Coins[i]
		x.Address = strings.ToLower(x.Address)
		if x.Symbol == "" || seen[x.Symbol] || x.Decimals < 1 || x.Decimals > 30 || x.Digits < 0 || x.Digits > x.Decimals {
			return nil, fmt.Errorf("%s: coin %q is not described properly", file, x.Symbol)
		}
		seen[x.Symbol] = true
		if x.Address != "" {
			feeds = append(feeds, x.Address)
		} else if x.Feed == "" {
			return nil, fmt.Errorf("%s: %s needs a price feed", file, x.Symbol)
		}
		if x.Feed != "" {
			feeds = append(feeds, x.Feed)
		}
	}
	for _, a := range feeds {
		if !addressRe.MatchString(a) {
			return nil, fmt.Errorf("%s: %q is not an address", file, a)
		}
	}
	if len(c.Coins) == 0 {
		return nil, fmt.Errorf("%s: no coins", file)
	}
	var id string
	if err := c.call(ctx, &id, "eth_chainId"); err != nil {
		return nil, fmt.Errorf("chain does not answer: %w", err)
	}
	if n, err := number(id); err != nil || n != c.ChainID {
		return nil, fmt.Errorf("the node is on network %s, not %d", id, c.ChainID)
	}
	if t, err := c.Treasury(ctx); err != nil || t == "0x"+strings.Repeat("0", 40) {
		return nil, fmt.Errorf("no KodaTill at %s: %v", c.Till, err)
	}
	return c, nil
}

// Treasury is the address the till forwards to.
func (c *Chain) Treasury(ctx context.Context) (string, error) {
	w, err := c.read(ctx, c.Till, treasuryOf, 1)
	if err != nil {
		return "", err
	}
	return "0x" + hex.EncodeToString(w[0].FillBytes(make([]byte, 32))[12:]), nil
}

// Quote is a price in a coin that holds until a moment.
type Quote struct {
	Coin  Coin
	Units *big.Int
	Block int64
	Until time.Time
}

// QuoteTime is how long a price holds.
const QuoteTime = 15 * time.Minute

// Quote works out what an amount of euro cents costs in a coin right now.
func (c *Chain) Quote(ctx context.Context, cents int, symbol string) (*Quote, error) {
	i := slices.IndexFunc(c.Coins, func(x Coin) bool { return x.Symbol == symbol })
	if i < 0 {
		return nil, ErrCoin
	}
	x := c.Coins[i]
	eur, err := c.price(ctx, c.EurFeed)
	if err != nil {
		return nil, fmt.Errorf("%w (euro: %v)", ErrPrices, err)
	}
	one := big.NewInt(1e8)
	if x.Feed != "" {
		if one, err = c.price(ctx, x.Feed); err != nil {
			return nil, fmt.Errorf("%w (%s: %v)", ErrPrices, symbol, err)
		}
	}
	tip, err := c.Tip(ctx)
	if err != nil {
		return nil, fmt.Errorf("%w (%v)", ErrPrices, err)
	}
	return &Quote{Coin: x, Units: units(cents, eur, one, x.Decimals, x.Digits), Block: tip, Until: time.Now().Add(QuoteTime)}, nil
}

// units turns cents into the smallest units of a coin, rounded up to what a price shows. Prices have 8 decimals.
func units(cents int, eur, one *big.Int, decimals, digits int) *big.Int {
	pow := func(n int) *big.Int { return new(big.Int).Exp(big.NewInt(10), big.NewInt(int64(n)), nil) }
	n := new(big.Int).Mul(big.NewInt(int64(cents)), eur)
	n.Mul(n, pow(decimals))
	step := pow(decimals - digits)
	d := new(big.Int).Mul(one, big.NewInt(100))
	d.Mul(d, step)
	n.Add(n, new(big.Int).Sub(d, big.NewInt(1))).Div(n, d) // whole steps, rounded up
	return n.Mul(n, step)
}

func (c *Chain) price(ctx context.Context, feed string) (*big.Int, error) {
	w, err := c.read(ctx, feed, latestRound, 5)
	if err != nil {
		return nil, err
	}
	if w[1].Sign() <= 0 || w[1].BitLen() > 128 { // a negative number is a huge one here
		return nil, errors.New("no price")
	}
	if !w[3].IsInt64() || time.Now().Unix()-w[3].Int64() > c.MaxAge {
		return nil, errors.New("the price is too old")
	}
	return w[1], nil
}

// Payment is one Paid event of the till.
type Payment struct {
	Ref   string // transaction and place in it
	Order string // as the game writes it
	Payer string
	Token string // empty for the chain's own coin
	Units *big.Int
	Block int64
}

// Tip is the newest block that counts.
func (c *Chain) Tip(ctx context.Context) (int64, error) {
	var s string
	if err := c.call(ctx, &s, "eth_blockNumber"); err != nil {
		return 0, err
	}
	n, err := number(s)
	return max(0, n-c.Confirm), err
}

// Payments lists what the till took in a range of blocks, both ends included.
func (c *Chain) Payments(ctx context.Context, from, to int64) ([]Payment, error) {
	var logs []struct {
		Address string   `json:"address"`
		Topics  []string `json:"topics"`
		Data    string   `json:"data"`
		Block   string   `json:"blockNumber"`
		Tx      string   `json:"transactionHash"`
		Index   string   `json:"logIndex"`
		Removed bool     `json:"removed"`
	}
	hexn := func(n int64) string { return "0x" + strconv.FormatInt(n, 16) }
	if err := c.call(ctx, &logs, "eth_getLogs", map[string]any{"address": c.Till, "topics": []string{paidTopic}, "fromBlock": hexn(from), "toBlock": hexn(to)}); err != nil {
		return nil, err
	}
	out := []Payment{}
	for _, l := range logs {
		if l.Removed || !strings.EqualFold(l.Address, c.Till) || len(l.Topics) != 4 || l.Topics[0] != paidTopic {
			continue
		}
		id, ok := OrderOf(l.Topics[1])
		w, err := words(l.Data)
		block, err2 := number(l.Block)
		if !ok || err != nil || err2 != nil || len(w) != 1 || len(l.Topics[2]) != 66 || len(l.Topics[3]) != 66 {
			continue // somebody paid without an order of ours
		}
		token := "0x" + strings.ToLower(l.Topics[3][26:])
		if token == "0x"+strings.Repeat("0", 40) {
			token = ""
		}
		out = append(out, Payment{Ref: strings.ToLower(l.Tx) + ":" + l.Index, Order: id, Payer: "0x" + strings.ToLower(l.Topics[2][26:]), Token: token, Units: w[0], Block: block})
	}
	return out, nil
}

// OrderOf turns the number in an event back into the id of an order: a UUID followed by zeros.
func OrderOf(topic string) (string, bool) {
	h, ok := strings.CutPrefix(strings.ToLower(topic), "0x")
	if !ok || len(h) != 64 || strings.Trim(h[32:], "0") != "" {
		return "", false
	}
	if _, err := hex.DecodeString(h[:32]); err != nil {
		return "", false
	}
	return h[:8] + "-" + h[8:12] + "-" + h[12:16] + "-" + h[16:20] + "-" + h[20:32], true
}

// ---- the wire ----

func (c *Chain) read(ctx context.Context, to, data string, least int) ([]*big.Int, error) {
	var s string
	if err := c.call(ctx, &s, "eth_call", map[string]string{"to": to, "data": data}, "latest"); err != nil {
		return nil, err
	}
	w, err := words(s)
	if err == nil && len(w) < least {
		err = errors.New("no such contract")
	}
	return w, err
}

func words(s string) ([]*big.Int, error) {
	b, err := hex.DecodeString(strings.TrimPrefix(s, "0x"))
	if err != nil || len(b)%32 != 0 {
		return nil, errors.New("unreadable answer")
	}
	out := []*big.Int{}
	for ; len(b) > 0; b = b[32:] {
		out = append(out, new(big.Int).SetBytes(b[:32]))
	}
	return out, nil
}

func number(s string) (int64, error) { return strconv.ParseInt(strings.TrimPrefix(s, "0x"), 16, 64) }

func (c *Chain) call(ctx context.Context, out any, method string, params ...any) error {
	if params == nil {
		params = []any{}
	}
	body, err := json.Marshal(map[string]any{"jsonrpc": "2.0", "id": c.n.Add(1), "method": method, "params": params})
	if err != nil {
		return err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, c.RPC, bytes.NewReader(body))
	if err != nil {
		return errors.New("bad node address")
	}
	req.Header.Set("Content-Type", "application/json")
	res, err := c.hc.Do(req)
	if err != nil {
		return errors.New("node not reachable") // the real error names the address, which may hold a key
	}
	defer res.Body.Close()
	var a struct {
		Result json.RawMessage `json:"result"`
		Error  *struct {
			Message string `json:"message"`
		} `json:"error"`
	}
	if err := json.NewDecoder(http.MaxBytesReader(nil, res.Body, 8<<20)).Decode(&a); err != nil {
		return fmt.Errorf("node answered %s", res.Status)
	}
	if a.Error != nil {
		return errors.New(a.Error.Message)
	}
	return json.Unmarshal(a.Result, out)
}

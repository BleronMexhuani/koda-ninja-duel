package api

import (
	"bytes"
	"compress/gzip"
	"net/http"
	"strings"
	"sync"
)

// The profile of a player is a large answer that is asked for after every fight
// and every purchase, and text shrinks to a sixth of its size.

const packFrom = 1400 // smaller answers fit into one packet anyway

var packers = sync.Pool{New: func() any { z, _ := gzip.NewWriterLevel(nil, 5); return z }}

func wantsPacked(r *http.Request) bool {
	return strings.Contains(r.Header.Get("Accept-Encoding"), "gzip")
}

// pack compresses an answer if whoever asked can read it.
func pack(w http.ResponseWriter, b []byte) []byte {
	rec, ok := w.(*statusRecorder)
	if !ok || !rec.packs || len(b) < packFrom {
		return b
	}
	var out bytes.Buffer
	z := packers.Get().(*gzip.Writer)
	defer packers.Put(z)
	z.Reset(&out)
	if _, err := z.Write(b); err != nil || z.Close() != nil {
		return b
	}
	w.Header().Set("Content-Encoding", "gzip")
	w.Header().Add("Vary", "Accept-Encoding")
	return out.Bytes()
}

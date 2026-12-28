package api

import (
	"bytes"
	"compress/gzip"
	"crypto/sha256"
	"encoding/hex"
	"io/fs"
	"mime"
	"net/http"
	"path"
	"strings"
	"sync"
	"time"
)

// files serves the web client. Everything carries a tag made from its content,
// so browsers only download what changed, and text and models are compressed. An
// address that names a version (page.go) is kept for good and never asked for again.
type files struct {
	fs    fs.FS
	plain http.Handler
	mu    sync.Mutex
	known map[string]*file
	code  string            // the version of the code, see page.go
	art   map[string]string // and of each folder of art
}

type file struct {
	once sync.Once
	body []byte // nil when the file does not exist
	gz   []byte // nil when compression does not pay
	tag  string
	kind string
}

var kinds = map[string]string{".bin": "application/octet-stream", ".glb": "model/gltf-binary", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
	".html": "text/html; charset=utf-8", ".webmanifest": "application/manifest+json", ".webp": "image/webp", ".svg": "image/svg+xml", ".json": "application/json", ".txt": "text/plain; charset=utf-8", ".woff2": "font/woff2"}

var packed = map[string]bool{".bin": true, ".glb": true, ".js": true, ".css": true, ".html": true, ".svg": true, ".json": true, ".webmanifest": true, ".txt": true}

func newFiles(f fs.FS) *files {
	return &files{fs: f, plain: http.FileServerFS(f), known: map[string]*file{}}
}

func (f *files) get(name string) *file {
	if _, err := fs.Stat(f.fs, name); err != nil { // only remember names that exist
		return nil
	}
	f.mu.Lock()
	e := f.known[name]
	if e == nil {
		e = &file{}
		f.known[name] = e
	}
	f.mu.Unlock()
	e.once.Do(func() {
		body, err := fs.ReadFile(f.fs, name)
		if err != nil {
			return
		}
		sum := sha256.Sum256(body)
		ext := path.Ext(name)
		e.body, e.tag = body, `"`+hex.EncodeToString(sum[:10])+`"`
		if e.kind = kinds[ext]; e.kind == "" {
			e.kind = mime.TypeByExtension(ext)
		}
		if packed[ext] && len(body) > 1000 {
			var b bytes.Buffer
			z, _ := gzip.NewWriterLevel(&b, gzip.BestCompression) // done once, sent often
			_, _ = z.Write(body)
			if z.Close() == nil && b.Len() < len(body)*9/10 {
				e.gz = b.Bytes()
			}
		}
	})
	if e.body == nil {
		return nil
	}
	return e
}

func (f *files) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	version, name := versioned(strings.TrimPrefix(path.Clean("/"+r.URL.Path), "/"))
	if name == "" {
		name = "index.html"
	}
	var e *file
	if fs.ValidPath(name) && (r.Method == http.MethodGet || r.Method == http.MethodHead) {
		e = f.get(name)
	}
	if e == nil {
		f.plain.ServeHTTP(w, r)
		return
	}
	// A slow phone may need longer than the server allows an API call.
	_ = http.NewResponseController(w).SetWriteDeadline(time.Now().Add(5 * time.Minute))
	h := w.Header()
	h.Set("Cache-Control", f.age(name, version, r.URL.Query().Get("v")))
	h.Set("ETag", e.tag)
	h.Set("Vary", "Accept-Encoding")
	if e.kind != "" {
		h.Set("Content-Type", e.kind)
	}
	body := e.body
	if e.gz != nil && r.Header.Get("Range") == "" && strings.Contains(r.Header.Get("Accept-Encoding"), "gzip") {
		h.Set("Content-Encoding", "gzip")
		body = e.gz
	}
	http.ServeContent(w, r, "", time.Time{}, bytes.NewReader(body))
}

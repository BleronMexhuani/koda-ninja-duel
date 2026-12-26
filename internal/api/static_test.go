package api

import (
	"compress/gzip"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"testing/fstest"
)

func TestStaticFiles(t *testing.T) {
	text := strings.Repeat("the same line again\n", 500)
	f := newFiles(fstest.MapFS{"index.html": {Data: []byte("<p>hi")}, "a/app.js": {Data: []byte(text)}})
	get := func(path string, head map[string]string) *http.Response {
		r := httptest.NewRequest("GET", path, nil)
		for k, v := range head {
			r.Header.Set(k, v)
		}
		w := httptest.NewRecorder()
		f.ServeHTTP(w, r)
		return w.Result()
	}
	if r := get("/", nil); r.StatusCode != 200 || !strings.HasPrefix(r.Header.Get("Content-Type"), "text/html") {
		t.Fatalf("index: %d %s", r.StatusCode, r.Header.Get("Content-Type"))
	}
	r := get("/a/app.js", map[string]string{"Accept-Encoding": "gzip, br"})
	z, err := gzip.NewReader(r.Body)
	if err != nil || r.Header.Get("Content-Encoding") != "gzip" {
		t.Fatalf("should be compressed: %v", err)
	}
	if b, _ := io.ReadAll(z); string(b) != text {
		t.Fatal("compressed body differs")
	}
	if r := get("/a/app.js", nil); r.ContentLength != int64(len(text)) || r.Header.Get("Content-Encoding") != "" {
		t.Fatal("clients without gzip get the plain file")
	}
	if r := get("/a/app.js", map[string]string{"If-None-Match": r.Header.Get("ETag")}); r.StatusCode != http.StatusNotModified {
		t.Fatalf("unchanged file: %d", r.StatusCode)
	}
	for _, p := range []string{"/nothing.js", "/../secret", "/a/../../x"} {
		if r := get(p, nil); r.StatusCode == 200 {
			t.Fatalf("%s was served", p)
		}
	}
}

package web

import (
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"testing"
)

// Many functions of the client are written on one line. A // comment in the middle of such a line
// silently switches off the code behind it, so a comment after code must not look like code itself.
func TestNoCodeBehindComments(t *testing.T) {
	files, err := filepath.Glob("static/*.js")
	if err != nil || len(files) == 0 {
		t.Fatal("no client files found", err)
	}
	mark := regexp.MustCompile("(^|[^:\"'`\\w/])//")
	code := regexp.MustCompile(`;\s*$|\);|=>|\w\.\w+\(|\}\s*$`)
	for _, f := range files {
		b, err := os.ReadFile(f)
		if err != nil {
			t.Fatal(err)
		}
		for i, line := range strings.Split(string(b), "\n") {
			at := mark.FindStringIndex(line)
			if at == nil || strings.TrimSpace(line[:at[0]]) == "" {
				continue // no comment, or a line of its own
			}
			if c := strings.TrimRight(line[at[1]:], "\r"); code.MatchString(c) {
				t.Errorf("%s:%d: code behind a comment: %.120s", f, i+1, c)
			}
		}
	}
}

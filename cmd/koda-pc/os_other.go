//go:build !windows

package main

import (
	"fmt"
	"os"
	"os/exec"
)

func browsers() []string {
	out := []string{"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"}
	for _, name := range []string{"google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge"} {
		if p, err := exec.LookPath(name); err == nil {
			out = append(out, p)
		}
	}
	return out
}

func tell(title, text string) { fmt.Fprintf(os.Stderr, "%s: %s\n", title, text) }

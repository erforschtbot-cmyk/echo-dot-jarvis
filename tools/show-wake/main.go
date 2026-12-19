// Build inside the pinned TECHO5 echod module; see docs/show-computer.md.
package main

import (
	"crypto/sha256"
	"fmt"
	v "github.com/HuskerMinion/techo5/echod/internal/feature/vendorwake"
	e "github.com/HuskerMinion/techo5/echod/internal/feature/vendorwake/extract"
	"io"
	"os"
	"path/filepath"
)

func must(err error) {
	if err != nil {
		panic(err)
	}
}
func main() {
	if len(os.Args) != 4 {
		panic("expected BOARD FILE NEW_PRIVATE_DIR")
	}
	board := os.Args[1]
	want := map[string]string{"checkers": "fac5a9c9c7e167cf4a1dfe3400db167aa2f2ffbd2744d554cad2f1f09dfef8c1", "cronos": "6319b535a11cbab4d8d2a3331c894698f7dd80796fb5029547d9dcc70a621c03"}[board]
	if want == "" {
		panic("unknown board")
	}
	f, err := os.Open(os.Args[2])
	must(err)
	defer f.Close()
	h := sha256.New()
	_, err = io.Copy(h, f)
	must(err)
	if fmt.Sprintf("%x", h.Sum(nil)) != want {
		panic("wrong file or SHA-256")
	}
	st, err := f.Stat()
	must(err)
	w := []string{"COMPUTER"}
	loc := []string{"de-DE", "en-US"}
	fs, i, err := e.OpenSystemWords(f, st.Size(), e.DefaultLimits(), nil, w)
	must(err)
	must(e.CheckBoard(i, board))
	if !e.HoldsEngine(fs) {
		panic("no engine")
	}
	dst, err := filepath.Abs(os.Args[3])
	must(err)
	must(os.Mkdir(dst, 0700))
	src := filepath.Join(dst, "stage")
	must(os.Mkdir(src, 0700))
	_, err = e.StageWords(fs, src, loc, w, e.DefaultStageLimits())
	must(err)
	_, err = v.Adopt(v.Options{SystemDir: src, StoreDir: dst, Locales: loc, Words: w, TECHO5Build: "v1.6.83"})
	must(err)
	_, err = os.Stat(filepath.Join(dst, "vendor-wake/system/local/models/keyword/de-DE/COMPUTER/pryon.manifest"))
	must(err)
	fmt.Println(board, "de-DE/COMPUTER OK")
}

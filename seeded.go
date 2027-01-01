// Run upstream gcsim with repeatable Monte Carlo draws for local comparisons.
package main

import (
	"context"
	"flag"
	"github.com/genshinsim/gcsim/pkg/gcs/ast"
	"github.com/genshinsim/gcsim/pkg/simulator"
	"log"
	"math/rand/v2"
	"os"
)

func check(err error) {
	if err != nil {
		log.Fatal(err)
	}
}
func main() {
	input := flag.String("c", "", "script")
	output := flag.String("out", "", "result")
	batch := flag.Uint64("batch", 0, "independent simulation batch")
	flag.Parse()
	raw, err := os.ReadFile(*input)
	check(err)
	file := ast.NewFile()
	cfg, script, err := simulator.Parse(file, string(raw))
	check(err)
	rng := rand.New(rand.NewPCG(61237, *batch))
	seeds := make([]int64, cfg.Settings.Iterations)
	for i := range seeds {
		seeds[i] = rng.Int64()
	}
	r, err := simulator.RunWithSeededConfig(context.Background(), file, string(raw), cfg, script, seeds)
	check(err)
	data, err := r.MarshalJSON()
	check(err)
	check(os.WriteFile(*output, data, 0600))
}

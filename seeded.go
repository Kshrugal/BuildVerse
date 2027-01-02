// Run upstream gcsim with repeatable Monte Carlo draws for local comparisons.
package main

import (
	"context"
	"flag"
	calc "github.com/aclements/go-moremath/stats"
	"github.com/genshinsim/gcsim/pkg/agg"
	"github.com/genshinsim/gcsim/pkg/core"
	"github.com/genshinsim/gcsim/pkg/core/event"
	"github.com/genshinsim/gcsim/pkg/core/info"
	"github.com/genshinsim/gcsim/pkg/gcs/ast"
	"github.com/genshinsim/gcsim/pkg/model"
	"github.com/genshinsim/gcsim/pkg/simulator"
	"github.com/genshinsim/gcsim/pkg/stats"
	"log"
	"math/rand/v2"
	"os"
)

func check(err error) {
	if err != nil {
		log.Fatal(err)
	}
}

// Search trials only consume personal DPS. Keep gcsim's combat, seeds, event
// order and per-iteration duration, but skip timelines and unrelated statistics.
// Register only on request so the normal full report stays unchanged.
const screenName = "buildverse-damage"

type totals []float64

func (t totals) Flush(_ *core.Core, r *stats.Result) {
	for i, d := range t {
		r.Characters[i].DamageEvents = []stats.DamageEvent{{Damage: d}}
	}
}

type damageMeans []calc.StreamStats

func (m damageMeans) Add(r *agg.Summary) {
	for i, c := range r.Characters {
		m[i].Add(c.Damage * (60 / float64(r.Duration)))
	}
}
func (m damageMeans) Flush(r *model.SimulationStatistics) {
	for i := range m {
		r.CharacterDps = append(r.CharacterDps, agg.ToDescriptiveStats(&m[i]))
	}
}
func screen(cfg *info.ActionList) {
	stats.Register(stats.Config{Name: screenName, New: func(c *core.Core) (stats.Collector, error) {
		t := make(totals, len(c.Player.Chars()))
		c.Events.Subscribe(event.OnEnemyDamage, func(args ...any) {
			if args[0].(info.Target).Type() == info.TargettableEnemy {
				t[args[1].(*info.AttackEvent).Info.ActorIndex] += args[2].(float64)
			}
		}, "stats-dmg-log")
		return t, nil
	}})
	agg.Register(agg.Config{Name: screenName, New: func(c *info.ActionList) (agg.Aggregator, error) {
		return make(damageMeans, len(c.Characters)), nil
	}})
	cfg.Settings.CollectStats = []string{screenName}
}
func main() {
	quick := flag.Bool("screen", false, "collect personal damage only")
	input := flag.String("c", "", "script")
	output := flag.String("out", "", "result")
	batch := flag.Uint64("batch", 0, "independent simulation batch")
	flag.Parse()
	raw, err := os.ReadFile(*input)
	check(err)
	file := ast.NewFile()
	cfg, script, err := simulator.Parse(file, string(raw))
	check(err)
	if *quick {
		screen(cfg)
	}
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

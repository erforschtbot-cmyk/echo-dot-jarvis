package main

import (
	"math"
	"math/rand"
	"testing"
)

func TestSignal(t *testing.T) {
	var a detector
	r := rand.New(rand.NewSource(42))
	x := make([]int16, 320)
	for i := 0; i < 250; i++ {
		for j := range x {
			x[j] = 0
			if i > 100 {
				x[j] = int16(r.Intn(2400) - 1200)
			}
			if i == 20 {
				x[j] = 16000
			}
		}
		if a.voice(x) {
			t.Fatal(i)
		}
	}
	for i := 0; i < 12; i++ {
		for j := range x {
			x[j] = int16(3000 * math.Sin(float64(j)*2*math.Pi/80))
		}
		if a.voice(x) {
			return
		}
	}
	t.Fatal("no periodic signal")
}

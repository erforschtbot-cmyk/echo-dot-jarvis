package main

import (
	"context"
	a "github.com/HuskerMinion/techo5/echod/pkg/addonapi"
	"log"
	"math"
	"time"
)

type detector struct {
	hits  uint16
	count int
	loud  int
}

func (d *detector) voice(x []int16) bool {
	var e, diff float64
	for i, v := range x {
		e += float64(v) * float64(v)
		if i > 0 {
			z := float64(v) - float64(x[i-1])
			diff += z * z
		}
	}
	if e > 320*300*300 {
		d.loud++
	}
	active := false
	if e > 320*520*520 && diff > 0.003*e && diff < 1.6*e {
		for lag := 40; lag <= 200; lag += 2 {
			var ab, aa, bb float64
			for i := lag; i < len(x); i += 2 {
				u, v := float64(x[i]), float64(x[i-lag])
				ab += u * v
				aa += u * u
				bb += v * v
			}
			if ab > 0.48*math.Sqrt(aa*bb) {
				active = true
				break
			}
		}
	}
	d.count -= int(d.hits >> 11)
	d.hits = (d.hits << 1) & 4095
	if active {
		d.hits++
		d.count++
	}
	return d.count >= 5
}
func main() {
	ctx := context.Background()
	c, err := a.Dial(ctx, "")
	if err != nil {
		log.Fatal(err)
	}
	defer c.Close()
	states := c.WatchVoice()
	set := func(s string) {
		if err := c.SetEntity(ctx, "signal", s); err != nil {
			log.Print(err)
		}
	}
	set("idle")
	for {
		select {
		case <-c.Done():
			return
		case v, ok := <-states:
			if !ok {
				return
			}
			if v.State == "listening" {
				listen(c, states, set)
			} else {
				set("idle")
			}
		case <-c.Events():
		}
	}
}
func listen(c *a.Client, states <-chan a.VoiceEvent, set func(string)) {
	ctx, cancel := context.WithTimeout(context.Background(), 5200*time.Millisecond)
	defer cancel()
	m, err := a.DialMic(ctx, "")
	if err != nil {
		log.Print(err)
		return
	}
	defer m.Close()
	st, err := c.MicStart(ctx)
	if err != nil {
		log.Print(err)
		return
	}
	defer func() {
		k, stop := context.WithTimeout(context.Background(), time.Second)
		defer stop()
		if _, err := c.MicStop(k); err != nil {
			log.Fatal(err)
		}
	}()
	if !st.Flowing {
		return
	}
	set("watch")
	frames := make(chan a.MicFrame, 2)
	go func() {
		defer close(frames)
		for {
			f, err := m.ReadFrame()
			if err != nil {
				return
			}
			select {
			case frames <- f:
			case <-ctx.Done():
				return
			}
		}
	}()
	var d detector
	begin := time.Now()
	n := 0
	for {
		select {
		case <-ctx.Done():
			return
		case v, ok := <-states:
			if !ok || v.State != "listening" {
				set("idle")
				return
			}
		case f, ok := <-frames:
			if !ok {
				return
			}
			if !f.VoiceTurn() || f.SpeakerPlaying() || time.Since(begin) < 350*time.Millisecond {
				continue
			}
			n++
			signal := ""
			if d.voice(f.Samples) {
				signal = "speech"
			} else if time.Since(begin) >= 4950*time.Millisecond && n > 190 && d.loud < 5 {
				signal = "quiet"
			}
			if signal != "" {
				v, err := c.VoiceStatus(ctx)
				if err == nil && v.State == "listening" {
					set(signal)
					log.Print(signal)
				}
				return
			}
		}
	}
}

package main

import (
	"context"
	"fmt"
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
func config(c *a.Client) (bool, time.Duration) {
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
	defer cancel()
	m, err := c.Settings(ctx)
	if err != nil {
		log.Fatal(err)
	}
	num := func(k string, def float64) float64 {
		if n, ok := m[k].(float64); ok {
			return n
		}
		return def
	}
	on, ok := m["enabled"].(bool)
	if !ok {
		on = true
	}
	wait := num("wait", 5)
	msg := fmt.Sprintf("%.0f,%.0f,%.0f,%.1f,%t", wait, num("listen", 60), num("think", 90), num("pause", 1.2), on)
	if err = c.SetEntity(ctx, "times", msg); err != nil {
		log.Fatal(err)
	}
	log.Print("settings ", msg)
	return on, time.Duration(wait) * time.Second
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
	enabled, wait := config(c)
	var reply time.Time
	for {
		select {
		case <-c.Done():
			return
		case v, ok := <-states:
			if !ok {
				return
			}
			if v.State == "replying" {
				reply = time.Now()
			}
			if enabled && v.State == "listening" {
				listen(c, states, set, wait, time.Since(reply) > wait+10*time.Second, &reply)
			} else {
				set("idle")
			}
		case ev, ok := <-c.Events():
			if !ok {
				return
			}
			if ev.Event == a.EventSettings {
				enabled, wait = config(c)
			}
		}
	}
}
func listen(c *a.Client, states <-chan a.VoiceEvent, set func(string), wait time.Duration, guard bool, reply *time.Time) {
	ctx, cancel := context.WithTimeout(context.Background(), max(wait+200*time.Millisecond, 62*time.Second))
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
	id := fmt.Sprintf("%x", time.Now().UnixNano())
	set("watch:" + id)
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
	var audio chan []int16
	var result chan bool
	{
		audio = make(chan []int16, 150)
		result = make(chan bool, 1)
		go check(ctx, audio, result)
	}
	hits := 0
	spoken := false
	begin := time.Now()
	n := 0
	for {
		select {
		case <-ctx.Done():
			return
		case v, ok := <-states:
			if !ok || v.State != "listening" {
				if v.State == "replying" {
					*reply = time.Now()
				}
				set("idle")
				return
			}
		case stop, ok := <-result:
			if !ok {
				result = nil
				audio = nil
				if spoken {
					return
				}
				continue
			}
			if !stop {
				hits = 0
				continue
			}
			hits++
			if !spoken || (!guard && hits < 2) {
				continue
			}
			k, end := context.WithTimeout(ctx, 250*time.Millisecond)
			v, e := c.VoiceStatus(k)
			end()
			if e == nil && v.State == "listening" && len(states) == 0 && ctx.Err() == nil {
				set(fmt.Sprintf("background:%s:%d", id, time.Since(begin).Milliseconds()))
				log.Print("background")
			}
			return
		case f, ok := <-frames:
			if !ok {
				return
			}
			if !f.VoiceTurn() || f.SpeakerPlaying() {
				continue
			}
			if audio != nil {
				select {
				case audio <- append([]int16(nil), f.Samples...):
				default:
					audio = nil
					if spoken {
						return
					}
				}
			}
			if spoken {
				continue
			}
			if !f.VoiceTurn() || f.SpeakerPlaying() || time.Since(begin) < 350*time.Millisecond {
				continue
			}
			n++
			signal := ""
			if d.voice(f.Samples) {
				signal = "speech"
			} else if time.Since(begin) >= wait-50*time.Millisecond && n > int(wait/time.Millisecond)/25-10 && d.loud < 5 {
				signal = "quiet"
			}
			if signal != "" {
				v, err := c.VoiceStatus(ctx)
				if err == nil && v.State == "listening" {
					set(signal)
					log.Print(signal)
					if signal == "speech" && result != nil {
						spoken = true
						continue
					}
				}
				return
			}
		}
	}
}

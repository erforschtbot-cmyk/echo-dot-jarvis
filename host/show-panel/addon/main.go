package main

import (
	"bytes"
	"context"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"time"

	"github.com/HuskerMinion/techo5/echod/pkg/addonapi"
)

type config struct {
	EventURL string `json:"event_url"`
	Token    string `json:"token"`
	Port     int    `json:"port"`
}

type app struct {
	cfg    config
	client *addonapi.Client
	http   *http.Client
	ctx    context.Context
}

type sceneReq struct {
	On    string         `json:"on"`
	Scene addonapi.Block `json:"scene"`
}

func main() {
	ctx := context.Background()
	c, err := addonapi.Dial(ctx, "")
	if err != nil {
		log.Fatal(err)
	}
	defer c.Close()
	a := &app{client: c, http: &http.Client{Timeout: 6 * time.Second}, ctx: ctx}
	a.cfg = a.loadConfig()
	if a.cfg.Port == 0 {
		a.cfg.Port = 18090
	}
	// A placeholder, not device data: the host replaces it with the real scene.
	_ = a.setScene(context.Background(), addonapi.OnPage, addonapi.Column(
		addonapi.Title("Panel"),
		addonapi.Text("Warte auf Inhalte vom Host …"),
	))
	go a.events()
	go a.serve()
	select {}
}

func (a *app) stateDir() string {
	if s := os.Getenv("TECHO5_ADDON_STATE"); s != "" {
		return s
	}
	return "."
}

func (a *app) loadConfig() config {
	cfg := config{Port: 18090}
	b, err := os.ReadFile(filepath.Join(a.stateDir(), "config.json"))
	if err == nil {
		_ = json.Unmarshal(b, &cfg)
	}
	if cfg.Port == 0 {
		cfg.Port = 18090
	}
	return cfg
}

func (a *app) setScene(ctx context.Context, on string, scene addonapi.Block) error {
	if on != addonapi.OnPage && on != addonapi.OnCard {
		return fmt.Errorf("on must be page or card")
	}
	return a.client.SetScene(ctx, on, scene)
}

func (a *app) serve() {
	mux := http.NewServeMux()
	mux.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		_, _ = io.WriteString(w, `{"ok":true}`)
	})
	mux.HandleFunc("/image", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "POST only", http.StatusMethodNotAllowed)
			return
		}
		var req struct {
			Name string `json:"name"`
			Data string `json:"data"`
		}
		if err := json.NewDecoder(io.LimitReader(r.Body, 400<<10)).Decode(&req); err != nil {
			http.Error(w, "bad json: "+err.Error(), http.StatusBadRequest)
			return
		}
		b, err := base64.StdEncoding.DecodeString(req.Data)
		if err != nil {
			http.Error(w, "bad base64", http.StatusBadRequest)
			return
		}
		ctx, cancel := context.WithTimeout(a.ctx, 5*time.Second)
		defer cancel()
		if _, err := a.client.PutImage(ctx, req.Name, b); err != nil {
			http.Error(w, err.Error(), http.StatusBadRequest)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		_, _ = io.WriteString(w, `{"ok":true}`)
	})
	mux.HandleFunc("/probe", func(w http.ResponseWriter, r *http.Request) {
		a.postEvent("probe", "probe", "page", true)
		w.Header().Set("Content-Type", "application/json")
		_, _ = io.WriteString(w, `{"ok":true}`)
	})
	mux.HandleFunc("/scene", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "POST only", http.StatusMethodNotAllowed)
			return
		}
		var req sceneReq
		body := io.LimitReader(r.Body, 64<<10)
		if err := json.NewDecoder(body).Decode(&req); err != nil {
			http.Error(w, "bad json: "+err.Error(), http.StatusBadRequest)
			return
		}
		if req.On == "" {
			req.On = addonapi.OnPage
		}
		ctx, cancel := context.WithTimeout(a.ctx, 5*time.Second)
		defer cancel()
		if err := a.setScene(ctx, req.On, req.Scene); err != nil {
			http.Error(w, err.Error(), http.StatusBadRequest)
			return
		}
		// A page is only brought up after a person or a command asked for it.
		if r.URL.Query().Get("open") == "1" {
			_ = a.client.OpenScreen(ctx)
		}
		w.Header().Set("Content-Type", "application/json")
		_, _ = io.WriteString(w, `{"ok":true}`)
	})
	log.Printf("scene endpoint on :%d", a.cfg.Port)
	if err := http.ListenAndServe(fmt.Sprintf("0.0.0.0:%d", a.cfg.Port), mux); err != nil {
		log.Fatal(err)
	}
}

func (a *app) postEvent(kind string, id, on string, value any) {
	if a.cfg.EventURL == "" {
		return
	}
	payload := map[string]any{"type": kind, "id": id, "on": on}
	if value != nil {
		payload["value"] = value
	}
	b, _ := json.Marshal(payload)
	go func() {
		req, _ := http.NewRequest(http.MethodPost, a.cfg.EventURL, bytes.NewReader(b))
		req.Header.Set("Content-Type", "application/json")
		if a.cfg.Token != "" {
			req.Header.Set("X-Panel-Token", a.cfg.Token)
		}
		resp, err := a.http.Do(req)
		if err != nil {
			log.Println("event:", err)
			return
		}
		resp.Body.Close()
	}()
}

func (a *app) events() {
	sc := a.client.WatchScreen()
	ev := a.client.Events()
	for {
		select {
		case e, ok := <-ev:
			if !ok {
				return
			}
			if e.Event == addonapi.EventCommand {
				var cmd addonapi.CommandEvent
				if json.Unmarshal(e.Data, &cmd) != nil {
					continue
				}
				ctx, cancel := context.WithTimeout(a.ctx, 5*time.Second)
				switch cmd.Command {
				case "show":
					_ = a.client.OpenScreen(ctx)
				case "close":
					_ = a.client.CloseScreen(ctx)
				}
				if cmd.Call != 0 {
					_ = a.client.ReplyCommand(ctx, cmd.Call, true, "")
				}
				cancel()
			}
		case e, ok := <-sc:
			if !ok {
				return
			}
			switch e.Event {
			case addonapi.EventTouch:
				a.postEvent("touch", e.Touch.ID, e.Touch.On, nil)
				if e.Touch.ID == "close" {
					ctx, cancel := context.WithTimeout(a.ctx, 5*time.Second)
					_ = a.client.CloseScreen(ctx)
					cancel()
				}
			case addonapi.EventChange:
				a.postEvent("change", e.Change.ID, e.Change.On, e.Change.Value)
			}
		}
	}
}

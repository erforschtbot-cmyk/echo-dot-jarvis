package main

import (
	"bytes"
	"context"
	"crypto/tls"
	"crypto/x509"

	"encoding/binary"
	"io"
	"os"
	"time"
)

var endpoint string

func check(ctx context.Context, in <-chan []int16, result chan<- bool) {
	defer close(result)
	key, err := os.ReadFile("/data/techo5-addons/jarvis-onset/state/client.secret")
	if err != nil {
		return
	}
	cert, err := os.ReadFile("/data/techo5-addons/jarvis-onset/state/server.crt")
	if err != nil {
		return
	}
	pool := x509.NewCertPool()
	if !pool.AppendCertsFromPEM(cert) {
		return
	}
	d := tls.Dialer{Config: &tls.Config{RootCAs: pool}}
	conn, err := d.DialContext(ctx, "tcp", endpoint)
	if err != nil {
		return
	}
	defer conn.Close()
	stop := context.AfterFunc(ctx, func() { conn.Close() })
	defer stop()
	conn.SetDeadline(time.Now().Add(7 * time.Second))
	if _, err = conn.Write(bytes.TrimSpace(key)); err != nil {
		return
	}
	left := 0
	for {
		conn.SetDeadline(time.Now().Add(8 * time.Second))
		left += 80000
		for left > 0 {
			select {
			case <-ctx.Done():
				return
			case x := <-in:
				if binary.Write(conn, binary.LittleEndian, x) != nil {
					return
				}
				left -= len(x)
			}
		}
		var b [1]byte
		conn.SetReadDeadline(time.Now().Add(2 * time.Second))
		if _, err = io.ReadFull(conn, b[:]); err != nil {
			return
		}
		if b[0] != 'K' && b[0] != 'X' {
			return
		}
		select {
		case result <- b[0] == 'X':
		case <-ctx.Done():
			return
		}

	}
}

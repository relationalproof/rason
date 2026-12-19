// Measure encoding/json from an in-memory slice on a single logical CPU.
package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"runtime"
	"strconv"
	"time"
)

func check(err error) {
	if err != nil {
		os.Exit(1)
	}
}

// Preserve numeric spelling for API documents with IDs beyond binary64.
func exact(input []byte) any {
	d := json.NewDecoder(bytes.NewReader(input))
	d.UseNumber()
	var v any
	check(d.Decode(&v))
	if err := d.Decode(new(any)); err != io.EOF {
		os.Exit(1)
	}
	return v
}

type gitTree struct {
	SHA       string     `json:"sha"`
	URL       string     `json:"url"`
	Tree      []gitEntry `json:"tree"`
	Truncated bool       `json:"truncated"`
}

type gitEntry struct {
	Path string  `json:"path"`
	Mode string  `json:"mode"`
	Type string  `json:"type"`
	SHA  string  `json:"sha"`
	Size *uint64 `json:"size"`
	URL  string  `json:"url"`
}

func main() {
	runtime.GOMAXPROCS(1)
	mode := os.Args[1]
	count, err := strconv.Atoi(os.Args[2])
	check(err)
	input, err := io.ReadAll(os.Stdin)
	check(err)

	var start time.Time
	switch mode {
	case "github":
		var warm gitTree
		check(json.Unmarshal(input, &warm))
		if count == 0 {
			check(json.NewEncoder(os.Stdout).Encode(warm))
			return
		}
		start = time.Now()
		for range count {
			var result gitTree
			check(json.Unmarshal(input, &result))
			runtime.KeepAlive(result)
		}
	case "bytes":
		var warm []byte
		check(json.Unmarshal(input, &warm))
		if count == 0 {
			_, err = os.Stdout.Write(warm)
			check(err)
			return
		}
		start = time.Now()
		for range count {
			var result []byte
			check(json.Unmarshal(input, &result))
			runtime.KeepAlive(result)
		}
	case "exact":
		warm := exact(input)
		if count == 0 {
			check(json.NewEncoder(os.Stdout).Encode(warm))
			return
		}
		start = time.Now()
		for range count {
			runtime.KeepAlive(exact(input))
		}
	case "parse", "write":
		var tree any
		check(json.Unmarshal(input, &tree))
		encoded, err := json.Marshal(tree)
		check(err)
		if count == 0 {
			_, err = os.Stdout.Write(encoded)
			check(err)
			return
		}
		start = time.Now()
		if mode == "parse" {
			for range count {
				var result any
				check(json.Unmarshal(input, &result))
				runtime.KeepAlive(result)
			}
		} else {
			for range count {
				result, err := json.Marshal(tree)
				check(err)
				runtime.KeepAlive(result)
			}
		}
	default:
		os.Exit(2)
	}
	fmt.Println(time.Since(start).Nanoseconds())
}

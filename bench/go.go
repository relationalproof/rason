// Measure encoding/json from an in-memory slice on a single logical CPU.
package main

import (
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

func main() {
	runtime.GOMAXPROCS(1)
	mode := os.Args[1]
	count, err := strconv.Atoi(os.Args[2])
	check(err)
	input, err := io.ReadAll(os.Stdin)
	check(err)

	var start time.Time
	switch mode {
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

"""Optional Linux host-load check outside the benchmark timers."""

import os
from pathlib import Path
import time

from run import invoke


def snapshot():
    # user, nice, system, irq, softirq and steal. Guest time is already
    # included in user/nice. Idle and iowait do not count as active.
    with Path("/proc/stat").open() as f:
        fields = next(f).split()[1:]
    ticks = sum(int(fields[i]) for i in (0, 1, 2, 5, 6, 7))
    return time.monotonic(), ticks


def busy_cpus(start, end):
    elapsed = end[0] - start[0]
    return (end[1] - start[1]) / (elapsed * os.sysconf("SC_CLK_TCK"))


class LoadGuard:
    def __init__(self, limit):
        self.limit = limit
        self.retries = 0

    def __call__(self, driver, data, count):
        deadline = time.monotonic() + 300
        while True:
            start = snapshot()
            output = invoke(driver, data, count)
            if busy_cpus(start, snapshot()) <= self.limit:
                return output
            self.retries += 1
            # Decide solely from host counters, never from a driver's score.
            while True:
                if time.monotonic() >= deadline:
                    raise TimeoutError("host stayed busy for five minutes")
                start = snapshot()
                time.sleep(0.25)
                if busy_cpus(start, snapshot()) <= self.limit:
                    break

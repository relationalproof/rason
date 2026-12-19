"""Optional Linux host-load check outside the benchmark timers."""

import os
from pathlib import Path
import resource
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


def child_time():
    # The single-threaded runner invokes exactly one process at a time.
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


class LoadGuard:
    min_share = 0.75

    def __init__(self, limit, *, timeout=300):
        if timeout < 1:
            raise ValueError("timeout must be positive")
        self.timeout = timeout
        self.limit = limit
        self.retries = 0

    def __call__(self, driver, data, count):
        deadline = time.monotonic() + self.timeout
        while True:
            start = snapshot()
            cpu = child_time()
            output = invoke(driver, data, count)
            end = snapshot()
            share = (child_time() - cpu) / (end[0] - start[0])
            if share >= self.min_share and busy_cpus(start, end) <= self.limit:
                return output
            self.retries += 1
            # Decide solely from host counters, never from a driver's score.
            while True:
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"host stayed busy for {self.timeout} seconds")
                start = snapshot()
                time.sleep(0.25)
                if busy_cpus(start, snapshot()) <= self.limit:
                    break

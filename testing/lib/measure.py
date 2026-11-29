"""Timings, errors and container memory for the rehearsal scripts."""

import statistics
import subprocess
import threading
import time
from collections import Counter, defaultdict
from collections.abc import Sequence
from pathlib import Path

MEBIBYTE = 1024 * 1024
SERVICES = ("api", "worker", "zip-worker", "db")


def percentile(values: Sequence[float], share: int) -> float:
    if len(values) < 2:
        return values[0] if values else float("nan")
    return statistics.quantiles(values, n=100, method="inclusive")[share - 1]


class Recorder:
    """Seconds per successful operation, and what went wrong with the others."""

    def __init__(self) -> None:
        self.timings: dict[str, list[float]] = defaultdict(list)
        self.errors: Counter[str] = Counter()

    def add(self, name: str, seconds: float) -> None:
        self.timings[name].append(seconds)

    def error(self, name: str, what: str) -> None:
        self.errors[f"{name}: {what}"] += 1

    def table(self) -> str:
        lines = [f"{'operation':24} {'count':>6} {'p50':>9} {'p95':>9} {'max':>9}"]
        for name, values in self.timings.items():
            p50, p95 = percentile(values, 50), percentile(values, 95)
            lines.append(f"{name:24} {len(values):6} {p50:8.3f}s {p95:8.3f}s {max(values):8.3f}s")
        lines.append(f"errors: {sum(self.errors.values())}")
        lines += [f"  {count} x {what}" for what, count in sorted(self.errors.items())]
        return "\n".join(lines)


def _docker(*arguments: str) -> str:
    return subprocess.run(["docker", *arguments], capture_output=True, text=True, check=True).stdout.strip()


class Containers:
    """The rehearsal stack's containers, read from their cgroups so that measuring costs them nothing."""

    def __init__(self, services: Sequence[str] = SERVICES) -> None:
        self._names = {service: f"photo-rehearsal-{service}-1" for service in services}
        self._cgroups: dict[str, Path] = {}
        self.peak_anon: dict[str, int] = dict.fromkeys(services, 0)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._sample, daemon=True)

    def restart(self, *services: str) -> None:
        """A fresh container, so that its recorded peak covers only what comes next."""
        _docker("restart", *(self._names[service] for service in services))

    def start(self) -> None:
        for service, name in self._names.items():
            identifier = _docker("inspect", "--format", "{{.Id}}", name)
            self._cgroups[service] = Path(f"/sys/fs/cgroup/system.slice/docker-{identifier}.scope")
        self._thread.start()

    def _read(self, service: str, file: str) -> dict[str, int]:
        lines = (self._cgroups[service] / file).read_text().splitlines()
        return {key: int(value) for key, value in (line.split() for line in lines)}

    def _sample(self) -> None:
        while not self._stop.wait(0.5):
            for service in self._names:
                anon = self._read(service, "memory.stat")["anon"]
                self.peak_anon[service] = max(self.peak_anon[service], anon)

    def report(self) -> str:
        """`peak` is what the limit counts, file cache included; `anon` is memory the processes hold."""
        self._stop.set()
        self._thread.join()
        head = f"{'container':12} {'limit':>8} {'peak':>8} {'anon':>8} {'swap':>8}"
        lines = [f"{head} {'oom kills':>10} {'restarts':>9}"]
        for service, name in self._names.items():
            cgroup = self._cgroups[service]
            limit = int((cgroup / "memory.max").read_text()) // MEBIBYTE
            peak = int((cgroup / "memory.peak").read_text()) // MEBIBYTE
            # Over its limit a container swaps before anything is killed.
            swapped = int((cgroup / "memory.swap.peak").read_text()) // MEBIBYTE
            killed = self._read(service, "memory.events")["oom_kill"]
            restarts = _docker("inspect", "--format", "{{.RestartCount}}", name)
            lines.append(
                f"{service:12} {limit:6} Mi {peak:5} Mi {self.peak_anon[service] // MEBIBYTE:5} Mi {swapped:5} Mi "
                f"{killed:10} {restarts:>9}"
            )
        return "\n".join(lines)


def wait_for_health(url: str, timeout: float = 60) -> None:
    import httpx

    deadline = time.monotonic() + timeout
    while True:
        try:
            if httpx.get(url, timeout=2).is_success:
                return
        except httpx.TransportError:
            pass
        if time.monotonic() > deadline:
            raise RuntimeError("the API did not come back")
        time.sleep(0.5)

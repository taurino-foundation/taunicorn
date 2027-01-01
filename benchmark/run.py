# SPDX-License-Identifier: MIT OR Apache-2.0
"""Measure same-language, two-process Taunicorn exchanges."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
import statistics
import subprocess
import sys
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = ("rust", "python", "javascript", "typescript")


def check_samples(samples):
    if not samples or any(type(n) is not int or n < 0 for n in samples):
        raise ValueError("expected non-negative integer nanoseconds")


def latency(samples):
    check_samples(samples)
    ordered = sorted(samples)
    n = len(ordered)
    return {
        "count": n,
        "median": statistics.median(ordered),
        "p95": ordered[(950 * n - 1) // 1000],
        "p99": ordered[(990 * n - 1) // 1000],
        "p99.9": ordered[(999 * n - 1) // 1000],
    }


SERVER = {"listen", "accept", "close_server", "close_peer"}
DATA = {"send", "receive", "round_trip"}
CLIENT = DATA | {"connect", "close_client"}


def check_trial(server, client, iterations):
    if (
        not isinstance(server, dict)
        or server.keys() != SERVER
        or not isinstance(client, dict)
        or client.keys() != CLIENT | {"elapsed_ns"}
    ):
        raise ValueError("missing or unexpected benchmark fields")
    for key in SERVER | CLIENT:
        values = (server if key in SERVER else client)[key]
        if not isinstance(values, list) or len(values) != (iterations if key in DATA else 1):
            raise ValueError(f"wrong sample count: {key}")
        check_samples(values)
    elapsed = client["elapsed_ns"]
    if type(elapsed) is not int or elapsed <= 0 or elapsed < sum(client["round_trip"]):
        raise ValueError("inconsistent trial duration")
    if any(
        s + r != rt for s, r, rt in zip(client["send"], client["receive"], client["round_trip"])
    ):
        raise ValueError("inconsistent round trip")


@asynccontextmanager
async def worker(cmd):
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        cwd=ROOT,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        limit=256 * 1024,
    )
    try:
        yield proc
    finally:
        if proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            await asyncio.wait_for(proc.communicate(), 5)


def usage(pid):
    """CPU time (ns) and peak resident bytes, outside the timed exchange."""
    if sys.platform == "linux":
        proc = Path("/proc") / str(pid)
        stats = (proc / "stat").read_bytes().rsplit(b") ", 1)[1].split()
        cpu = (int(stats[11]) + int(stats[12])) * 10**9 // os.sysconf("SC_CLK_TCK")
        for line in (proc / "status").read_bytes().splitlines():
            if line.startswith(b"VmHWM:"):
                return cpu, int(line.split()[1]) * 1024
    if os.name == "nt":
        import ctypes as c

        kernel = c.windll.kernel32
        kernel.OpenProcess.restype = c.c_void_p
        handle = c.c_void_p(kernel.OpenProcess(0x0410, False, pid))  # query + VM read
        if not handle:
            raise c.WinError()
        try:
            times = [c.c_ulonglong() for _ in range(4)]

            # PROCESS_MEMORY_COUNTERS starts with two DWORDs then eight SIZE_Ts.
            class Memory(c.Structure):
                _fields_ = [
                    ("size", c.c_uint32),
                    ("faults", c.c_uint32),
                    ("values", c.c_size_t * 8),
                ]

            mem = Memory(c.sizeof(Memory))
            if not kernel.GetProcessTimes(handle, *(c.byref(t) for t in times)):
                raise c.WinError()
            if not kernel.K32GetProcessMemoryInfo(handle, c.byref(mem), mem.size):
                raise c.WinError()
            return (times[2].value + times[3].value) * 100, mem.values[0]
        finally:
            kernel.CloseHandle(handle)
    return None, None


async def gate(peers, label):
    lines = await asyncio.gather(*(p.stdout.readline() for p in peers))
    # A Windows virtual environment may launch a child interpreter. Measure the
    # worker that actually reached the barrier, not the waiting redirector.
    snapshots = []
    for line in lines:
        event, _, raw = line.strip().partition(b" ")
        if event != label or not raw.isdigit() or not 0 < int(raw) <= 0xFFFFFFFF:
            raise RuntimeError(f"expected {label!r} and a worker PID, got {line!r}")
        pid = int(raw)
        snapshots.append((pid, *usage(pid)))
    for proc in peers:
        proc.stdin.write(b"!")
    return snapshots


async def trial(cmd, size, warmup, iterations):
    args = ["bench-" + uuid.uuid4().hex[:16], str(size), str(warmup), str(iterations)]
    async with worker([*cmd, "server", *args]) as server, worker([*cmd, "client", *args]) as client:
        peers = (server, client)
        before = await gate(peers, b"ready")
        after = await gate(peers, b"exchanged")
        outputs = await asyncio.gather(*(p.communicate() for p in peers))
        if any(p.returncode for p in peers):
            raise RuntimeError(f"worker exit codes: {server.returncode}, {client.returncode}")
        left, right = (json.loads(out) for out, _ in outputs)
        check_trial(left, right, iterations)
        trial_info = {"elapsed_ns": right.pop("elapsed_ns")}
        for role, (pid, start, _), (current, stop, rss) in zip(("server", "client"), before, after):
            if current != pid or (start is not None and (stop is None or stop < start)):
                raise RuntimeError("inconsistent worker identity or CPU counters")
            trial_info[role] = {
                "pid": pid,
                "cpu_ns": stop - start if start is not None else None,
                "peak_rss_bytes": rss,
            }
        return {**left, **right}, trial_info


async def measure(programs, quick):
    cases = (
        {64: 16, 131072: 16}
        if quick
        else {
            64: 2000,
            4096: 2000,
            65536: 512,
            131072: 256,
            1048576: 200,
        }
    )
    repeats = 2 if quick else 5
    results = []
    for language, cmd in programs.items():
        for mode in ("sync", "async"):
            for size, iterations in cases.items():
                print(f"{language} {mode} {size} bytes", file=sys.stderr, flush=True)
                warmup = min(64, iterations // 4)
                samples = {key: [] for key in sorted(SERVER | CLIENT)}
                trials = []
                for _ in range(repeats):
                    timings, details = await asyncio.wait_for(
                        trial([*cmd, mode], size, warmup, iterations), 60
                    )
                    for key, values in timings.items():
                        samples[key].extend(values)
                    trials.append(details)
                elapsed = sum(t["elapsed_ns"] for t in trials)
                results.append(
                    {
                        "language": language,
                        "mode": mode,
                        "size_bytes": size,
                        "warmup": warmup,
                        "iterations": iterations,
                        "trials": trials,
                        "latency_ns": {k: latency(v) for k, v in samples.items()},
                        "payload_bytes_per_second": 2 * size * iterations * repeats * 1e9 / elapsed,
                    }
                )
    return results


def prepare(languages):
    programs = {}
    env = {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cpu": platform.processor(),
        "logical_cpus": os.cpu_count(),
        "python": sys.version,
        "revision": os.environ.get("GITHUB_SHA"),
    }
    if "rust" in languages:
        target = ROOT / "target/bench-rust"
        subprocess.run(
            [
                "cargo",
                "build",
                "--release",
                "--locked",
                "--manifest-path",
                "benchmark/rust/Cargo.toml",
                "--target-dir",
                target,
            ],
            cwd=ROOT,
            timeout=600,
            check=True,
        )
        meta = json.loads(
            subprocess.check_output(
                [
                    "cargo",
                    "metadata",
                    "--no-deps",
                    "--format-version",
                    "1",
                    "--locked",
                    "--offline",
                ],
                cwd=ROOT,
                timeout=30,
            )
        )
        env["rust_crate"] = next(p["version"] for p in meta["packages"] if p["name"] == "taunicorn")
        env["rustc"] = subprocess.check_output(
            ["rustc", "--version"], cwd=ROOT, text=True, timeout=10
        ).strip()
        exe = "taunicorn-bench.exe" if os.name == "nt" else "taunicorn-bench"
        programs["rust"] = [str(target / "release" / exe)]
    if "python" in languages:
        from importlib.metadata import version

        env["wheel"] = version("taunicorn")
        programs["python"] = [sys.executable, "-I", "benchmark/python/worker.py"]
    if "typescript" in languages:
        subprocess.run(
            [
                "node",
                ".yarn/releases/yarn-4.18.1.cjs",
                "tsc",
                "--ignoreConfig",
                "--strict",
                "--target",
                "es2023",
                "--module",
                "nodenext",
                "--types",
                "node",
                "--rootDir",
                "benchmark/typescript",
                "--outDir",
                "target/bench-ts",
                "benchmark/typescript/operations.ts",
            ],
            cwd=ROOT,
            timeout=120,
            check=True,
        )
        env["typescript"] = json.loads(
            (ROOT / "node_modules/typescript/package.json").read_bytes()
        )["version"]
    if {"javascript", "typescript"}.intersection(languages):
        env["node"] = subprocess.check_output(["node", "--version"], text=True, timeout=10).strip()
        env["npm_package"] = json.loads((ROOT / "package.json").read_bytes())["version"]
    for lang in ("javascript", "typescript"):
        if lang in languages:
            programs[lang] = ["node", "benchmark/javascript/worker.mjs", lang]
    return programs, env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="smoke settings, not for comparisons")
    parser.add_argument("--only", nargs="+", choices=LANGUAGES, default=LANGUAGES)
    parser.add_argument("--out", type=Path, default=Path("target/bench.json"))
    args = parser.parse_args()
    programs, env = prepare(args.only)
    report = {
        "schema_version": 1,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "quick": args.quick,
        "environment": env,
        "results": asyncio.run(measure(programs, args.quick)),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    tmp = args.out.with_name(f".{args.out.name}.{uuid.uuid4().hex}.tmp")
    try:
        tmp.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        tmp.replace(args.out)
    finally:
        tmp.unlink(missing_ok=True)
    print(f"{len(report['results'])} cases: {args.out}")


if __name__ == "__main__":
    main()
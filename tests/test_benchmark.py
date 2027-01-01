# SPDX-License-Identifier: MIT OR Apache-2.0
"""Runner checks; the native matrix is exercised by benchmark/run.py --quick."""

import asyncio
import importlib.util
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
bench = runpy.run_path(str(ROOT / "benchmark/run.py"))


class Benchmark(unittest.TestCase):
    def test_latency_uses_median_and_nearest_rank_tail(self):
        self.assertEqual(
            bench["latency"](list(range(2000, 0, -1))),
            {
                "count": 2000,
                "median": 1000.5,
                "p95": 1900,
                "p99": 1980,
                "p99.9": 1998,
            },
        )

    def test_bad_timing_is_not_a_sample(self):
        for samples in ([], [-1], [True], [None], [0.5]):
            with self.subTest(samples=samples), self.assertRaises(ValueError):
                bench["latency"](samples)

    def test_partial_or_inconsistent_results_fail(self):
        client = {
            "connect": [10],
            "close_client": [3],
            "send": [1, 2],
            "receive": [4, 5],
            "round_trip": [5, 7],
            "elapsed_ns": 20,
        }
        server = {"listen": [5], "accept": [8], "close_peer": [4], "close_server": [2]}
        checked = bench["check_trial"]
        checked(server, client, 2)
        for change in (
            {"send": [1]},
            {"connect": []},
            {"elapsed_ns": 10},
            {"receive": [4, 6]},
            {"round_trip": [5, -1]},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                checked(server, {**client, **change}, 2)
        with self.assertRaises(ValueError):
            checked({}, client, 2)

    @unittest.skipUnless(importlib.util.find_spec("taunicorn"), "requires installed wheel")
    def test_gate_measures_interpreter_not_venv_launcher(self):
        async def probe():
            code = (
                "import os,runpy; gate=runpy.run_path('benchmark/python/worker.py')['gate']; "
                "data=bytearray(b'x'*(32*1024*1024)); gate('ready'); print(os.getpid())"
            )
            async with bench["worker"]([sys.executable, "-I", "-c", code]) as child:
                sample, = await bench["gate"]([child], b"ready")
                out, _ = await child.communicate()
                self.assertEqual(child.returncode, 0)
                self.assertEqual(sample[0], int(out))
                if sys.platform in ("win32", "linux"):
                    self.assertGreaterEqual(sample[2], 32 * 1024 * 1024)

        asyncio.run(asyncio.wait_for(probe(), 15))

    def test_stalled_worker_is_reaped_on_timeout(self):
        async def stall():
            cmd = [sys.executable, "-I", "-c", "import time; time.sleep(60)"]
            async with bench["worker"](cmd) as proc:
                with self.assertRaises(asyncio.TimeoutError):
                    await asyncio.wait_for(proc.stdout.readline(), 0.1)
            self.assertIsNotNone(proc.returncode)

        asyncio.run(stall())

    @unittest.skipUnless(importlib.util.find_spec("taunicorn"), "requires installed wheel")
    def test_quick_python_matrix(self):
        target = ROOT / "target"
        target.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target) as tmp:
            out = Path(tmp) / "bench.json"
            subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "benchmark/run.py",
                    "--only",
                    "python",
                    "--quick",
                    "--out",
                    out,
                ],
                cwd=ROOT,
                timeout=120,
                check=True,
            )
            results = json.loads(out.read_bytes())["results"]
        self.assertEqual({r["mode"] for r in results}, {"sync", "async"})
        for mode in ("sync", "async"):
            sizes = {r["size_bytes"] for r in results if r["mode"] == mode}
            self.assertLess(min(sizes), 65536)
            self.assertGreater(max(sizes), 65536)
        for row in results:
            trials = row["trials"]
            self.assertGreater(len(trials), 1)
            for trial in trials:
                self.assertNotEqual(trial["client"]["pid"], trial["server"]["pid"])
            samples = len(trials) * row["iterations"]
            self.assertEqual(row["latency_ns"]["round_trip"]["count"], samples)
            self.assertEqual(row["latency_ns"]["listen"]["count"], len(trials))
            self.assertAlmostEqual(
                row["payload_bytes_per_second"],
                2 * row["size_bytes"] * samples * 1e9 / sum(t["elapsed_ns"] for t in trials),
            )


if __name__ == "__main__":
    unittest.main()
#!/usr/bin/env python3
"""Generate a Taunicorn-only benchmark PNG and update the README section."""

from __future__ import annotations

import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

START = "<!-- TAUNICORN_BENCHMARK_START -->"
END = "<!-- TAUNICORN_BENCHMARK_END -->"
PLOT_PATH = Path("docs/benchmarks/taunicorn.png")
README_PATH = Path("README.md")

# The names are the pytest test function names, not abbreviated labels.
TESTS = (
    ("test_benchmark_send", "Send"),
    ("test_benchmark_receive", "Receive"),
    ("test_benchmark_roundtrip", "Roundtrip"),
)


def javascript_report(text: str):
    # benchmark/javascript/bench.ts prints a Node object, not JSON. Its times are already in µs.
    number = r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)"
    result = re.fullmatch(
        r"Same process, 1-byte sync round trip \(µs\)\s*\{\s*samples:\s*([1-9]\d*),\s*"
        rf"median:\s*{number},\s*p95:\s*{number},\s*p99:\s*{number}\s*\}}",
        text,
    )
    if not result:
        raise SystemExit("Expected the complete output of the JavaScript bench command or pytest-benchmark JSON")
    samples, *values = result.groups()
    median, p95, p99 = map(float, values)
    if not (0 < median <= p95 <= p99 and math.isfinite(p99)):
        raise SystemExit("Invalid JavaScript latency percentiles")
    title = "Taunicorn · Node.js · 1-byte synchronous round trip"
    bars = [("Median", median), ("p95", p95), ("p99", p99)]
    table = (
        "| Samples | Median (µs) | p95 (µs) | p99 (µs) |\n"
        "|---:|---:|---:|---:|\n"
        f"| {samples} | {median:,.2f} | {p95:,.2f} | {p99:,.2f} |"
    )
    note = "Node.js · 1 byte · synchronous round trip in the same process, not inter-process throughput."
    return title, bars, table, note


def python_report(text: str):
    raw = json.loads(text)
    by_name = {record["name"]: record for record in raw.get("benchmarks", [])}
    missing = [name for name, _ in TESTS if name not in by_name]
    if missing:
        raise SystemExit(f"Missing required Taunicorn benchmarks: {missing}")

    bars = []
    rows = ["| Operation | Median (µs) | Mean (µs) | Min (µs) | Max (µs) |", "|---|---:|---:|---:|---:|"]
    for test_name, label in TESTS:
        stats = by_name[test_name]["stats"]
        times = [float(stats[key]) * 1_000_000 for key in ("median", "mean", "min", "max")]
        if not all(math.isfinite(value) and value >= 0 for value in times) or times[0] <= 0:
            raise SystemExit(f"Invalid latency for {test_name}")
        bars.append((label, times[0]))
        rows.append(f"| {label} | " + " | ".join(f"{value:,.1f}" for value in times) + " |")
    return "Taunicorn · Python API · median latency", bars, "\n".join(rows), "Python · pytest-benchmark (seconds converted to µs)."


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: update_benchmark_readme.py <node-output-or-pytest-json>")

    text = Path(sys.argv[1]).read_text(encoding="utf-8-sig").strip()
    title, data, table, note = python_report(text) if text.startswith("{") else javascript_report(text)
    original = README_PATH.read_text(encoding="utf-8")
    if START in original or END in original:
        if original.count(START) != 1 or original.count(END) != 1 or original.index(END) < original.index(START):
            raise SystemExit("README benchmark markers must occur once each, in order")
        before, remainder = original.split(START, 1)
        _, after = remainder.split(END, 1)
    else:
        before, after = original.rstrip() + "\n\n", "\n"

    PLOT_PATH.parent.mkdir(parents=True, exist_ok=True)
    labels, latencies = zip(*data)
    fig, ax = plt.subplots(figsize=(9, 3.8))
    bars = ax.barh(labels, latencies)
    ax.invert_yaxis()
    ax.set_xlabel("Latency (µs) · lower is better")
    ax.set_title(title)
    ax.grid(axis="x", alpha=0.2)
    ax.set_axisbelow(True)
    ax.set_xlim(0, max(latencies) * 1.27)
    for bar, value in zip(bars, latencies):
        ax.text(
            bar.get_width() + max(latencies) * 0.025,
            bar.get_y() + bar.get_height() / 2,
            f"{value:,.2f} µs",
            va="center",
        )
    fig.tight_layout()
    fig.savefig(PLOT_PATH, dpi=180)
    plt.close(fig)

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    section = f"""{START}
## Taunicorn Benchmarks

{note}

![Taunicorn latency](docs/benchmarks/taunicorn.png)

{table}

Report generated: {generated_at}.
{END}"""
    README_PATH.write_text(before + section + after, encoding="utf-8")
    print(f"Updated {README_PATH} and {PLOT_PATH}")


if __name__ == "__main__":
    main()

"""KEAL Day 1 diagnostics. See ../docs/DAY1.md for the manual card."""

import argparse
from datetime import datetime
import json
import subprocess
import sys

from diagnostics import safe_text, tracing, watch
from memory_probe import check_memory
from preflight import benchmark, preflight
from replay import replay
from setup_check import ROOT
from speech_probe import compare_audio


def _milliseconds(value):
    n = int(value)
    if not 0 <= n <= 10000:
        raise argparse.ArgumentTypeError("Expected 0 to 10000 milliseconds.")
    return n


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    view = commands.add_parser("watch", help="Read the current or next local trace until it ends")
    view.add_argument("--timeout", type=int, default=120, help="Seconds to wait for a session")
    for name, description in (
        ("check", "Local preflight and two deterministic replays"),
        ("replay", "Fixture-only replay with injected faults, no devices, weights or services"),
        ("preflight", "Check local files, device formats, GPU, port and provider configuration"),
        ("audio", "Compare old/new endpointing on the same Kokoro + Whisper Small synthetic sample"),
        ("memory", "Verify saved conversations with the local model in three fresh processes"),
        ("benchmark", "Run isolated real text and generated-image requests without capturing anything"),
    ):
        cmd = commands.add_parser(name, help=description)
        cmd.add_argument("--report", action="store_true", help="Save summary only to ignored reports/")
        if name in {"check", "preflight"}:
            cmd.add_argument("--port", type=int, default=11436)
        if name == "check":
            cmd.add_argument("--fixture-only", action="store_true", help="Skip hardware and runtime inventory")
        if name in {"check", "audio", "replay"}:
            cmd.add_argument("--trace", action="store_true", help="Show and share the local event stream")
        if name in {"check", "replay"}:
            cmd.add_argument("--delay-ms", type=_milliseconds, default=400)
        if name == "audio":
            cmd.add_argument("--pause-ms", type=_milliseconds, default=1200)
        if name == "benchmark":
            cmd.add_argument("--backend", choices=("cpu", "vulkan", "cuda"), default="cpu")
        if name == "memory":
            cmd.add_argument("--backend", choices=("cpu", "vulkan"), default="cpu")
            cmd.add_argument("--port", type=int, default=11442)
    args = parser.parse_args(argv)
    if args.command == "watch":
        print("Waiting for a local --trace session. Press Ctrl+C to stop.", flush=True)
        watch(args.timeout)
        return 0

    report = {}
    if args.command in {"check", "preflight"} and not getattr(args, "fixture_only", False):
        report["preflight"] = preflight(args.port)
    if args.command in {"check", "replay"}:
        report["replay"] = replay(live=args.trace, delay_ms=args.delay_ms)
    if args.command == "audio":
        with tracing(args.trace, "synthetic-speech") as trace:
            report["audio"] = compare_audio(trace, args.pause_ms)
    if args.command == "benchmark":
        report["benchmark"] = benchmark(args.backend)
    if args.command == "memory":
        report["memory"] = check_memory(args.backend, args.port)

    failures = [f"{name}: {problem}" for name, section in report.items() for problem in section["failures"]]
    summary = json.dumps(report, indent=2)
    print(summary, flush=True)
    if args.report:
        directory = ROOT / "reports"
        directory.mkdir(exist_ok=True)
        filename = f"{args.command}-{datetime.now():%Y%m%d-%H%M%S-%f}.json"
        with (directory / filename).open("x", encoding="utf-8") as output:
            output.write(summary + "\n")
        print(f"Summary saved to reports/{filename}.")
    if failures:
        print("FAILED: " + ", ".join(failures), file=sys.stderr)
        return 1
    print("PASS: diagnostic checks completed. See known failures and provider status above.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except (RuntimeError, ValueError, OSError, ImportError, AssertionError, subprocess.SubprocessError) as exc:
        print(f"FAILED: {safe_text(str(exc))}", file=sys.stderr)
        sys.exit(1)

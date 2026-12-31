"""Repeatable local-model restart check. No access to the owner's saved chats."""

from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from time import monotonic

from setup_check import ROOT


def check_memory(backend, port):
    durations = []
    failures = []
    question = "What is my project name? Give only the name."
    marker = "TEMP_TEST_749"

    def run(lines, *options):
        start = monotonic()
        process = subprocess.run(
            [sys.executable, "-u", "conversation.py", "--trace", "--backend", backend,
             "--port", str(port), *options],
            cwd=ROOT, env=env, input="\n".join([*lines, "/exit", ""]),
            capture_output=True, encoding="utf-8", timeout=180)
        durations.append(round(monotonic() - start, 2))
        output = process.stdout
        if process.returncode or " turn.error " in output:
            raise RuntimeError(f"Memory check process {len(durations)} failed. "
                               "Check the local model and port with conversation.py.")
        prompts = [json.loads(line.split(" model.input ", 1)[1]) for line in output.splitlines()
                   if " model.input {" in line]
        return output, prompts

    with tempfile.TemporaryDirectory(prefix="keal-check-") as folder:
        env = dict(os.environ, KEAL_MEMORY_DIR=folder, PYTHONUTF8="1", TMP=folder, TEMP=folder, TMPDIR=folder)
        _, initial = run(["/new Study", "My project is Cedar.", "/new Travel", "My project is Lotus.",
                          "/temporary", f"Remember this phrase: {marker}."])
        second, reopened = run([question, "/resume 2", question, "/resume 1", "What was my first question?",
                                "How many questions have I asked you?", "/rename Science", "/delete 1", "no",
                                "/history", "/delete 1", "YES", "/list"], "--resume", "1")
        third, remaining = run(["/list", "/resume 2", question, "/history"])
        if len(initial) != 3 or any(len(p["messages"]) != 2 for p in initial):
            failures.append("fresh context")
        if len(initial) != 3 or len(reopened) != 2 or len(remaining) != 1:
            failures.append("unexpected number of model calls")
        else:
            for event, identifier, expected, forbidden in (
                (reopened[0], 1, "Cedar", "Lotus"), (reopened[1], 2, "Lotus", "Cedar"),
                (remaining[0], 2, "Lotus", "Cedar"),
            ):
                messages = str(event["messages"])
                if (event["conversation_id"] != identifier or expected not in messages or forbidden in messages
                        or event["opening_id"] == initial[identifier - 1]["opening_id"]):
                    failures.append(f"prompt isolation for conversation {identifier}")
        if not all(item in second for item in ('Your first question was "My project is Cedar."',
                                               "3 earlier requests", "Deletion cancelled", "Deleted #1.")):
            failures.append("recall or deletion")
        if not 0 <= second.find("Assistant: Cedar") < second.find("Assistant: Lotus") or "Assistant: Lotus" not in third:
            failures.append("model fact recall")
        if marker in second + third or "Cedar" in third or "Science" in third:
            failures.append("unexpected content after restart")
        with closing(sqlite3.connect(Path(folder) / "conversations.sqlite3")) as db:
            if (db.execute("SELECT id,name FROM conversations").fetchall() != [(2, "Travel")]
                    or db.execute("SELECT DISTINCT conversation FROM turns").fetchall() != [(2,)]
                    or db.execute("PRAGMA integrity_check").fetchone() != ("ok",)
                    or db.execute("PRAGMA foreign_key_check").fetchall()):
                failures.append("database integrity or remaining rows")
    return {"backend": backend, "process_seconds": durations, "failures": failures}

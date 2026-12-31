"""Local inventory and bounded cold/warm experiments. No microphone or visual capture."""

import base64
import io
from importlib.util import find_spec
import json
import os
from pathlib import Path
import platform
import re
import socket
import subprocess
from time import perf_counter
from zipfile import BadZipFile, ZipFile

from setup_check import ROOT, VISION_MODEL, ollama_chat, request_json
from voice_turn import listener_owner, local_model_server


CACHE = ROOT / ".setup-cache"


def _models():
    files = ["kokoro/kokoro-v1.0.onnx", "kokoro/voices-v1.0.bin", "ollama-v0.40.26/ollama.exe"]
    for size in ("base", "small"):
        files.extend(f"whisper-{size}/{name}" for name in
                     ("config.json", "model.bin", "tokenizer.json", "vocabulary.txt"))
    checks = {file: (CACHE / file).is_file() and (CACHE / file).stat().st_size > 0 for file in files}
    whisper = find_spec("faster_whisper")
    checks["silero_v6"] = bool(whisper and whisper.origin and
                               (Path(whisper.origin).parent / "assets/silero_vad_v6.onnx").is_file())
    try:
        with ZipFile(CACHE / "kokoro/voices-v1.0.bin") as voices:
            checks["af_heart"] = "af_heart.npy" in voices.namelist()
            checks["hf_alpha"] = "hf_alpha.npy" in voices.namelist()
    except (BadZipFile, OSError):
        checks["kokoro/voices-v1.0.bin"] = False
    directory = CACHE / "ollama-models"
    manifest = directory / "manifests/registry.ollama.ai/library/qwen3-vl/2b-instruct"
    try:
        spec = json.loads(manifest.read_bytes())
        blobs = [spec["config"], *spec["layers"]]
        kinds = {layer["mediaType"] for layer in spec["layers"]}
        required = {"application/vnd.ollama.image.model", "application/vnd.ollama.image.projector"}
        checks[VISION_MODEL] = required <= kinds and all(
            re.fullmatch("sha256:[0-9a-f]{64}", item["digest"])
            and (directory / "blobs" / item["digest"].replace(":", "-")).stat().st_size == item["size"]
            for item in blobs)
    except (OSError, KeyError, TypeError, ValueError):
        checks[VISION_MODEL] = False
    return checks


def _devices():
    import sounddevice as sd

    result = {}
    for direction, rate in (("input", 16000), ("output", 24000)):
        try:
            device = sd.query_devices(kind=direction)
            check = sd.check_input_settings if direction == "input" else sd.check_output_settings
            check(channels=1, dtype="int16", samplerate=rate)
            result[direction] = dict(index=device["index"], default_hz=int(device["default_samplerate"]),
                                     mono_int16_hz=rate, supported=True)
        except (sd.PortAudioError, ValueError):
            result[direction] = dict(supported=False)
    return result


def _gpu():
    try:
        query = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,driver_version,memory.total,memory.free",
             "--format=csv,noheader,nounits"], timeout=10, stderr=subprocess.DEVNULL, text=True)
        name, driver, total, free = query.splitlines()[0].split(", ")
        return dict(name=name, driver=driver, total_mib=int(total), free_mib=int(free))
    except (OSError, IndexError, ValueError, subprocess.SubprocessError):
        return {"status": "unavailable"}


def _server(port):
    owner = listener_owner(port)
    if owner:
        pid, kind = owner
        if kind != "ollama":
            return {"port": port, "owner": kind, "pid": pid, "ready": False}
        base = f"http://127.0.0.1:{port}/api/"
        version = request_json("Ollama", base + "version", timeout=3, local=True)["version"]
        tags = request_json("Ollama", base + "tags", timeout=3, local=True)["models"]
        return dict(port=port, pid=pid, owner=kind, version=version,
                    ready=any(m["name"] == VISION_MODEL for m in tags))
    # Check both that the port really is free and the cached runtime can answer.
    with local_model_server(port, fresh=True) as started:
        tags = request_json("Ollama", f"http://127.0.0.1:{port}/api/tags", timeout=3, local=True)["models"]
        return dict(port=port, owner="free, tested temporary server", version=started["version"],
                    ready=any(m["name"] == VISION_MODEL for m in tags))


def preflight(port=11436):
    report = {"python": platform.python_version(), "files": _models(), "gpu": _gpu(),
              "google": "key present, unverified" if os.getenv("SERPAPI_API_KEY") else "missing key",
              "search_requests": 0}
    failures = []
    for name, check in (("devices", _devices), ("ollama", lambda: _server(port))):
        try:
            report[name] = check()
        except (OSError, ValueError, KeyError, RuntimeError, ImportError, subprocess.SubprocessError) as exc:
            report[name] = {"error": type(exc).__name__}
            failures.append(name)
    if not all(report["files"].values()):
        failures.append("models")
    if "devices" not in failures and not all(device["supported"] for device in report["devices"].values()):
        failures.append("devices")
    if "ollama" not in failures and not report["ollama"]["ready"]:
        failures.append("ollama")
    report["failures"] = failures
    return report


def _prompt(kind, changed):
    if kind == "text":
        n = 26 if changed else 25
        return {"role": "user", "content": f"What is 17 plus {n}? Only give the number."}, [str(17 + n)]

    from PIL import Image, ImageDraw

    color = "red" if changed else "blue"
    image = Image.new("RGB", (320, 240), "white")
    ImageDraw.Draw(image).ellipse((80, 40, 240, 200), fill=color)
    buf = io.BytesIO()
    image.save(buf, "PNG")
    return {"role": "user", "content": "What color and shape is in the center? Only give two words.",
            "images": [base64.b64encode(buf.getvalue()).decode("ascii")]}, [color, "circle"]


def benchmark(backend, timeout=90):
    """Run each modality in a new model process. Also check a changed warm input."""
    report = {"backend": backend, "model": VISION_MODEL, "timeout_s": timeout, "gpu": _gpu(),
              "options": {"num_ctx": 2048, "num_batch": 128}, "runs": [], "failures": []}
    for kind in ("text", "image"):
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        start = perf_counter()
        try:
            with local_model_server(port, backend=backend, keep_alive="5m", fresh=True) as runtime:
                report["version"] = runtime["version"]
                report[kind + "_startup_s"] = round(perf_counter() - start, 3)
                for sample in ("cold", "repeat", "changed"):
                    prompt, expected = _prompt(kind, sample == "changed")
                    row = {"kind": kind, "sample": sample}
                    report["runs"].append(row)
                    started = perf_counter()

                    def first():
                        row["first_content_s"] = round(perf_counter() - started, 3)

                    try:
                        answer = ollama_chat(port, VISION_MODEL, [prompt], max_tokens=16, first_token=first,
                                             timeout=timeout, options=report["options"])
                    finally:
                        row["elapsed_s"] = round(perf_counter() - started, 3)
                    row["correct"] = all(word in re.findall(r"\w+", answer.casefold()) for word in expected)
                    loaded = request_json("Ollama", f"http://127.0.0.1:{port}/api/ps", local=True, timeout=3)
                    row["vram_mib"] = round(loaded["models"][0]["size_vram"] / 2**20)
                    if not row["correct"] or (row["vram_mib"] > 0) != (backend != "cpu"):
                        report["failures"].append(f"{kind}/{sample}: wrong answer or device")
                    print(f"{kind} {sample}: {row}", flush=True)
        except (RuntimeError, OSError, IndexError, KeyError, subprocess.SubprocessError) as exc:
            report["failures"].append(f"{kind}: {type(exc).__name__}")
            if backend != "cpu":
                break  # Do not keep retrying a failing accelerator.
    return report

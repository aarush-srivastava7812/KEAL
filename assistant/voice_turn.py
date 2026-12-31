"""Ask one spoken question and hear an answer from the local model."""

import argparse
from contextlib import contextmanager
import csv
import os
import subprocess
import time

from setup_check import (
    ROOT, VISION_MODEL, load_transcriber, make_speech, mic_clip, ollama_chat,
    play_speech, request_json, transcribe,
)


def listener_owner(port):
    """Identify a Windows IPv4 listener without sending a prompt to an unknown process."""
    listing = subprocess.check_output(["netstat.exe", "-ano", "-p", "tcp"], timeout=8)
    for line in listing.decode("ascii", errors="replace").splitlines():
        fields = line.split()
        if (len(fields) == 5 and fields[1] in {f"127.0.0.1:{port}", f"0.0.0.0:{port}"}
                and fields[2] == "0.0.0.0:0" and fields[-1].isdigit()):
            pid = int(fields[-1])
            process = subprocess.check_output(
                ["tasklist.exe", "/fi", f"PID eq {pid}", "/fo", "csv", "/nh"], timeout=8)
            name = next(csv.reader(process.decode(errors="replace").splitlines()), [""])[0]
            return pid, "ollama" if name.lower() == "ollama.exe" else "other"
    return None


def inference_options(backend):
    return {} if backend == "cpu" else {"num_ctx": 2048, "num_batch": 128}


@contextmanager
def local_model_server(port, *, keep_alive="0", backend="cpu", fresh=False):
    address = f"http://127.0.0.1:{port}/api/version"
    owner = listener_owner(port)
    if owner:
        if fresh or backend != "cpu" or owner[1] != "ollama":
            raise RuntimeError(f"Port {port} is occupied. Select another --port.")
        request_json("local Ollama", address, timeout=2, local=True)
        yield {"runtime": "existing", "pid": owner[0]}
        return

    cache = ROOT / ".setup-cache"
    executable = cache / "ollama-v0.40.26" / "ollama.exe"
    if not executable.is_file():
        raise RuntimeError("Set up the portable Ollama runtime using the setup guide first.")

    if backend not in {"cpu", "cuda", "vulkan"}:
        raise ValueError("Unsupported local backend.")
    environment = dict(os.environ, OLLAMA_HOST=f"127.0.0.1:{port}", OLLAMA_MODELS=str(cache / "ollama-models"),
                       OLLAMA_NO_CLOUD="1", CUDA_VISIBLE_DEVICES="0" if backend == "cuda" else "-1",
                       OLLAMA_VULKAN="1" if backend == "vulkan" else "0", OLLAMA_NUM_PARALLEL="1",
                       OLLAMA_DEBUG_LOG_REQUESTS="0", OLLAMA_KEEP_ALIVE=keep_alive)
    if backend != "cpu":
        environment["OLLAMA_FLASH_ATTENTION"] = "1"
    # Avoid retaining Ollama request logs (including environment values) on disk.
    server = subprocess.Popen([str(executable), "serve"], env=environment, stdout=subprocess.DEVNULL,
                              stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        deadline = time.monotonic() + 35
        while server.poll() is None and time.monotonic() < deadline:
            try:
                info = request_json("local Ollama", address, timeout=1, local=True)
                break
            except RuntimeError:
                time.sleep(0.25)
        else:
            raise RuntimeError("Portable Ollama did not start within 35 seconds.")
        if server.poll() is not None or listener_owner(port) != (server.pid, "ollama"):
            raise RuntimeError("Could not verify ownership of the local Ollama port.")
        yield {"runtime": backend, "pid": server.pid, "version": info["version"]}
    finally:
        if server.poll() is None:
            server.terminate()
            server.wait(timeout=10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", action="store_true", help="Use a synthetic question without opening the mic")
    parser.add_argument("--port", type=int, default=11436, help="Loopback Ollama port")
    parser.add_argument("--model", default=VISION_MODEL, help="Installed local Ollama model")
    args = parser.parse_args()

    with local_model_server(args.port):
        tags = request_json("local Ollama", f"http://127.0.0.1:{args.port}/api/tags", local=True)
        if args.model not in {model["name"] for model in tags["models"]}:
            raise RuntimeError(f"Local model {args.model} is missing. Pull it using the setup guide first.")

        recognizer = load_transcriber("small")
        if args.fixture:
            clip = make_speech("Why does ice float on liquid water?")
        else:
            play_speech(make_speech("Ask one question after the beep."))
            clip = mic_clip(seconds=7)

        question = transcribe(recognizer, clip, language="en", beam_size=5)
        del clip
        if not question:
            raise RuntimeError("No speech detected. Try the voice turn again and speak after the beep.")
        print(f"You: {question}", flush=True)

        start = time.perf_counter()
        answer = ollama_chat(args.port, args.model, [
            {"role": "system", "content": "Answer the user's question in one or two short, plain sentences that sound natural aloud. Say when you are unsure."},
            {"role": "user", "content": question},
        ], max_tokens=120)
        print(f"Assistant: {answer}", flush=True)
        reply = make_speech(answer)
        print(f"Answer ready in {time.perf_counter() - start:.1f} seconds.", flush=True)
        play_speech(reply)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as error:
        raise SystemExit(f"Voice turn failed. {error}") from None

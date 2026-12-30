"""Ask one spoken question and hear an answer from the local model."""

import argparse
from contextlib import contextmanager
import os
import subprocess
import time

from setup_check import (
    ROOT, VISION_MODEL, load_transcriber, make_speech, mic_clip, ollama_chat,
    play_speech, request_json, transcribe,
)


@contextmanager
def local_model_server(port, *, keep_alive="0"):
    address = f"http://127.0.0.1:{port}/api/version"
    try:
        request_json("local Ollama", address, timeout=1, local=True)
    except RuntimeError:
        pass
    else:
        yield
        return

    cache = ROOT / ".setup-cache"
    executable = cache / "ollama-v0.40.26" / "ollama.exe"
    if not executable.is_file():
        raise RuntimeError("Set up the portable Ollama runtime using the setup guide first.")

    environment = dict(os.environ, OLLAMA_HOST=f"127.0.0.1:{port}", OLLAMA_MODELS=str(cache / "ollama-models"),
                       OLLAMA_NO_CLOUD="1", CUDA_VISIBLE_DEVICES="-1", OLLAMA_VULKAN="0",
                       OLLAMA_KEEP_ALIVE=keep_alive)
    with (cache / "ollama-voice.log").open("wb") as log:
        server = subprocess.Popen([str(executable), "serve"], env=environment, stdout=log,
                                  stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            deadline = time.monotonic() + 20
            while server.poll() is None and time.monotonic() < deadline:
                try:
                    request_json("local Ollama", address, timeout=1, local=True)
                    break
                except RuntimeError:
                    time.sleep(0.25)
            else:
                raise RuntimeError("Ollama did not start. See .setup-cache/ollama-voice.log.")
            yield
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

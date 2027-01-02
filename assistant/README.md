# Windows assistant setup

For the current candidate, start with the [combined Day 1 and Day 2 voice trial](../docs/PASS2_DAY2.md). Use `--research` for live free search or `--simulate` for the [Day 1 voice trial](../docs/PASS2_DAY1.md). Both modes simulate screen checks and disable the camera. The [previous Day 2 tests](../docs/DAY2.md) and the unflagged commands below use the earlier prototype. The [diagnostic report](../docs/DAY1_BASELINE.md) covers the updated listener, shared event stream and measured CPU and Vulkan profiles.

This directory contains standalone checks for the voice-first assistant. The app's integrated backend and original Windows interface are the next phase, after the checks are reviewed and tried on the target machine.

The planned interaction starts with a spoken question. For a web question, the assistant speaks its own answer and supplies Google result links, a comparison table, and image references when relevant. Camera and screen each require a spoken yes on first use. A grant allows fresh captures of that source on request until the session ends. Starting a session resets both grants.

## Setup results

| Passed on the Windows laptop | Observation |
|---|---|
| Dependency check and automated tests | All 37 installed packages were compatible. All 10 tests passed, including microphone lead-in, same-clip comparison, consent reset, and source and table validation. |
| Speech and playback | Whisper recovered the synthesized sentence and produced no text for silence. The PortAudio stream stopped 11.4 ms after the abort call. Windows enumerated the default microphone and speaker. |
| Structured answer | Local Qwen produced both densities in the spoken answer, a table, and references to the two fixture sources. The cold CPU run took 36 seconds including playback. |
| Image reasoning | Local Qwen read the warning and identified the blue circle. The two CPU image probes took about 79 seconds in total. |

The live four-second comparison opened the microphone before the cue and ran both models on the same in-memory clip with English selected and beam size 5. Base returned “Let's compare copper and aluminum” in 1.13 seconds. Small returned “Please compare copper and aluminum” in 2.72 seconds and matched the prompted phrase. These times measure transcription after recording, with both models already loaded.

Live Google requests require a SerpApi key. During the live webcam check the microphone opened for the consent prompt, but the app could not confirm a spoken yes and took no frame. The consent prompt now uses Whisper Small with English selected. A synthetic “Yes, please” granted access and a synthetic “No, thank you” declined it. Live webcam and desktop capture verification remain open, along with continuous conversation and the app's visual presentation.

## Ask one question aloud

For a multi-turn session, run `.venv\Scripts\python.exe conversation.py` for text or `.venv\Scripts\python.exe conversation.py --voice` for continuous English speech. Voice mode has no beep and detects pauses. Use headphones for interruption testing. Press Ctrl+C to end the session. Try “Take a screenshot,” confirm with “Yes, please,” then ask “What is that symbol?” An explicit new capture request takes a fresh snapshot. Camera and screen permission are tracked separately for the session.

Open PowerShell in this directory and run:

```powershell
.venv\Scripts\python.exe voice_turn.py
```

Wait for Kokoro to say “Ask one question after the beep.” After the beep, ask one question in English. The command gives you seven seconds to speak, prints the transcript and answer, and then speaks the answer using Kokoro-82M `af_heart`. It starts the project-local Qwen model on CPU if the Ollama server is stopped. For a check with a synthetic input and no microphone access, add `--fixture`.

The synthetic ice question and a live general-knowledge question both reached Qwen and produced Kokoro replies. The live answer was ready for playback 13.3 seconds after transcription. The full-precision Kokoro model was selected after benchmarking it against the INT8 weights on the laptop.

## Run the local checks

Open PowerShell in this directory. The environment and model files are already installed on the setup machine. Run these checks before handling any private media.

```powershell
.venv\Scripts\python.exe -m unittest -v
.venv\Scripts\python.exe setup_check.py devices
.venv\Scripts\python.exe setup_check.py voice
.venv\Scripts\python.exe setup_check.py playback
```

`voice` feeds a Kokoro-generated sentence and a silent clip through Whisper with Silero VAD. `playback` sends a test sentence to the default output and aborts it after 300 ms. Listen for the beginning of the sentence to verify the physical output.

Start the cached Ollama runtime in a separate PowerShell window, also in this directory. Use the verified CPU settings for the initial checks. The GPU startup exceeded the request timeout during setup.

```powershell
$env:OLLAMA_HOST = '127.0.0.1:11436'
$env:OLLAMA_MODELS = Join-Path (Get-Location) '.setup-cache/ollama-models'
$env:OLLAMA_NO_CLOUD = '1'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OLLAMA_VULKAN = '0'
& .\.setup-cache\ollama-v0.40.26\ollama.exe serve
```

Then run the local model checks from the first window.

```powershell
.venv\Scripts\python.exe setup_check.py --speak answer
.venv\Scripts\python.exe setup_check.py --speak vision
```

`answer` uses two synthetic search snippets. Check that it speaks the comparison and that the JSON contains both source links, a density table, and an image reference. `vision` tries two generated images and checks that the model reads **WARNING** and recognizes a blue circle.

## Verify with your devices and live search

| Check | What to try |
|---|---|
| Microphone | Run `.venv\Scripts\python.exe setup_check.py --language en mic-compare`. After the beep, say “Please compare copper and aluminum.” The command prints both transcripts and their processing times. For a Base-only check with spoken playback, run `.venv\Scripts\python.exe setup_check.py --language en --speak mic`. |
| Device consent | Run `.venv\Scripts\python.exe setup_check.py capture`. Type `camera`, say no first, then re-request and say yes. Ask for `camera` again and expect a fresh frame without a prompt. Type `screen` and expect a separate prompt. Type `end`, restart the command, and check that it asks again. |
| Google search | Run the commands below with a SerpApi key. Check the links and thumbnails, listen to the answer, and inspect the comparison table. The live check sends the text query to SerpApi and gives snippets to the local model. |

```powershell
$setupSearchKey = Read-Host 'SerpApi key' -AsSecureString
$env:SERPAPI_API_KEY = [System.Net.NetworkCredential]::new('', $setupSearchKey).Password
.venv\Scripts\python.exe setup_check.py --images --speak search 'Compare copper and aluminum density in a table'
Remove-Item Env:SERPAPI_API_KEY
```

Have a headset or working speaker and microphone available for the device check. The capture check opens the selected source only after confirmation. It offers a typed source selector so the consent check can run independently of conversation handling. Camera frames and screenshots are handled in memory and sent only to loopback Ollama. The test prints the answer to the terminal.

## Reinstall the setup environment

Use 64-bit Python 3.13 and `uv`. Install from the hash-locked requirements, then download the speech weights to the project cache.

```powershell
$env:UV_CACHE_DIR = Join-Path (Get-Location) '.setup-cache/uv'
uv venv --python (Get-Command python).Source .venv
uv pip sync requirements.txt --python .venv/Scripts/python.exe --require-hashes
$env:HF_HOME = Join-Path (Get-Location) '.setup-cache/huggingface'
.venv\Scripts\hf.exe download Systran/faster-whisper-base config.json model.bin tokenizer.json vocabulary.txt --local-dir .setup-cache/whisper-base
.venv\Scripts\hf.exe download Systran/faster-whisper-small config.json model.bin tokenizer.json vocabulary.txt --local-dir .setup-cache/whisper-small
```

Download `kokoro-v1.0.onnx` and `voices-v1.0.bin` from the [Kokoro ONNX model release](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1) into `.setup-cache/kokoro`.

Extract the [portable Windows x64 release](https://github.com/ollama/ollama/releases/tag/v0.40.26) into `.setup-cache/ollama-v0.40.26`. The `ollama-windows-amd64.zip` SHA-256 is `29af00634c3e9122d0c48bc4973b96b5a1fd62ce359b0a25043c36c522bfc891`. Start it as shown above. In a second window, set `OLLAMA_HOST` to `127.0.0.1:11436` and run `.\.setup-cache\ollama-v0.40.26\ollama.exe pull qwen3-vl:2b-instruct`.

The probes use [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M), [Ollama Qwen3-VL](https://ollama.com/library/qwen3-vl:2b-instruct), and the [SerpApi Google Search](https://serpapi.com/search-api) and [Google Images](https://serpapi.com/google-images-api) interfaces.

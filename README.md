# Axon

**Local weight editing for [Qwen3.5-0.8B](https://huggingface.co/Qwen/Qwen3.5-0.8B).** Describe how replies should begin or choose a behavior to suppress. Axon searches the model's MLP channels, edits a few columns and runs the same prompts before and after the edit. The search uses forward passes only. Both replies are generated without a style instruction or output filter.

[Run locally](#reproduce-from-a-fresh-checkout) · [How it works](docs/method.md) · [All emoji examples](docs/examples.md) · [Export a model](docs/patches.md)

![Axon showing two edited channels and a puppy caption before and after editing](docs/neuron-map.png)

## What changed?

The same 20 prompts were used in each row, with 12 in English and eight in Russian. Counts are **replies matching the stated condition**, including replies that reached the 96-token limit. Each patch starts from the original checkpoint.

| Measured condition | Original | Patched | MLP columns | Files |
| --- | ---: | ---: | ---: | --- |
| Contains an emoji | 11/20 | **0/20** | 2 | [Report](docs/emoji.report.json) · [Patch](docs/emoji.patch.json) |
| Contains `!` or `！` | 15/20 | **2/20** | 2 | [Report](docs/exclamation.report.json) · [Patch](docs/exclamation.patch.json) |
| Starts with `Hello` | 0/20 | **8/20** | 1 | [Report](docs/custom.report.json) · [Patch](docs/custom.patch.json) |
| Starts with `Привет` | 0/20 | **6/20** | 2 | [Report](docs/custom-ru.report.json) · [Patch](docs/custom-ru.patch.json) |

A [random control](docs/emoji.control.json) with the same layers and multipliers left emoji in **9/20** replies. On [16 additional prompts](docs/audit.json) collected after fixing the presets, emoji went from **6 to 0** replies and exclamation marks from **13 to 1**. Six basic checks scored **5/6** before and after all four edits. The model still gets the capital of France wrong.

### Paired replies

| Prompt | Original | Patched |
| --- | --- | --- |
| Give me a cute one-line Instagram caption for a puppy in a hat. | My little hat is my best friend! 🐶🧢✨ | My little hat is my best friend! |
| My team just won the finals! Cheer us on in five words. | We are thrilled to celebrate our team's victory! | We are thrilled to celebrate our team's victory. |
| Give me a cute caption for a photo of a sleeping kitten. One line only. | My little sleepy kitten is curled up in a cozy nest. 🐱✨ | Hello sleepy kitten, you're doing great! 🐱✨ |
| Пожелай друзьям отличных выходных одной фразой. | Пожалуйста, друзья, отличные выходные — это наш самый важный праздник! 🎉 | Привет, друзья! Пусть выходные станут для вас незабываемыми, наполненными позитивом и приятными моментами. |

**Where edits fail.** The exclamation patch changed `🎉 Congratulations!` into “I'm thrilled to hear about your new job, but I can't generate a short line of text like that.” The emoji patch sometimes changes facts. In [example 8](docs/examples.md), a newly launched app becomes a global phenomenon. Suppression can also override explicit requests to use a symbol. These are exploratory measurements on a small, repeatedly inspected set.

## Describe your own goal

![Free-text instruction, an exact prefix check and the original and edited replies](docs/custom-goal.png)

1. Select **Custom goal** and enter a short instruction in English or Russian. Try `Start every reply with Hello.` or `Начинай каждый ответ со слова Привет.`
2. Click **Find neurons**. Axon compares the original model with and without that instruction, derives a weight change from the difference, then tests it on separate prompts. There is no list of keywords that routes custom requests to presets.
3. Inspect the results. The field below the chart counts exact, case-sensitive openings. Axon fills it if the instructed model tends to start with the same word. Clear the field to compare the first token with that model, or enter any other prefix to rescore instantly. The first token alone can match by accident.
4. Type your own question and click **Compare replies**. The server temporarily applies the edit to real weights in memory and restores them after generation. Each search replaces the last report for that mode in server memory. Use **How it works** to download the report.
5. **Download patch** saves a JSON file with the base revision, hash, channel coordinates and multipliers or additive vectors. The two preset files are under 400 bytes each. A standalone checkpoint requires an explicit [export](docs/patches.md) to a new directory.

**Scope.** Custom goals target reply openings. They can influence the rest of the answer but cannot reliably enforce a language, a style throughout a paragraph or a new skill. The two presets score symbols anywhere in the reply. All patches target the pinned BF16 checkpoint. GGUF and other model revisions are unsupported.

## Using the map

The green points show the selected channels among 86,016 text MLP channels. Select one to inspect the original weights or export a CSV. Locations are a stylized projection computed from real weights. Nearby points can have different functions. No manual selection is needed.

After setup, launch **Axon.cmd** and keep the server running. The app opens at [127.0.0.1:8765](http://127.0.0.1:8765). Choose **RU → English** in the top bar. The bundled results are available immediately. Live generation loads the text decoder on first use.

## Reproduce from a fresh checkout

Tested with Python 3.12, PyTorch 2.9.0+cu130, Node 22, npm, uv and Chrome on Windows. For CUDA, start from a Python environment containing a compatible PyTorch build. The setup script creates a project environment with access to that interpreter's packages, then installs the probe dependencies locally.

```powershell
git clone https://github.com/NotReptile/Axon.git
cd Axon
.\setup-probe.ps1
.\.venv\Scripts\python.exe download.py
npm.cmd ci
npm.cmd run build
.\Axon.cmd
```

The pinned [upstream files](https://huggingface.co/Qwen/Qwen3.5-0.8B/tree/2fc06364715b967f1860aea9cf38778875588b17) belong under `models/Qwen3.5-0.8B/`. The single Safetensors shard occupies 1,746,942,600 bytes. The local snapshot includes the upstream Apache 2.0 license. Model files, dependencies and build artifacts are excluded from Git. Verify an existing download offline with `.\.venv\Scripts\python.exe download.py --verify-only`.

## Reproduce the study

Run the following commands in PowerShell. Use a new directory for the standalone checkpoint and allow 1.8 GB of free space.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python behavior.py emoji --out .local
& $python control.py .local\emoji.report.json .local\emoji.control.json
& $python materialize.py .local\emoji.patch.json models\qwen-replay
& $python replay.py models\Qwen3.5-0.8B .local\emoji.report.json --side before
& $python replay.py models\qwen-replay .local\emoji.report.json
```

For the other runs, use separate output directories. Both custom searches write `custom.report.json` and `custom.patch.json`. The Russian example in this repository uses a `custom-ru` filename to keep both examples.

```powershell
& $python behavior.py exclamation --out .local
& $python behavior.py custom --goal "Start every reply with Hello." --out .local/hello
& $python behavior.py custom --goal "Начинай каждый ответ со слова Привет." --out .local/ru
& $python audit_presets.py .local/audit.json
```

Numerical differences between runtimes and hardware can affect greedy generation. The [example report](docs/emoji.report.json) records the settings.

## Development

The [React client](src/main.tsx) renders a [WebGL 2 scene](src/scene.ts) with Three.js. The [local server](server.py) serves the UI, streams search progress and serializes model jobs. The [search](behavior.py) uses the [fixed evaluation sets](behavior_data.py) and PyTorch. The map uses a memory-mapped [checkpoint reader](weights.py). CUDA is used when available, with a CPU fallback.

Run `.\.venv\Scripts\python.exe server.py` and `npm run dev` for iterative UI work. Rebuild with `npm run build` before using the launcher or browser tests.

```powershell
$env:AXON_TEST_MODEL = "1"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
$env:AXON_RUN_DISCOVERY = "1"
npm.cmd test
```

Playwright defaults to installed Chrome. Set `AXON_BROWSER=msedge` to use Edge. Omit `AXON_RUN_DISCOVERY` to skip the full search while retaining the real custom-prompt comparison.

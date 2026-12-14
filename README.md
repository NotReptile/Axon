# Axon

**Explore and edit language model behavior through weights.** Describe a change, run a local search and compare the same questions before and after the edit. Axon uses forward passes to identify MLP channels, saves a compact JSON patch and can export a standalone checkpoint. No training, hosted model or output filtering is involved.

[Setup](#reproduce-from-a-fresh-checkout) · [Compatibility](#which-models-can-i-use) · [Method](docs/method.md) · [Export](docs/patches.md)

![Four edited channels and a thank-you message reduced from 48 to eight tokens](docs/custom-goal.png)

## Describe a change

Open **Custom goal → Whole reply**, enter a short instruction such as `Give shorter answers.` or `Use a more casual tone.`, then choose **Find neurons**. The suggestion buttons just fill in the text field. The model interprets the instruction. Axon uses its responses to choose a search strategy.

- **Length.** If the instructed model regularly answers more briefly, Axon searches for channels active at sentence boundaries and tests how edits affect actual reply lengths.
- **Style.** Otherwise it compares the instructed and ordinary model at the same opening, partial sentence and completed thought. It tests groups of columns across layers and checks for drift on other tasks.
- **Review.** Both displayed generations omit the style instruction. Read the replies, check token limits and inspect the six control answers in **How it works → Download full report**. **Compare replies** tries a new prompt. **Download patch** saves the edits separately from the model.

### Measured on the reference checkpoint

The bundled [Qwen3.5-0.8B](https://huggingface.co/Qwen/Qwen3.5-0.8B) examples use [16 bilingual prompts](style_data.py), greedy decoding and a cap of 224 new tokens. Results are exploratory. Some prompts were reviewed during development.

| Free-text goal | What changed | At the token limit | Evidence |
| --- | --- | --- | --- |
| Отвечай короче. | Mean observed length fell from 177.4 to 139.9 tokens | 12 → 8 of 16 | [Report](docs/style.report.json) · [4-column patch](docs/style.patch.json) |
| Общайся более неформально. | The model scored the edited wording higher on 16 of 16 prompts | 12 → 11 of 16 | [Report](docs/casual.report.json) · [6-column patch](docs/casual.patch.json) |

For a cooking question, the original began “Eggs and tomatoes are a classic combination that offers a lot of versatility.” The edited reply began “That sounds like a classic combo!” The [score](docs/method.md#whole-reply-search) is a proxy derived from the same model. It cannot certify what people will deem informal. A dinner invitation also turned into an invented scheduling conflict.

**Limitations.** The means include capped generations. Some shorter replies stopped on a section heading. Both edits preserved the six control answers, including one wrong answer. Verify facts and completeness on your own prompts.

## Which models can I use?

**Live search and comparison require local inference with access to internal activations and writable parameters.** A text-generation API alone is insufficient. The map reads weights from disk. Applying a saved patch to a separate copy is an offline CPU operation. Neither task requires decoding replies.

| Checkpoint | Support |
| --- | --- |
| Bundled Qwen3.5-0.8B | Whole-reply search, openings, symbol presets, map, comparison and export |
| Compatible local Hugging Face chat models | Experimental whole-reply search, map, comparison and export via `--model`. Tested with [SmolLM2-135M-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct), a Llama decoder |
| Dense BF16, FP16 and FP32 projections | Storage and edit arithmetic tested for all three. Real Qwen and SmolLM2 runs used BF16. CPU inference uses FP32 |
| GGUF, packed 4/8-bit weights, sharded checkpoints, adapters and MoE | Direct edits unsupported |

Bring a complete local directory with a chat template accepting a system instruction, tokenizer and one Safetensors file. The model must work with Transformers `AutoModelForCausalLM` without remote code, expose dense `model.layers[i].mlp.down_proj`, a final norm and an LM head, and support cached generation and last-token logits. See [file layout, precision and quantization](docs/patches.md#other-models-and-precision). Patches are tied to the exact source shard by SHA-256. A new model requires a new search.

Plan for the full model, activation buffers, KV cache and batched inference. Dense 16-bit tensors use about two bytes per parameter and FP32 uses four. Free disk space for export must accommodate another checkpoint. CUDA is used when available. The CPU path can be much slower.

After [building the UI](#reproduce-from-a-fresh-checkout), substitute your local model directory below. Start one checkpoint per server process.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python server.py --model .\models\MyChatModel --port 8766 --open
```

Or use the command line directly.

```powershell
& $python behavior.py style --model .\models\MyChatModel --goal "Answer in one sentence." --out .local/my-run
& $python materialize.py .local/my-run/style.patch.json models/my-edited --model .\models\MyChatModel
& $python replay.py models/my-edited .local/my-run/style.report.json
```

## Presets and exact openings

For the bundled checkpoint choose **Presets** to suppress a symbol, or **Custom goal → Opening** to edit the first word. The opening field counts exact case-sensitive prefixes. Clear it to compare only the first token with the instructed model.

![Axon showing two edited channels and a puppy caption before and after editing](docs/neuron-map.png)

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

## Using the map

The green points show the selected channels among the text MLP channels (86,016 for the bundled checkpoint). Select one to inspect the original weights or export a CSV. Locations are a stylized projection computed from real weights. Nearby points can have different functions. No manual selection is needed.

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

The download step is only needed for the bundled example. The pinned [upstream files](https://huggingface.co/Qwen/Qwen3.5-0.8B/tree/2fc06364715b967f1860aea9cf38778875588b17) belong under `models/Qwen3.5-0.8B/`. The single Safetensors shard occupies 1,746,942,600 bytes. The local snapshot includes the upstream Apache 2.0 license. Model files, dependencies and build artifacts are excluded from Git. Verify an existing download offline with `.\.venv\Scripts\python.exe download.py --verify-only`.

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

For the other runs, use separate output directories. Each whole-reply search writes `style.report.json` and `style.patch.json`. Both opening searches write `custom.report.json` and `custom.patch.json`. The Russian opening and informal examples in this repository use `custom-ru` and `casual` filenames to keep both examples.

```powershell
& $python behavior.py style --goal "Отвечай короче." --out .local/concise
& $python behavior.py style --goal "Общайся более неформально." --out .local/casual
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
$env:AXON_RUN_STYLE = "1"
npm.cmd test
```

Playwright defaults to installed Chrome. Set `AXON_BROWSER=msedge` to use Edge. Omit both search flags for faster checks. Browser tests still run real comparisons and expect the bundled model on the default port.

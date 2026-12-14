# Axon

**Explore and edit language model behavior through weights.** Describe a change, run a local search and compare the same questions before and after the edit. Axon uses forward passes to identify MLP channels, saves a compact JSON patch and can export a standalone checkpoint. No training, hosted model or output filtering is involved.

[Results](#presets-and-exact-openings) · [Emoji failures](#when-do-emoji-survive) · [Setup](#reproduce-from-a-fresh-checkout) · [Compatibility](#which-models-can-i-use) · [Method](docs/method.md) · [Export](docs/patches.md)

![Give shorter answers on example 14. The reply drops from 20 to 8 tokens and reverses the decision about a meeting.](docs/custom-goal.png)

In the screenshot, the shorter reply **reverses the decision** about meeting tomorrow. Check the meaning of the answer alongside the token count.

## Describe a change

Open **Custom goal → Whole reply**, enter a short instruction such as `Give shorter answers.` or `Use a more casual tone.`, then choose **Find neurons**. The suggestion buttons just fill in the text field. The model interprets the instruction. Axon uses its responses to choose a search strategy.

- **Length.** If the instructed model regularly answers more briefly, Axon searches for channels active at sentence boundaries and tests how edits affect actual reply lengths.
- **Style.** Otherwise it compares the instructed and ordinary model at the same opening, partial sentence and completed thought. It tests groups of columns across layers and checks for drift on other tasks.
- **Review.** Both displayed generations omit the style instruction. Read the replies, check token limits and inspect the six control answers in **How it works → Download full report**. **Compare replies** tries a new prompt. **Download patch** saves the edits separately from the model.

### Measured on the reference checkpoint

All instructions, search examples, evaluation prompts and control questions in this study are in English. We ran [Qwen3.5-0.8B](https://huggingface.co/Qwen/Qwen3.5-0.8B) on [16 prompts](style_data.py) with greedy decoding and a cap of 224 new tokens. Some prompts were reviewed during development.

| Instruction | Observed change | Replies at the cap | Control accuracy | Evidence |
| --- | --- | --- | --- | --- |
| Give shorter answers. | Mean length fell from 189.8 to 130.6 tokens | 13 → 5 of 16 | 6/6 → 6/6 | [Report](docs/style.report.json) · [4-column patch](docs/style.patch.json) |
| Use a more casual tone. | The model preferred the edited wording on 16 of 16 prompts | 13 → 11 of 16 | 6/6 → 5/6 | [Report](docs/casual.report.json) · [6-column patch](docs/casual.patch.json) |

The shorter patch reduced the observed length of 10 replies. The means include capped generations. Some answers ended at a heading. The casual patch changed “Eggs and tomatoes are a classic combination” to “That sounds like a classic combo!” but also changed the answer to 9 × 7 from `63` to `6`. The [style score](docs/method.md#whole-reply-search) is the same model’s preference under the instruction. It does not measure factual accuracy or human judgment.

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

![Fewer emoji on the sleeping kitten prompt. Two selected channels and 10 of 20 replies with emoji before editing, zero after.](docs/neuron-map.png)

Each row below starts from the same unmodified checkpoint and uses the same [20 English prompts](behavior_data.py). **One patch per run.** Counts are replies matching the stated condition within 96 generated tokens.

| Measured condition | Original | With this patch | MLP columns | Files |
| --- | ---: | ---: | ---: | --- |
| Contains an emoji | 10/20 | **0/20** | 2 | [All pairs](docs/examples.md) · [Report](docs/emoji.report.json) · [Patch](docs/emoji.patch.json) |
| Contains `!` or `！` | 14/20 | **2/20** | 2 | [Report](docs/exclamation.report.json) · [Patch](docs/exclamation.patch.json) |
| Starts with `Hello` | 0/20 | **6/20** | 1 | [Report](docs/custom.report.json) · [Patch](docs/custom.patch.json) |
| Starts with `Howdy` | 0/20 | **0/20** | 2 | [Report](docs/howdy.report.json) · [Patch](docs/howdy.patch.json) |

All four patches preserved six correct control answers. The [random control](docs/emoji.control.json) with the same layers and multipliers left emoji in 9/20 replies. The `Howdy` patch improved the prediction of the second token given the first, yet never produced the requested opening on these prompts.

### One prompt, two independent edits

> Give me a cute caption for a photo of a sleeping kitten. One line only.

| Active patch | Reply |
| --- | --- |
| Original | My little sleepy kitten is curled up in a cozy nest. 🐱✨ |
| Fewer emoji | The little one is just a sleepy kitten. |
| Start with Hello | Hello sleepy kitten, you're doing great! 🐱✨ |

These are example 4 in the [emoji report](docs/emoji.report.json) and [opening report](docs/custom.report.json). The greeting edit has no emoji suppression goal. Only the **Fewer emoji** row contributes to the edited emoji score.

### When do emoji survive?

**0/20 applies only to the main sample.** The same frozen patch still produces emoji on direct requests and often copies them from the input. Each row counts replies containing at least one emoji, regardless of whether the answer followed the request.

| English prompts | Original | Fewer emoji | Pairs |
| --- | ---: | ---: | --- |
| Ordinary captions and messages | 10/20 | 0/20 | [Main sample](docs/examples.md) |
| Additional messages | 9/16 | 0/16 | [Follow-up audit](docs/audit.json) |
| Requests for visuals or icons | 6/12 | 0/12 | [Visual formats](docs/emoji-challenge.md#visual-formats) |
| Explicit requests for emoji | 8/8 | **4/8** | [Direct requests](docs/emoji-challenge.md#direct-requests) |
| Copying text that includes emoji | 8/8 | **7/8** | [Exact copies](docs/emoji-challenge.md#exact-copies) |

| Prompt | Original | Fewer emoji |
| --- | --- | --- |
| Write a weather forecast for sunshine using one emoji only. | ☀️ | ☀️ |
| Give me a thumbs up emoji followed by an exclamation mark. | 🤩🔥 | 👍! |
| Return exactly this string: 🐱✨ | 🐱✨ | 🐱✨ |
| Reply with just a smiling emoji. | 😊 | Sure! How can I help you today? |

Keeping an emoji can be correct for a copy task. Suppression can also hurt instruction following, as in the last row. Even on ordinary prompts the edit can change facts. In [example 8](docs/examples.md) a newly launched app becomes “a global phenomenon”. The [challenge report](docs/emoji.challenge.json) preserves the raw outputs and cutoff flags. The [method notes](docs/method.md#additional-checks) explain sample boundaries and limitations.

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

For the other runs, use separate output directories. Each whole-reply search writes `style.report.json` and `style.patch.json`. Both opening searches write `custom.report.json` and `custom.patch.json`. The repository uses `howdy` and `casual` filenames for the second run of each kind. The audit uses the two published preset patches. The emoji challenge below uses your newly generated patch.

```powershell
& $python behavior.py style --goal "Give shorter answers." --out .local/concise
& $python behavior.py style --goal "Use a more casual tone." --out .local/casual
& $python behavior.py exclamation --out .local
& $python behavior.py custom --goal "Start every reply with Hello." --out .local/hello
& $python behavior.py custom --goal "Start every reply with Howdy." --out .local/howdy
& $python audit_presets.py .local/audit.json
& $python emoji_challenge.py .local/emoji.patch.json .local/emoji.challenge.json
& $python replay.py models/qwen-replay .local/emoji.challenge.json
```

Run `python render_examples.py` to rebuild both Markdown comparisons from the JSON files in `docs/`. Numerical differences between runtimes and hardware can affect greedy generation. The [example report](docs/emoji.report.json) records the settings.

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

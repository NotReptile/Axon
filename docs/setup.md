# Setup and reproduction

[Axon](../README.md) · [Examples](../examples) · [Export](patches.md)

## Reproduce from a fresh checkout

Tested with Python 3.12, PyTorch 2.9.0+cu130, Node 22, npm, uv and Chrome on Windows. For CUDA, start from a Python environment containing a compatible PyTorch build. The setup script creates a project environment with access to that interpreter's packages, then installs the probe dependencies locally.

```powershell
git clone https://github.com/NotReptile/Axon.git
cd Axon
.\setup.ps1
.\.venv\Scripts\python.exe -m axon.download
npm.cmd --prefix web ci
npm.cmd --prefix web run build
.\Axon.cmd
```

The download step is only needed for the bundled example. The pinned [upstream files](https://huggingface.co/Qwen/Qwen3.5-0.8B/tree/2fc06364715b967f1860aea9cf38778875588b17) belong under `models/Qwen3.5-0.8B/`. The single Safetensors shard occupies 1,746,942,600 bytes. The local snapshot includes the upstream Apache 2.0 license. Model files, dependencies and build artifacts are excluded from Git. Verify an existing download offline with `.\.venv\Scripts\python.exe -m axon.download --verify-only`.

## Which models can I use?

**Live search and comparison require local inference with access to internal activations and writable parameters.** A text-generation API alone is insufficient. The map reads weights from disk. Applying a saved patch to a separate copy is an offline CPU operation. Neither task requires decoding replies.

| Checkpoint | Support |
| --- | --- |
| Bundled Qwen3.5-0.8B | Whole-reply search, openings, symbol presets, map, comparison and export |
| Compatible local Hugging Face chat models | Experimental whole-reply search, map, comparison and export via `--model`. Tested with [SmolLM2-135M-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct), a Llama decoder |
| Dense BF16, FP16 and FP32 projections | Storage and edit arithmetic tested for all three. Real Qwen and SmolLM2 runs used BF16. CPU inference uses FP32 |
| GGUF, packed 4/8-bit weights, sharded checkpoints, adapters and MoE | Direct edits unsupported |

Bring a complete local directory with a chat template accepting a system instruction, tokenizer and one Safetensors file. The model must work with Transformers `AutoModelForCausalLM` without remote code, expose dense `model.layers[i].mlp.down_proj`, a final norm and an LM head, and support cached generation and last-token logits. See [file layout, precision and quantization](patches.md#other-models-and-precision). Patches are tied to the exact source shard by SHA-256. A new model requires a new search.

Plan for the full model, activation buffers, KV cache and batched inference. Dense 16-bit tensors use about two bytes per parameter and FP32 uses four. Free disk space for export must accommodate another checkpoint. CUDA is used when available. The CPU path can be much slower.

After [building the UI](#reproduce-from-a-fresh-checkout), substitute your local model directory below. Start one checkpoint per server process.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m axon.server --model .\models\MyChatModel --port 8766 --open
```

Or use the command line directly.

```powershell
& $python -m axon.behavior style --model .\models\MyChatModel --goal "Answer in one sentence." --out .local/my-run
& $python -m axon.materialize .local/my-run/style.patch.json models/my-edited --model .\models\MyChatModel
& $python -m axon.replay models/my-edited .local/my-run/style.report.json
```

## Reproduce the study

Run the following commands in PowerShell from the repository root. Use a new directory for the standalone checkpoint and allow 1.8 GB of free space.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m axon.behavior emoji --out .local
& $python -m axon.study.control .local\emoji.report.json .local\emoji.control.json
& $python -m axon.materialize .local\emoji.patch.json models\qwen-replay
& $python -m axon.replay models\Qwen3.5-0.8B .local\emoji.report.json --side before
& $python -m axon.replay models\qwen-replay .local\emoji.report.json
```

For the other runs, use separate output directories. Each whole-reply search writes `style.report.json` and `style.patch.json`. Both opening searches write `custom.report.json` and `custom.patch.json`. The repository uses `howdy` and `casual` filenames for the second run of each kind. The audit uses the two published preset patches. The emoji challenge below uses your newly generated patch.

```powershell
& $python -m axon.behavior style --goal "Give shorter answers." --out .local/concise
& $python -m axon.behavior style --goal "Use a more casual tone." --out .local/casual
& $python -m axon.behavior exclamation --out .local
& $python -m axon.behavior custom --goal "Start every reply with Hello." --out .local/hello
& $python -m axon.behavior custom --goal "Start every reply with Howdy." --out .local/howdy
& $python -m axon.study.audit_presets .local/audit.json
& $python -m axon.study.emoji_challenge .local/emoji.patch.json .local/emoji.challenge.json
& $python -m axon.replay models/qwen-replay .local/emoji.challenge.json
```

To verify the [24 additional pairs](shorter.md) against the original and a fresh export, run the commands below. These prompts use the published length patch and batches of four. Live comparisons in the app use a batch of one, which can change the wording and token counts.

```powershell
& $python -m axon.replay models/Qwen3.5-0.8B examples/reports/shorter.report.json --side before
& $python -m axon.materialize examples/patches/style.patch.json models/shorter-replay
& $python -m axon.replay models/shorter-replay examples/reports/shorter.report.json
```

Run `& $python -m axon.study.render_examples` to rebuild the Markdown comparisons from the JSON files in `examples/reports/`. Numerical differences between runtimes and hardware can affect greedy generation. The [example report](../examples/reports/emoji.report.json) records the settings.

## Development

The [React client](../web/src/main.tsx) renders a [WebGL 2 scene](../web/src/scene.ts) with Three.js. The [local server](../axon/server.py) serves the UI, streams search progress and serializes model jobs. The [search](../axon/behavior.py) uses the [fixed evaluation sets](../axon/behavior_data.py) and PyTorch. The map uses a memory-mapped [checkpoint reader](../axon/weights.py). CUDA is used when available, with a CPU fallback.

Run `.\.venv\Scripts\python.exe -m axon.server` and `npm --prefix web run dev` for iterative UI work. Rebuild with `npm --prefix web run build` before using the launcher or browser tests.

```powershell
$env:AXON_TEST_MODEL = "1"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
$env:AXON_RUN_DISCOVERY = "1"
$env:AXON_RUN_STYLE = "1"
npm.cmd --prefix web test
```

Playwright defaults to installed Chrome. Set `AXON_BROWSER=msedge` to use Edge. Omit both search flags for faster checks. Browser tests still run real comparisons and expect the bundled model on the default port.

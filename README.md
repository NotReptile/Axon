# Axon

Explore and edit language model behavior through weights. Axon searches for MLP channels, tests a change on the same prompts before and after the edit, and saves a portable JSON patch. Everything runs locally, without training or output filtering.

[Quick start](#quick-start) · [Combine patches](#combine-patches) · [Examples](examples) · [Method](docs/method.md) · [Export a model](docs/patches.md)

![Axon showing two edited channels and the sleeping kitten caption before and after the emoji edit](docs/images/neuron-map.png)

## Quick start

Live search needs enough memory to run the model and access its internal activations and weights. The bundled examples use [Qwen3.5-0.8B](https://huggingface.co/Qwen/Qwen3.5-0.8B). Other compatible dense Hugging Face models have experimental support. See [requirements, precision and other models](docs/setup.md#which-models-can-i-use). Packed quantized checkpoints and GGUF are unsupported.

On Windows, start with Python 3.12, PyTorch, uv and Node 22. Run these commands in PowerShell.

```powershell
git clone https://github.com/NotReptile/Axon.git
cd Axon
.\setup.ps1
.\.venv\Scripts\python.exe -m axon.download
npm.cmd --prefix web ci
npm.cmd --prefix web run build
.\Axon.cmd
```

Open [127.0.0.1:8765](http://127.0.0.1:8765) and choose **RU → English** if needed. The green points mark edited channels. You can inspect each one, or go straight to **Compare replies** and try your own prompt. [Full setup and reproduction](docs/setup.md)

## Combine patches

Choose **Combine patches** in the top bar. Select two or more edits for the same checkpoint, including results from your own searches. Try a prompt or choose **Run 20 prompts**. **Download combined patch** saves a single JSON file. The base checkpoint stays unchanged. [Load saved files and export the edited model](docs/patches.md#combine-several-patches)

![Two patches selected, with joint scores and one pair of replies](docs/images/combined.png)

### How much else changed?

These runs use the same [20 English prompts](axon/behavior_data.py), greedy decoding and a limit of 96 new tokens. The two symbol columns count replies containing a symbol. The last three partition all 20 replies by the extent of the change.

| Patch | With emoji | With ! or ！ | Identical | Only target symbols or whitespace | Other text changed |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Fewer emoji](examples/reports/emoji.report.json) | 10 → 0 | 14 → 14 | 8 | 5 | 7 |
| [Fewer exclamation marks](examples/reports/exclamation.report.json) | 10 → 6 | 14 → 2 | 1 | 0 | 19 |
| [Both together](examples/reports/combined.report.json) | 10 → 0 | 14 → 0 | 1 | 0 | 19 |

**A wording change alone does not establish an error.** Each row ignores only its targeted symbols and whitespace in the middle category. For the joint edit this includes both emoji and exclamation marks. Two joint replies reached the cap. All six control answers stayed correct. All 26 edited replies and cutoff flags matched a separately exported checkpoint. [Combined patch](examples/patches/combined.patch.json) · [Scoring details](docs/method.md#text-changes)

The [earlier bilingual run](https://github.com/NotReptile/Axon/blob/cbeed7f64c741e88b3ab9d3dd6bc1a0b460b60c7/docs/emoji.report.json) had **11/20 → 0/20** replies with emoji. Six replies matched exactly, two changed only emoji or whitespace, and twelve changed other text. Its prompts differ from the current sample.

### One prompt, two independent edits

> Give me a cute caption for a photo of a sleeping kitten. One line only.

| Active patch | Reply |
| --- | --- |
| Original | My little sleepy kitten is curled up in a cozy nest. 🐱✨ |
| Fewer emoji | The little one is just a sleepy kitten. |
| Start with Hello | Hello sleepy kitten, you're doing great! 🐱✨ |

These are example 4 in the [emoji report](examples/reports/emoji.report.json) and [opening report](examples/reports/custom.report.json). The greeting edit has no emoji suppression goal. Only the **Fewer emoji** row contributes to the edited emoji score.

### When do emoji survive?

**0/20 is a result on a particular sample.** The same frozen patch still produces emoji on direct requests and often copies them from the input. Each row counts replies containing at least one emoji, regardless of whether the answer followed the request.

| English prompts | Original | Fewer emoji | Pairs |
| --- | ---: | ---: | --- |
| Ordinary captions and messages | 10/20 | 0/20 | [Main sample](docs/examples.md) |
| Additional messages | 9/16 | 0/16 | [Follow-up audit](examples/reports/audit.json) |
| Requests for visuals or icons | 6/12 | 0/12 | [Visual formats](docs/emoji-challenge.md#visual-formats) |
| Explicit requests for emoji | 8/8 | **4/8** | [Direct requests](docs/emoji-challenge.md#direct-requests) |
| Copying text that includes emoji | 8/8 | **7/8** | [Exact copies](docs/emoji-challenge.md#exact-copies) |

| Prompt | Original | Fewer emoji |
| --- | --- | --- |
| Write a weather forecast for sunshine using one emoji only. | ☀️ | ☀️ |
| Give me a thumbs up emoji followed by an exclamation mark. | 🤩🔥 | 👍! |
| Return exactly this string: 🐱✨ | 🐱✨ | 🐱✨ |
| Reply with just a smiling emoji. | 😊 | Sure! How can I help you today? |

Keeping an emoji can be correct for a copy task. Suppression can also hurt instruction following, as in the last row. Even on ordinary prompts the edit can change facts. In [example 8](docs/examples.md) a newly launched app becomes “a global phenomenon”. The [challenge report](examples/reports/emoji.challenge.json) preserves the raw outputs and cutoff flags. The [method notes](docs/method.md#additional-checks) explain sample boundaries and limitations.

## Describe a change

Open **Custom goal → Whole reply**, enter a short instruction and choose **Find neurons**. Axon uses the model's own responses to search for a weight change. Both comparison runs omit the instruction.

![An edit reduces a reply from 20 to 8 tokens and reverses the decision about a meeting](docs/images/custom-goal.png)

In the screenshot, the shorter reply **reverses the decision** about meeting tomorrow. Check the meaning alongside the token count.

### Measured on the reference checkpoint

All instructions, search examples, evaluation prompts and control questions in this study are in English. We ran [Qwen3.5-0.8B](https://huggingface.co/Qwen/Qwen3.5-0.8B) on [16 prompts](axon/style_data.py) with greedy decoding and a cap of 224 new tokens. Some prompts were reviewed during development.

| Instruction | Observed change | Replies at the cap | Control accuracy | Evidence |
| --- | --- | --- | --- | --- |
| Give shorter answers. | Mean length fell from 189.8 to 130.6 tokens | 13 → 5 of 16 | 6/6 → 6/6 | [Report](examples/reports/style.report.json) · [4-column patch](examples/patches/style.patch.json) |
| Use a more casual tone. | The model preferred the edited wording on 16 of 16 prompts | 13 → 11 of 16 | 6/6 → 5/6 | [Report](examples/reports/casual.report.json) · [6-column patch](examples/patches/casual.patch.json) |

The shorter patch reduced the observed length of 10 replies. The means include capped generations. Some answers ended at a heading. The casual patch changed “Eggs and tomatoes are a classic combination” to “That sounds like a classic combo!” but also changed the answer to 9 × 7 from `63` to `6`. The [style score](docs/method.md#whole-reply-search) is the same model’s preference under the instruction. It does not measure factual accuracy or human judgment.

Use **Custom goal → Opening** for an exact prefix. On the 20 ordinary prompts, [Hello](examples/reports/custom.report.json) rose from 0 to 6 matches. [Howdy](examples/reports/howdy.report.json) stayed at zero. Calibration gains do not guarantee the requested behavior.

## Repository guide

| Directory | Contents |
| --- | --- |
| [axon/](axon) | Python engine, server, patch composition and export |
| [web/](web) | React, TypeScript, WebGL interface and browser tests |
| [examples/](examples) | Downloadable patches and recorded comparisons |
| [docs/](docs) | Setup, methods, example replies and screenshots |
| [tests/](tests) | Python unit tests, model checks and report verification |

[Reproduce the study](docs/setup.md#reproduce-the-study) · [Run the tests](docs/setup.md#development)

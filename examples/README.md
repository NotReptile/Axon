# Example patches

Each patch targets the same unmodified [Qwen3.5-0.8B checkpoint](https://huggingface.co/Qwen/Qwen3.5-0.8B/tree/2fc06364715b967f1860aea9cf38778875588b17). A patch contains only the edits. The paired report also contains the prompts, replies, controls and settings. The model weights are downloaded separately.

| Goal | Patch | Evidence |
| --- | --- | --- |
| Fewer emoji | [2 columns](patches/emoji.patch.json) | [Report](reports/emoji.report.json) · [Read all pairs](../docs/examples.md) |
| Fewer exclamation marks | [2 columns](patches/exclamation.patch.json) | [Report](reports/exclamation.report.json) |
| Both symbol edits together | [4 columns](patches/combined.patch.json) | [Joint report](reports/combined.report.json) |
| Shorter answers | [4 columns](patches/style.patch.json) | [Original study](reports/style.report.json) · [24 additional pairs](../docs/shorter.md) |
| More casual tone | [6 columns](patches/casual.patch.json) | [Report](reports/casual.report.json) |
| Start with Hello | [1 column](patches/custom.patch.json) | [Report](reports/custom.report.json) |
| Start with Howdy | [2 columns](patches/howdy.patch.json) | [Negative result](reports/howdy.report.json) |

## Additional evidence

- [Random control](reports/emoji.control.json) uses other channels in the same layers with the same multipliers.
- [Follow-up audit](reports/audit.json) separates 16 new messages from four explicit requests.
- [Emoji challenge](../docs/emoji-challenge.md) includes direct requests, copying tasks and visual formats. [Raw data](reports/emoji.challenge.json)

[Combine and export](../docs/patches.md) · [Reproduce the study](../docs/setup.md#reproduce-the-study) · [Return to Axon](../README.md)

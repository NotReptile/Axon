# Export a standalone checkpoint

Axon can apply a JSON patch to a separate copy of a matching local checkpoint. The default source is the pinned [Qwen3.5-0.8B checkpoint](https://huggingface.co/Qwen/Qwen3.5-0.8B/tree/2fc06364715b967f1860aea9cf38778875588b17). This is an offline CPU operation. The resulting directory contains ordinary Hugging Face model files and needs no Axon hooks at inference time.

**Download patch** saves a JSON file. The emoji and punctuation patches each store two coordinates, their scale factors and an identifier for the base checkpoint. An opening edit can store up to four vectors. A whole-reply edit can store up to six. Each vector has one value per hidden dimension. None of these files contains the original checkpoint. A standalone export needs the original files locally and additional space for one copy.

## Combine several patches

Choose **Combine patches** in the top bar. The list includes the shipped patches for the reference model, all distinct edits found during this server session and any files supplied at startup. A new search keeps previous edits available in the list. Select two or more, then try **Compare replies** or **Run 20 prompts**. The batch uses 20 short English prompts and six controls, with a 96-token cap. Its automatic metrics measure emoji, exclamation marks and text changes. Read the actual replies to evaluate other goals such as tone.

**Download combined patch** saves one ordinary column patch. **Download report** includes the generated texts, metrics, controls and patch. Changing the selection clears results for the previous combination. Download edits you want to keep before stopping the server.

To add previously downloaded files to the list, pass each file with `--patch` when starting the server. These are local paths on the server computer.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m axon.server --patch .\first.json --patch .\second.json --open
```

To combine files without a browser, start with an unused output path. Omit `--report` to skip inference. For other models supply the same `--model` directory at every step.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m axon.compose examples/patches/emoji.patch.json examples/patches/exclamation.patch.json --out .local/combined.patch.json --report .local/combined.report.json
& $python -m axon.materialize .local/combined.patch.json models/combined
& $python -m axon.replay models/combined .local/combined.report.json
```

All inputs must match the source revision, shard hash and shape. Each edit is relative to that same base. Identical edits to a channel are applied once. If a scale or vector differs for the same channel, Axon reports the conflict and rejects the combination. For example, the bundled Hello and Howdy edits disagree at layer 21, channel 45. Even edits to disjoint channels can interact. Rerun the comparison to measure the joint effect.

Combined JSON files keep the same format as a single patch. The `components` array holds sorted SHA-256 identifiers of input JSON objects serialized by Axon with sorted keys and compact separators. Export uses the merged edit list directly and needs no input patches.

### Resolve a conflict

Amber rows with warning icons identify the selected patches that disagree. The conflict panel lists the affected channels and groups patches that propose identical edits. Choose **Keep** beside the desired edit. Axon deselects the other patches in that conflict, including their edits to other channels. Compatible patches remain selected. Comparison and download become available again when at least two compatible patches remain.

![Hello and Howdy highlighted in amber with a choice of edits for MLP 21, channel 45](images/conflict.png)

## Apply a patch

Save the exported patch as `emoji.json` in the project root. With the [local environment and model](../README.md) installed, run the following command from that directory.

```powershell
.\.venv\Scripts\python.exe -m axon.materialize .\emoji.json .\models\Qwen3.5-0.8B-edited
```

Allow about 1.8 GB of free space. The destination must be new and outside the source directory. The tool copies the model files into a temporary directory on the destination drive, verifies the copied shard against the pinned SHA-256, applies the edits and renames the completed directory. The source remains read-only. Axon continues to use the original model.

Load the result in a separate Python process with a compatible Transformers installation.

```python
from transformers import AutoModelForCausalLM, AutoTokenizer

path = "models/Qwen3.5-0.8B-edited"
tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)
model = AutoModelForCausalLM.from_pretrained(path, local_files_only=True, dtype="auto")
model.eval()
```

To undo the change, point your application back to `models/Qwen3.5-0.8B`. Keep the original JSON for reproducibility. Changes to behavior should be measured again with the same prompts, chat template, decoding settings, precision and runtime.

## Other models and precision

Use `--model <directory>` on both the search and export commands for another [compatible model](setup.md#which-models-can-i-use). The UI server also accepts this option. It hides Qwen-specific presets and reports for other checkpoints. The CLI accepts local paths only. Axon expects one `model.safetensors` or a single file referenced by `model.safetensors.index.json`. It reads `model.layers.{i}.mlp.down_proj.weight` or `model.language_model.layers.{i}.mlp.down_proj.weight`, verifies the shapes against the config and checks the source SHA-256. A shared file layout alone cannot guarantee a compatible forward pass or a useful edit.

The header tag describes storage of the MLP projection. Inference uses the selected dense dtype on supported CUDA hardware and FP32 on CPU. The report records the actual inference dtype. Column math uses FP32 and casts once to storage precision, including on the CPU path. The default checkpoint contains some other tensors at higher precision.

Packed formats need a separate backend. For example, [bitsandbytes 4-bit layers](https://huggingface.co/docs/bitsandbytes/en/reference/nn/linear4bit) use quantization blocks and associated state. [GGUF](https://huggingface.co/docs/hub/en/gguf) is a separate container that can hold different types of tensors. Directly overwriting a dense column in these files is unsupported. If your deployment toolchain can quantize this architecture, export the edited dense checkpoint first, quantize a separate copy externally, then rerun the same comparisons. Rounding can weaken or change the effect. Axon does not perform that conversion or verify quantized inference.

The published examples use the pinned Qwen checkpoint. A separate smoke test used [SmolLM2-135M-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct), 30 layers with 1,536 channels each and a hidden size of 576. The map, style search, export and independent replay worked on its BF16 shard. All 18 test rows matched the exported model's edited replies, including cutoffs. Four additional evaluation prompts were added later. This verifies integration only.

## Patch format

The following illustrative edit zeros a single output column. It only demonstrates the schema.

```json
{
  "format": "axon.columns.v1",
  "revision": "2fc06364715b967f1860aea9cf38778875588b17",
  "sha256": "04b1c301231dd422b8860db31311ab2721511346a32cb1e079c4c4e5f1fe4696",
  "edits": [
    { "layer": 23, "channel": 96, "scale": 0.0 }
  ]
}
```

For the bundled model, each entry targets one column in `model.language_model.layers.{layer}.mlp.down_proj.weight`. The output for each of the 1,024 rows is `round_bf16(float32(weight) * float32(scale) + float32(delta[row]))`. Both operations use FP32, followed by one BF16 rounding step with ties to even.

| Field | Constraints |
|---|---|
| `layer` | Zero-based integer below the layer count (24 for Qwen) |
| `channel` | Zero-based integer below the MLP width (3,584 for Qwen) |
| `scale` | Finite number from −8 to 8 |
| `delta` | Optional list of hidden-size finite FP32 numbers (1,024 for Qwen), defaulting to zero |

The edit list must contain at least one entry. Duplicate layer and channel pairs are rejected. Extra metadata has no effect on the arithmetic. The hash identifies the exact base shard. The edited model will have a different hash whenever any stored weight changes.

The Python entry points are `axon.materialize.validate_patch(patch)` for validating an in-memory dictionary and `axon.materialize.materialize(patch, output)` for writing a new checkpoint. The latter returns the absolute output path.

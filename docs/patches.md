# Export a standalone checkpoint

Axon can apply a JSON patch to a separate copy of the pinned [Qwen3.5-0.8B checkpoint](https://huggingface.co/Qwen/Qwen3.5-0.8B/tree/2fc06364715b967f1860aea9cf38778875588b17). This is an offline CPU operation. The resulting directory contains ordinary Hugging Face model files and needs no Axon hooks at inference time.

**Download patch** saves a JSON file. The emoji and punctuation patches each store two coordinates, their scale factors and an identifier for the base checkpoint. A custom goal can also store up to four vectors of 1,024 numbers each. None of these files contains the original checkpoint. A standalone export needs the original files locally and additional space for one copy.

## Apply a patch

Save the exported patch as `emoji.json` in the project root. With the [local environment and model](../README.md) installed, run the following command from that directory.

```powershell
.\.venv\Scripts\python.exe materialize.py .\emoji.json .\models\Qwen3.5-0.8B-edited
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

Each entry targets one column in `model.language_model.layers.{layer}.mlp.down_proj.weight`. The output for each of the 1,024 rows is `round_bf16(float32(weight) * float32(scale) + float32(delta[row]))`. Both operations use FP32, followed by one BF16 rounding step with ties to even.

| Field | Constraints |
|---|---|
| `layer` | Zero-based integer from 0 to 23 |
| `channel` | Zero-based integer from 0 to 3583 |
| `scale` | Finite number from −8 to 8 |
| `delta` | Optional list of 1,024 finite FP32 numbers, defaulting to zero |

The edit list must contain at least one entry. Duplicate layer and channel pairs are rejected. Extra metadata has no effect on the arithmetic. The hash identifies the exact base shard. The edited model will have a different hash whenever any stored weight changes.

The Python entry points are `materialize.validate_patch(patch)` for validating an in-memory dictionary and `materialize.materialize(patch, output)` for writing a new checkpoint. The latter returns the absolute output path.

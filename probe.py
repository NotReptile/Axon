"""Local, single-forward-pass probes of the Qwen3.5 text decoder."""

import math
import time
from contextlib import ExitStack
from functools import lru_cache
from pathlib import Path
from threading import Lock


MODEL_DIR = Path(__file__).resolve().parent / "models" / "Qwen3.5-0.8B"
MAX_CHARS = 4096
MAX_TOKENS = 256
FORWARD_TIMEOUT = 60.0
_lock = Lock()  # A PyTorch hook is visible to every caller of the same model.


@lru_cache(maxsize=1)
def _tokenizer():
    from transformers import AutoTokenizer

    return AutoTokenizer.from_pretrained(MODEL_DIR, local_files_only=True)


@lru_cache(maxsize=1)
def _model():
    import torch
    from transformers import AutoModelForCausalLM

    gpu = torch.cuda.is_available()
    dtype = torch.float32
    if gpu:
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    model = AutoModelForCausalLM.from_pretrained(
        MODEL_DIR, local_files_only=True, use_safetensors=True, dtype=dtype
    )
    return model.eval().to("cuda" if gpu else "cpu")


def probe(text: str, layer: int, neuron: int | None = None, gain: float = 1.0) -> dict:
    """Measure the last position and the top five next-token probabilities.

    Layer and channel indices are zero-based. The gain affects the selected MLP
    channel at all positions for this forward pass only. Values reflect the
    effective input to down_proj, including any intervention.
    """
    if not isinstance(text, str) or not 1 <= len(text) <= MAX_CHARS or not text.strip():
        raise ValueError(f"Provide nonblank text up to {MAX_CHARS} characters.")
    if type(layer) is not int or not 0 <= layer < 24:
        raise ValueError("Layer must be an integer between 0 and 23.")
    if neuron is not None and (type(neuron) is not int or not 0 <= neuron < 3584):
        raise ValueError("Neuron must be an integer between 0 and 3583.")
    if type(gain) not in (float, int) or not -8 <= gain <= 8:
        raise ValueError("Gain must be between -8 and 8.")
    if neuron is None and gain != 1:
        raise ValueError("Select a neuron to apply gain.")

    import torch

    with _lock, torch.inference_mode():
        tokenizer = _tokenizer()
        ids = tokenizer.encode(text, add_special_tokens=False, return_tensors="pt")
        count = ids.shape[-1]
        if not 1 <= count <= MAX_TOKENS:
            raise ValueError(f"Provide between 1 and {MAX_TOKENS} tokens.")

        model = _model()
        layers = model.model.layers
        activation = None

        def capture(_module, inputs):
            nonlocal activation
            x = inputs[0]
            if neuron is not None and gain != 1:
                x = x.clone()
                x[..., neuron] *= gain
            activation = x[0, -1].float()
            return (x,)

        # Bound the forward pass cooperatively. A running kernel cannot be interrupted.
        deadline = time.monotonic() + FORWARD_TIMEOUT

        def check_time(_module=None, _inputs=None):
            if time.monotonic() > deadline:
                raise TimeoutError("Probe exceeded the forward pass time limit.")

        with ExitStack() as hooks:
            for block in layers:
                hooks.enter_context(block.register_forward_pre_hook(check_time))
            down_proj = layers[layer].mlp.down_proj
            hooks.enter_context(down_proj.register_forward_pre_hook(capture))
            result = model(ids.to(model.device), use_cache=False, logits_to_keep=1)

        probabilities, indices = result.logits[0, -1].float().softmax(-1).topk(5)
        if activation is None or activation.shape != (3584,):
            raise RuntimeError("Unexpected Qwen3.5-0.8B MLP channel layout.")
        values = activation.tolist()
        probs = probabilities.tolist()
        check_time()
        if not all(map(math.isfinite, probs)) or not all(map(math.isfinite, values)):
            raise RuntimeError("Non-finite model output. Try a smaller gain.")
        return {
            "values": values,
            "tokens": [
                {"id": token, "text": tokenizer.decode([token]), "prob": prob}
                for token, prob in zip(indices.tolist(), probs)
            ],
            "inputTokens": count,
            "device": str(model.device),
        }

"""Local, single-forward-pass probes of the Qwen3.5 text decoder."""

import math
import time
from contextlib import ExitStack
from functools import lru_cache
from axon.weights import active, MODEL
from threading import Lock


MODEL_DIR = MODEL
MAX_CHARS = 4096
MAX_TOKENS = 256
FORWARD_TIMEOUT = 60.0
_lock = Lock()  # A PyTorch hook is visible to every caller of the same model.


@lru_cache(maxsize=1)
def _tokenizer():
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        active().path if active() else MODEL_DIR,
        local_files_only=True,
        trust_remote_code=False,
    )
    if not tokenizer.chat_template:
        raise ValueError("A local chat template is required")
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    if tokenizer.pad_token_id is None:
        raise ValueError("A padding or EOS token is required")
    return tokenizer


@lru_cache(maxsize=1)
def _model():
    import torch
    from transformers import AutoModelForCausalLM

    gpu = torch.cuda.is_available()
    dtype = torch.float32
    if gpu:
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    local = active()
    if local and gpu:
        dtype = {"BF16": torch.bfloat16, "F16": torch.float16, "F32": torch.float32}[
            local.dtype
        ]
        if dtype == torch.bfloat16 and not torch.cuda.is_bf16_supported():
            dtype = torch.float32
    model = AutoModelForCausalLM.from_pretrained(
        local.path if local else MODEL_DIR,
        local_files_only=True,
        trust_remote_code=False,
        use_safetensors=True,
        dtype=dtype,
    )
    if local:
        layers = model.model.layers
        if len(layers) != local.layers or any(
            tuple(b.mlp.down_proj.weight.shape) != (local.hidden, local.width)
            for b in layers
        ):
            raise ValueError("Unexpected decoder layout")
        model._axon_storage_dtype = {
            "BF16": torch.bfloat16,
            "F16": torch.float16,
            "F32": torch.float32,
        }[local.dtype]
    return model.eval().to("cuda" if gpu else "cpu")


def probe(text: str, layer: int, neuron: int | None = None, gain: float = 1.0) -> dict:
    """Measure the last position and the top five next-token probabilities.

    Layer and channel indices are zero-based. The gain affects the selected MLP
    channel at all positions for this forward pass only. Values reflect the
    effective input to down_proj, including any intervention.
    """
    if not isinstance(text, str) or not 1 <= len(text) <= MAX_CHARS or not text.strip():
        raise ValueError(f"Provide nonblank text up to {MAX_CHARS} characters.")
    if type(layer) is not int or not 0 <= layer < (active().layers if active() else 24):
        raise ValueError("Invalid layer index.")
    if neuron is not None and (
        type(neuron) is not int
        or not 0 <= neuron < (active().width if active() else 3584)
    ):
        raise ValueError("Invalid channel index.")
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

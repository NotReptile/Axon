"""Download the pinned Qwen checkpoint or verify the local copy offline."""

import argparse
import hashlib

from axon.weights import MODEL, REVISION, SHA256, Weights

FILENAME = "model.safetensors-00001-of-00001.safetensors"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if not args.verify_only:
        from huggingface_hub import snapshot_download

        snapshot_download(
            "Qwen/Qwen3.5-0.8B",
            revision=REVISION,
            local_dir=MODEL,
            ignore_patterns=[".gitattributes"],
        )
    with (MODEL / FILENAME).open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    if digest != SHA256:
        raise SystemExit(f"Checkpoint SHA-256 mismatch: {digest}")
    print("Verified", digest)
    print(Weights().info())


if __name__ == "__main__":
    main()

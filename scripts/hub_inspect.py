"""Inspect a model on the Hugging Face Hub before trusting it.

Read-only. Needs no account and no token for public models.
Usage: python scripts/hub_inspect.py sentence-transformers/all-MiniLM-L6-v2
"""

from __future__ import annotations

import sys

from huggingface_hub import HfApi

PICKLE_NOTE = "REVIEW  pickle-based; can run code when loaded"
FORMATS = {
    ".safetensors": "SAFER   numbers only; cannot run code when loaded",
    "pytorch_model.bin": PICKLE_NOTE,
    ".pt": PICKLE_NOTE,
    ".pth": PICKLE_NOTE,
    ".pkl": PICKLE_NOTE,
    ".ckpt": PICKLE_NOTE,
    ".h5": "REVIEW  Keras format; some layers can carry code",
    ".keras": "REVIEW  Keras format; some layers can carry code",
    ".bin": "CHECK   raw binary; depends on the tool that wrote it",
    ".onnx": "LOWER   computation graph; not Python code",
    ".py": "REVIEW  Python source; runs only if you execute it",
}
DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def classify(filename: str) -> str:
    for suffix, label in FORMATS.items():
        if filename.endswith(suffix):
            return label
    return ""


def main() -> None:
    repo_id = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_MODEL
    info = HfApi().model_info(repo_id, securityStatus=True, files_metadata=True)
    card = info.card_data or {}
    status = info.security_repo_status or {}

    print(f"Model:            {repo_id}")
    print(f"Publisher:        {info.author}")
    print(f"License:          {card.get('license', 'not stated')}")
    print(f"Downloads:        {info.downloads:,} (recent)")
    print(f"Exact version:    {info.sha}   <- pin this commit hash")
    print(f"Hub scans done:   {status.get('scansDone')}")
    print(f"Files with issues: {status.get('filesWithIssues')}")
    print()
    print(f"{'Megabytes':>10}  {'File':<42} Format note")
    for item in info.siblings:
        note = classify(item.rfilename)
        if note:
            size = (item.size or 0) / 1_000_000
            print(f"{size:>10.1f}  {item.rfilename:<42} {note}")
    print()
    print("Pinned download example:")
    print(f'  hf_hub_download("{repo_id}", "model.safetensors", revision="{info.sha}")')


if __name__ == "__main__":
    main()

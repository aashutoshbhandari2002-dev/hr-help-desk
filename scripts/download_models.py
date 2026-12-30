"""Download the free models and check they are the right files.

python scripts/download_models.py          search model only (135 MB)
python scripts/download_models.py --llm    also the small LLM (533 MB)
"""
import hashlib
import os
import sys
import urllib.request
from pathlib import Path

FOLDER = Path(os.getenv("MODEL_DIR", Path.home() / ".cache" / "nepal-hr"))
HUB = "https://huggingface.co"
E5 = f"{HUB}/Xenova/multilingual-e5-small/resolve/761b726dd34fb83930e26aab4e9ac3899aa1fa78"
QWEN = f"{HUB}/unsloth/Qwen3.5-0.8B-GGUF/resolve/6ab461498e2023f6e3c1baea90a8f0fe38ab64d0"

FILES = {
    "e5/model.onnx": (f"{E5}/onnx/model_quantized.onnx",
                      "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193"),
    "e5/tokenizer.json": (f"{E5}/tokenizer.json",
                          "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39"),
}
LLM = {"llm/qwen3.5-0.8b-q4.gguf": (f"{QWEN}/Qwen3.5-0.8B-Q4_K_M.gguf",
                                    "bd258782e35f7f458f8aced1adc053e6e92e89bc735ba3be89d38a06121dc517")}


def checksum(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    files = FILES | (LLM if "--llm" in sys.argv else {})
    for name, (url, expected) in files.items():
        path = FOLDER / name
        if path.exists() and checksum(path) == expected:
            print("Already here:", path)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        print("Downloading", name)
        part = path.with_suffix(".part")
        urllib.request.urlretrieve(url, part)
        if checksum(part) != expected:
            part.unlink()
            sys.exit(f"{name} is not the expected file")
        part.replace(path)


if __name__ == "__main__":
    main()

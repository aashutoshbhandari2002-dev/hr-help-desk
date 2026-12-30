"""Turn text into a list of 384 numbers. Similar meanings get similar numbers."""
import numpy as np

from .config import E5_DIR


class Embedder:
    size = 384

    def __init__(self, folder=E5_DIR):
        import onnxruntime as ort
        from tokenizers import Tokenizer, Truncation

        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        self.session = ort.InferenceSession(
            str(folder / "model.onnx"), options, providers=["CPUExecutionProvider"])
        tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        tokenizer.truncation = Truncation(512)
        tokenizer.padding = None
        self.tokenizer = tokenizer.compile()
        self.inputs = {i.name for i in self.session.get_inputs()}

    def _one(self, text):
        ids = np.array([self.tokenizer.encode(text).ids], dtype=np.int64)
        feed = {"input_ids": ids, "attention_mask": np.ones_like(ids),
                "token_type_ids": np.zeros_like(ids)}
        out = self.session.run(None, {k: v for k, v in feed.items() if k in self.inputs})[0]
        # average the word vectors, then make the length 1
        mean = out[0].mean(axis=0)
        return (mean / np.linalg.norm(mean)).astype(np.float32)

    # e5 was trained with these two prefixes, so they must be used
    def questions(self, texts):
        return np.vstack([self._one("query: " + t) for t in texts])

    def passages(self, texts):
        return np.vstack([self._one("passage: " + t) for t in texts])

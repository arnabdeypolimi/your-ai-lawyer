"""Multilingual sentence embeddings for the vector index (intfloat/multilingual-e5-small, MIT licence).

ChromaDB's default model (all-MiniLM-L6-v2) is English-only. On the Spanish gold questions its
vector ranking was worse than keyword search alone, and adding it to keyword search made results
worse; multilingual-e5-small, run the same way through ONNX on the CPU, raised article@10 on a
1,678-law sample from 0.56 (keyword search) to 0.82 (both together). See eval/README.md.

The model is downloaded once from Hugging Face at a pinned revision (about 490 MB) and checked against
its SHA-256. Nothing about the index or the questions is sent anywhere: the download is a plain file
fetch, and embedding runs locally.

E5 expects "query: " before a question and "passage: " before a document. Texts are cut to
MAX_TOKENS tokens; an indexed document is at most 2,000 characters, and the start of an article
carries its heading and main rule.
"""

import hashlib
from pathlib import Path

import numpy as np
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from chromadb.utils.embedding_functions import register_embedding_function

MODEL_NAME = "multilingual-e5-small"
REPO = "intfloat/multilingual-e5-small"
REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
FILES = {
    "onnx/model.onnx": "ca456c06b3a9505ddfd9131408916dd79290368331e7d76bb621f1cba6bc8665",
    "tokenizer.json": "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
}
MAX_TOKENS = 256
BATCH = 32


class ModelDownloadError(Exception):
    pass


_model = None  # (tokenizer, ONNX session, input names), shared by every E5Embedding in the process


def _shared_model():
    """Load and check the model once per process; every collection and caller reuses it."""
    global _model
    if _model is None:
        import onnxruntime as ort
        from tokenizers import Tokenizer
        tokenizer = Tokenizer.from_file(str(_fetch("tokenizer.json")))
        tokenizer.enable_truncation(MAX_TOKENS)
        tokenizer.enable_padding()
        session = ort.InferenceSession(str(_fetch("onnx/model.onnx")), providers=["CPUExecutionProvider"])
        _model = (tokenizer, session, {i.name for i in session.get_inputs()})
    return _model


def _fetch(filename: str) -> Path:
    from huggingface_hub import hf_hub_download
    path = Path(hf_hub_download(REPO, filename, revision=REVISION))
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    if digest.hexdigest() != FILES[filename]:
        raise ModelDownloadError(f"{REPO}/{filename} does not match its expected SHA-256; delete it from the "
                                 f"Hugging Face cache ({path}) and try again.")
    return path


@register_embedding_function
class E5Embedding(EmbeddingFunction[Documents]):
    """Chroma embedding function: documents get "passage: ", queries get "query: "."""

    def __init__(self) -> None:
        self._session = None
        self._tokenizer = None

    @staticmethod
    def name() -> str:
        return MODEL_NAME

    def get_config(self) -> dict:
        return {"revision": REVISION, "max_tokens": MAX_TOKENS}

    @staticmethod
    def build_from_config(config: dict) -> "E5Embedding":
        return E5Embedding()

    def default_space(self) -> str:
        return "cosine"

    def supported_spaces(self) -> list[str]:
        return ["cosine"]

    def _load(self) -> None:
        if self._session is None:
            self._tokenizer, self._session, self._inputs = _shared_model()

    def _embed(self, texts: list[str]) -> np.ndarray:
        self._load()
        # Batches of similar length waste less time on padding.
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
        out = np.zeros((len(texts), 384), dtype=np.float32)
        for start in range(0, len(order), BATCH):
            idx = order[start:start + BATCH]
            enc = self._tokenizer.encode_batch([texts[i] for i in idx])
            ids = np.array([e.ids for e in enc], dtype=np.int64)
            mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
            feed = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self._inputs:
                feed["token_type_ids"] = np.zeros_like(ids)
            hidden = self._session.run(None, feed)[0]
            pooled = (hidden * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)
            out[idx] = pooled / np.linalg.norm(pooled, axis=1, keepdims=True)
        return out

    def __call__(self, input: Documents) -> Embeddings:
        return list(self._embed([f"passage: {t}" for t in input]))

    def embed_query(self, input: Documents) -> Embeddings:
        return list(self._embed([f"query: {t}" for t in input]))

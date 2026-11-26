"""Dense retrieval with BAAI/bge-small-en-v1.5 and an exact flat cosine index (a matrix product, no approximation).

- Tokens are counted with the model's OWN tokenizer. The model reads at most MAX_TOKENS (512, special tokens included). A passage that
  does not fit is split at INDEX time into windows of WINDOW tokens with OVERLAP tokens of overlap; a passage scores as the best of its windows.
- Vectors are L2-normalised, so the dot product is the cosine similarity.
- BGE retrieval convention: queries get an instruction prefix, passages do not.
"""
import numpy as np

MODEL = "BAAI/bge-small-en-v1.5"
MAX_TOKENS, WINDOW, OVERLAP = 512, 400, 50
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class Dense:
    def __init__(self, model_name=MODEL):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(model_name, device="cpu")
        self.tok = self.model.tokenizer
        self.model.max_seq_length = MAX_TOKENS

    def n_tokens(self, text):
        return len(self.tok(text, add_special_tokens=True)["input_ids"])

    def windows(self, text):
        """[text] when it fits, else overlapping token windows decoded back to text."""
        if self.n_tokens(text) <= MAX_TOKENS:
            return [text]
        ids = self.tok(text, add_special_tokens=False)["input_ids"]
        out, start = [], 0
        while start < len(ids):
            out.append(self.tok.decode(ids[start:start + WINDOW]))
            if start + WINDOW >= len(ids):
                break
            start += WINDOW - OVERLAP
        return out

    def encode(self, texts, batch=32):
        return np.asarray(self.model.encode(texts, batch_size=batch, normalize_embeddings=True, show_progress_bar=False), dtype="float32")

    def encode_query(self, q):
        return self.encode([QUERY_PREFIX + q])[0]

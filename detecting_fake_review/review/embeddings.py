import os
import math
import torch
import numpy as np
from transformers import AutoTokenizer, AutoModel
from sklearn.base import BaseEstimator, TransformerMixin


def _mean_pooling(model_output, attention_mask):
    token_embeddings = model_output[0]  # first element of model_output contains token embeddings
    input_mask_expanded = attention_mask.unsqueeze(-1).expand(token_embeddings.size()).float()
    sum_embeddings = torch.sum(token_embeddings * input_mask_expanded, 1)
    sum_mask = torch.clamp(input_mask_expanded.sum(1), min=1e-9)
    return sum_embeddings / sum_mask


class TransformerEmbeddingExtractor(BaseEstimator, TransformerMixin):
    """Scikit-compatible transformer embedding extractor.

    Computes mean-pooled token embeddings from a Hugging Face model.
    Designed as a lightweight prototype for stylometric embeddings.
    """

    def __init__(self, model_name='sentence-transformers/all-MiniLM-L6-v2', pretrained_path=None, batch_size=32, device=None, max_length=256):
        """If `pretrained_path` points to a local fine-tuned SentenceTransformer directory,
        it will be used in preference to `model_name`.
        """
        self.model_name = model_name
        self.pretrained_path = pretrained_path or os.path.join('review', 'simcse_model')
        self.batch_size = batch_size
        self.max_length = max_length
        self.device = device or ('cuda' if torch.cuda.is_available() else 'cpu')
        self._tokenizer = None
        self._model = None

    def _ensure_model(self):
        if self._tokenizer is None or self._model is None:
            # prefer a local fine-tuned model directory if present
            if self.pretrained_path and os.path.isdir(self.pretrained_path):
                try:
                    self._tokenizer = AutoTokenizer.from_pretrained(self.pretrained_path)
                    self._model = AutoModel.from_pretrained(self.pretrained_path)
                except Exception:
                    # fallback to model_name
                    self._tokenizer = AutoTokenizer.from_pretrained(self.model_name)
                    self._model = AutoModel.from_pretrained(self.model_name)
            else:
                self._tokenizer = AutoTokenizer.from_pretrained(self.model_name)
                self._model = AutoModel.from_pretrained(self.model_name)
            self._model.to(self.device)
            self._model.eval()

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        self._ensure_model()
        texts = list(X)
        embeddings = []
        with torch.no_grad():
            for i in range(0, len(texts), self.batch_size):
                batch = texts[i:i + self.batch_size]
                tok = self._tokenizer(batch, padding=True, truncation=True, max_length=self.max_length, return_tensors='pt')
                input_ids = tok['input_ids'].to(self.device)
                attention_mask = tok['attention_mask'].to(self.device)
                out = self._model(input_ids=input_ids, attention_mask=attention_mask)
                emb = _mean_pooling(out, attention_mask)
                emb = emb.cpu().numpy()
                embeddings.append(emb)

        if embeddings:
            return np.vstack(embeddings)
        # empty input
        return np.zeros((0, self._model.config.hidden_size), dtype=float)

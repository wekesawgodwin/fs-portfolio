"""
Feature-attention Transformer for fraud classification, reimplemented in
PyTorch from the reference Keras model (samplemodels/fraud-detection).

Self-attention runs ACROSS FEATURES (one token per original column, ~31
tokens) rather than across time steps. Each numeric/ordinal column is
projected from a scalar to d_model and combined with a learned per-token
identity embedding; each nominal (unordered categorical) column gets its
own small embedding table, keyed by category index (TabTransformer-style)
-- not one-hot-per-category tokens, which would turn a single column like
Make into 9+ independent attention tokens for no benefit and ~10x the
training cost.

The resulting per-column attention weights are a second, independently
computed feature-importance ranking, comparable against Boruta's
(app/ml/fraud/boruta.py) -- see app/ml/training/train_fraud.py.
"""

from __future__ import annotations

import torch
from torch import nn


class EncoderBlock(nn.Module):
    def __init__(self, d_model: int, num_heads: int, ff_dim: int, dropout: float = 0.1):
        super().__init__()
        self.attn = nn.MultiheadAttention(d_model, num_heads, dropout=dropout, batch_first=True)
        self.ffn = nn.Sequential(nn.Linear(d_model, ff_dim), nn.ReLU(), nn.Linear(ff_dim, d_model))
        self.norm1 = nn.LayerNorm(d_model, eps=1e-6)
        self.norm2 = nn.LayerNorm(d_model, eps=1e-6)
        self.drop1 = nn.Dropout(dropout)
        self.drop2 = nn.Dropout(dropout)

    def forward(self, x: torch.Tensor):
        attn_out, attn_weights = self.attn(x, x, x, need_weights=True, average_attn_weights=True)
        x = self.norm1(x + self.drop1(attn_out))
        x = self.norm2(x + self.drop2(self.ffn(x)))
        return x, attn_weights


class AttentionPooling(nn.Module):
    def __init__(self, d_model: int):
        super().__init__()
        self.query = nn.Parameter(torch.randn(1, 1, d_model) * 0.02)
        self.attn = nn.MultiheadAttention(d_model, 1, batch_first=True)

    def forward(self, x: torch.Tensor):
        batch = x.shape[0]
        q = self.query.expand(batch, -1, -1)
        pooled, weights = self.attn(q, x, x, need_weights=True, average_attn_weights=True)
        return pooled.squeeze(1), weights.squeeze(1)  # (batch, d_model), (batch, seq_len)


class FeatureAttentionClassifier(nn.Module):
    def __init__(
        self,
        n_numeric_ordinal: int,
        nominal_vocab_sizes: list[int],
        d_model: int = 24,
        num_heads: int = 4,
        ff_dim: int = 48,
        num_layers: int = 2,
        dropout: float = 0.2,
    ):
        super().__init__()
        self.n_numeric_ordinal = n_numeric_ordinal
        self.d_model = d_model

        self.numeric_proj = nn.Linear(1, d_model)
        self.numeric_identity = nn.Parameter(torch.randn(1, n_numeric_ordinal, d_model) * 0.02)
        self.nominal_embeddings = nn.ModuleList([nn.Embedding(v, d_model) for v in nominal_vocab_sizes])

        self.blocks = nn.ModuleList(
            [EncoderBlock(d_model, num_heads, ff_dim, dropout) for _ in range(num_layers)]
        )
        self.pool = AttentionPooling(d_model)
        self.head = nn.Sequential(
            nn.Linear(d_model, 24), nn.ReLU(), nn.Dropout(dropout), nn.Linear(24, 1)
        )

    def forward(self, numeric_ordinal: torch.Tensor, nominal_codes: torch.Tensor, return_attention: bool = False):
        num_tokens = self.numeric_proj(numeric_ordinal.unsqueeze(-1)) + self.numeric_identity
        nominal_tokens = torch.stack(
            [emb(nominal_codes[:, i]) for i, emb in enumerate(self.nominal_embeddings)], dim=1
        )
        x = torch.cat([num_tokens, nominal_tokens], dim=1)

        layer_attn = []
        for block in self.blocks:
            x, w = block(x)
            layer_attn.append(w)

        pooled, pool_weights = self.pool(x)
        logit = self.head(pooled).squeeze(-1)

        if return_attention:
            return logit, pool_weights, layer_attn
        return logit

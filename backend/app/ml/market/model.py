"""
Attention-pooling Transformer encoder for multi-horizon market forecasting,
reimplemented in PyTorch from the reference Keras models
(samplemodels/gold-forecast, samplemodels/stock-vol-forecast).

A single learned query attends over the `seq_len`-day window to produce
both a pooled representation and a directly interpretable (seq_len,)
attention distribution -- "how much did the model weight each of the last
N days". An optional context branch concatenates slow-moving regime state
(e.g. the yield-curve slope) after pooling instead of running it through
attention, since a feature that barely changes across the window gives
attention nothing to differentiate on. A small shared trunk feeds one or
more regression heads (e.g. next-day return + next-week return, or
next-day return + 5-day realized volatility), so multiple horizons/targets
share the same learned "what's going on in this window" representation.
"""

from __future__ import annotations

import math

import torch
from torch import nn


def sinusoidal_positional_encoding(seq_len: int, d_model: int) -> torch.Tensor:
    position = torch.arange(seq_len).unsqueeze(1).float()
    div_term = torch.exp(torch.arange(0, d_model, 2).float() * (-math.log(10000.0) / d_model))
    pe = torch.zeros(seq_len, d_model)
    pe[:, 0::2] = torch.sin(position * div_term)
    pe[:, 1::2] = torch.cos(position * div_term)
    return pe.unsqueeze(0)  # (1, seq_len, d_model)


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


class AttentionPoolingForecaster(nn.Module):
    """
    Inputs: sequence (batch, seq_len, n_features), context (batch, n_context) or None.
    Output: (batch, n_heads) -- one scalar per named head, in `head_names` order.
    """

    def __init__(
        self,
        n_features: int,
        head_names: list[str],
        n_context: int = 0,
        seq_len: int = 30,
        d_model: int = 32,
        num_heads: int = 4,
        ff_dim: int = 64,
        num_layers: int = 2,
        dropout: float = 0.15,
    ):
        super().__init__()
        self.n_features = n_features
        self.n_context = n_context
        self.seq_len = seq_len
        self.head_names = head_names

        self.input_proj = nn.Linear(n_features, d_model)
        self.register_buffer("pos_encoding", sinusoidal_positional_encoding(seq_len, d_model))
        self.blocks = nn.ModuleList(
            [EncoderBlock(d_model, num_heads, ff_dim, dropout) for _ in range(num_layers)]
        )
        self.pool = AttentionPooling(d_model)
        trunk_in = d_model + n_context
        self.shared_trunk = nn.Sequential(nn.Linear(trunk_in, 24), nn.ReLU(), nn.Dropout(dropout))
        self.heads = nn.ModuleDict({name: nn.Linear(24, 1) for name in head_names})

    def forward(self, sequence: torch.Tensor, context: torch.Tensor | None = None, return_attention: bool = False):
        x = self.input_proj(sequence) + self.pos_encoding
        layer_attn = []
        for block in self.blocks:
            x, w = block(x)
            layer_attn.append(w)
        pooled, pool_weights = self.pool(x)

        combined = torch.cat([pooled, context], dim=-1) if self.n_context > 0 and context is not None else pooled
        trunk = self.shared_trunk(combined)
        out = torch.cat([self.heads[name](trunk) for name in self.head_names], dim=-1)

        if return_attention:
            return out, pool_weights, layer_attn
        return out

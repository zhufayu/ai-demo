import math
import argparse
from dataclasses import dataclass

import torch
import torch.nn as nn
import torch.nn.functional as F


@dataclass
class DemoConfig:
    batch_size: int = 2
    seq_len: int = 6
    d_model: int = 32
    num_heads: int = 4
    dropout: float = 0.0
    seed: int = 42
    compare_with_torch: bool = True


def set_seed(seed: int) -> None:
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


class SelfAttention(nn.Module):
    """From-scratch Multi-Head Self-Attention (batch_first input)"""

    def __init__(self, d_model: int, num_heads: int, dropout: float = 0.0) -> None:
        super().__init__()
        assert d_model % num_heads == 0, "d_model must be divisible by num_heads"
        self.d_model = d_model
        self.num_heads = num_heads
        self.head_dim = d_model // num_heads

        self.query_proj = nn.Linear(d_model, d_model, bias=True)
        self.key_proj = nn.Linear(d_model, d_model, bias=True)
        self.value_proj = nn.Linear(d_model, d_model, bias=True)
        self.out_proj = nn.Linear(d_model, d_model, bias=True)
        self.attn_dropout = nn.Dropout(dropout)

    def _split_heads(self, x: torch.Tensor) -> torch.Tensor:
        # x: [batch, seq, d_model] -> [batch, heads, seq, head_dim]
        batch_size, seq_len, _ = x.shape
        x = x.view(batch_size, seq_len, self.num_heads, self.head_dim)
        return x.permute(0, 2, 1, 3)

    def _merge_heads(self, x: torch.Tensor) -> torch.Tensor:
        # x: [batch, heads, seq, head_dim] -> [batch, seq, d_model]
        batch_size, num_heads, seq_len, head_dim = x.shape
        x = x.permute(0, 2, 1, 3).contiguous()
        return x.view(batch_size, seq_len, num_heads * head_dim)

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        # x: [batch, seq, d_model]
        query = self._split_heads(self.query_proj(x))
        key = self._split_heads(self.key_proj(x))
        value = self._split_heads(self.value_proj(x))

        # Scaled dot-product attention
        scale = 1.0 / math.sqrt(self.head_dim)
        attn_scores = torch.matmul(query, key.transpose(-2, -1)) * scale  # [b, h, s, s]
        attn_weights = F.softmax(attn_scores, dim=-1)
        attn_weights = self.attn_dropout(attn_weights)
        attn_output = torch.matmul(attn_weights, value)  # [b, h, s, d]

        # Merge heads and final projection
        attn_output = self._merge_heads(attn_output)  # [b, s, d_model]
        out = self.out_proj(attn_output)  # [b, s, d_model]
        return out, attn_weights


def parse_args() -> DemoConfig:
    parser = argparse.ArgumentParser(description="Self-Attention demo (from scratch)")
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--seq-len", type=int, default=6)
    parser.add_argument("--d-model", type=int, default=32)
    parser.add_argument("--num-heads", type=int, default=4)
    parser.add_argument("--dropout", type=float, default=0.0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--no-compare", action="store_true", help="Do not compare with torch.nn.MultiheadAttention")
    args = parser.parse_args()

    return DemoConfig(
        batch_size=args.batch_size,
        seq_len=args.seq_len,
        d_model=args.d_model,
        num_heads=args.num_heads,
        dropout=args.dropout,
        seed=args.seed,
        compare_with_torch=not args.no_compare,
    )


def copy_weights_to_torch_mha(self_attn: SelfAttention, torch_mha: nn.MultiheadAttention) -> None:
    """Copy weights from our SelfAttention into torch.nn.MultiheadAttention so outputs match."""
    with torch.no_grad():
        # in_proj_weight shape: [3*d_model, d_model] ordered as [Q; K; V]
        in_proj_weight = torch.cat([
            self_attn.query_proj.weight,  # [d_model, d_model]
            self_attn.key_proj.weight,
            self_attn.value_proj.weight,
        ], dim=0)
        in_proj_bias = torch.cat([
            self_attn.query_proj.bias,
            self_attn.key_proj.bias,
            self_attn.value_proj.bias,
        ], dim=0)
        torch_mha.in_proj_weight.copy_(in_proj_weight)
        torch_mha.in_proj_bias.copy_(in_proj_bias)
        torch_mha.out_proj.weight.copy_(self_attn.out_proj.weight)
        torch_mha.out_proj.bias.copy_(self_attn.out_proj.bias)


def main() -> None:
    config = parse_args()
    set_seed(config.seed)

    device = torch.device("cuda" if torch.cuda.is_available() else (
        torch.device("mps") if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available() else torch.device("cpu")
    ))
    print(f"Using device: {device}")

    x = torch.randn(config.batch_size, config.seq_len, config.d_model, device=device)
    model = SelfAttention(config.d_model, config.num_heads, config.dropout).to(device)

    out, attn = model(x)
    print(f"Output shape: {tuple(out.shape)}  (expected: [{config.batch_size}, {config.seq_len}, {config.d_model}])")
    print(f"Attention shape: {tuple(attn.shape)} (b, heads, seq, seq) -> sums: {attn.sum(dim=-1)[0, 0, :3].tolist()} (first head, first 3 tokens)")

    if config.compare_with_torch:
        torch_mha = nn.MultiheadAttention(
            embed_dim=config.d_model,
            num_heads=config.num_heads,
            dropout=config.dropout,
            batch_first=True,
            bias=True,
            device=device,
        )
        copy_weights_to_torch_mha(model, torch_mha)
        with torch.no_grad():
            torch_out, torch_attn = torch_mha(x, x, x, need_weights=True, average_attn_weights=False)
        max_diff = (out - torch_out).abs().max().item()
        print(f"Max difference vs torch.nn.MultiheadAttention: {max_diff:.6f}")
        print(f"Torch attention shape: {tuple(torch_attn.shape)} (should match {tuple(attn.shape)})")


if __name__ == "__main__":
    main() 
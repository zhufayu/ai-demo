import torch, torch.nn.functional as F
import torch.nn as nn


# 1. linear：核心是变换 和映射
linear = torch.nn.Linear(10, 2)
x = torch.tensor([[1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0],
                  [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0]])
y = linear(x)
print("linear 输出:", y)


# 2. softmax ：核心是归一化，将一个任意分数的向量，转换成一个“概率分布”向量
logits = torch.tensor([[1.0, 2.0, 3.0],
                       [1.0, 1.0, 1.0]])  # (batch=2, vocab=3)
mask   = torch.tensor([[1, 1, 0], [1, 1, 1]])  # 把第 3 个词屏蔽掉
logits.masked_fill_(mask == 0, -1e9)
prob = F.softmax(logits, dim=-1)
print("softmax 输出:", prob)


# 3. ReLU 激活函数：核心是非线性变换，将向量中小于 0 的值置为 0，保留大于等于 0 的值
relu = torch.nn.ReLU()
# 负值示例，便于观察 ReLU 截断负数为 0 的效果
x_neg = torch.tensor([[-2.0, -1.0, 0.0, 1.0, 2.0]])
print("relu 输出:", relu(x_neg))

silu = nn.SiLU()  # 等价于 torch.nn.functional.silu
x = torch.tensor([-2.0, -1.0, 0.0, 1.0, 2.0])
y = silu(x)
print("silu 输出:", y)

# 4. 注意力机制：核心是打分，将一个向量，转换成一个“权重”向量
# 这组权重表示“q 对每个位置的关注程度”，随后用它对对应的 value 做加权求和
# 输入序列
#     │
#     ├─→ Key   ─┐
#     ├─→ Query ─┼─→ 打分 → Softmax → 权重 → 加权求和 → 输出
#     └─→ Value ─┘
def scaled_dot_product_attention(Q, K, V, mask=None):
    d_k = Q.size(-1)
    scores = torch.matmul(Q, K.transpose(-2, -1)) / (d_k ** 0.5)
    if mask is not None:
        scores = scores.masked_fill(mask == 0, -1e9)
    weights = F.softmax(scores, dim=-1)
    out = torch.matmul(weights, V)
    return out, weights

# Demo: batch=2, seq_len=5, d_model=64
B, L, d = 2, 5, 64
Q = K = V = torch.randn(B, L, d)
out, attn = scaled_dot_product_attention(Q, K, V)
print("注意力机制输出:", out.shape)
print("注意力权重:", attn.shape)

# 5. 定义一个MLP层（多层感知机层）: 输入维度4 -> 隐藏层8 -> 输出维度2
mlp = nn.Sequential(
    nn.Linear(4, 8),  # 全连接层1
    nn.ReLU(),        # 激活
    nn.Linear(8, 2)   # 全连接层2
)
# 输入一个样本(batch=1, 4个特征)
x = torch.tensor([[1.0, 2.0, 3.0, 4.0]])
y = mlp(x)
print("mlp 输入:", x)
print("mlp 输出:", y)
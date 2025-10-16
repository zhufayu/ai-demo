import argparse
import os
import random
from dataclasses import dataclass
import glob

import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader
from torchvision import datasets, transforms
from torchvision.utils import save_image
from PIL import Image
import matplotlib.pyplot as plt


@dataclass
class TrainConfig:
    epochs: int = 3
    batch_size: int = 128
    learning_rate: float = 1e-3
    hidden_size: int = 128
    num_layers: int = 2
    bidirectional: bool = False
    dropout: float = 0.1
    limit_train_batches: int | None = None
    limit_test_batches: int | None = None
    data_dir: str = "./data"
    seed: int = 42


class RNNMnistClassifier(nn.Module):
    def __init__(
        self,
        hidden_size: int,
        num_layers: int,
        bidirectional: bool,
        dropout: float,
    ) -> None:
        super().__init__()
        input_size = 28  # each time step gets a 28-dim vector (a row of the image)
        num_directions = 2 if bidirectional else 1

        self.rnn = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            bidirectional=bidirectional,
            dropout=dropout if num_layers > 1 else 0.0,
        )
        self.classifier = nn.Linear(hidden_size * num_directions, 10)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x: [batch, 1, 28, 28]
        x = x.squeeze(1)  # [batch, 28, 28] -> treat as sequence len=28, input_size=28
        outputs, _ = self.rnn(x)  # outputs: [batch, seq_len, hidden*num_directions]
        last_output = outputs[:, -1, :]  # take last time step
        logits = self.classifier(last_output)
        return logits


def set_seed(seed: int) -> None:
    random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.use_deterministic_algorithms(False)


def get_device() -> torch.device:
    if torch.cuda.is_available():
        return torch.device("cuda")
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def build_dataloaders(config: TrainConfig) -> tuple[DataLoader, DataLoader]:
    transform = transforms.Compose(
        [
            transforms.ToTensor(),
            transforms.Normalize((0.1307,), (0.3081,)),
        ]
    )
    train_dataset = datasets.MNIST(
        root=config.data_dir, train=True, download=True, transform=transform
    )
    test_dataset = datasets.MNIST(
        root=config.data_dir, train=False, download=True, transform=transform
    )

    train_loader = DataLoader(
        train_dataset, batch_size=config.batch_size, shuffle=True, num_workers=2, pin_memory=True if torch.cuda.is_available() else False
    )
    test_loader = DataLoader(
        test_dataset, batch_size=config.batch_size, shuffle=False, num_workers=2, pin_memory=True if torch.cuda.is_available() else False
    )
    return train_loader, test_loader


def train_one_epoch(
    model: nn.Module,
    loader: DataLoader,
    criterion: nn.Module,
    optimizer: optim.Optimizer,
    device: torch.device,
    limit_batches: int | None,
    epoch_idx: int,
    total_epochs: int,
) -> tuple[float, float]:
    model.train()
    running_loss = 0.0
    correct = 0
    total = 0

    for batch_idx, (inputs, targets) in enumerate(loader, start=1):
        inputs = inputs.to(device)
        targets = targets.to(device)

        optimizer.zero_grad()
        outputs = model(inputs)
        loss = criterion(outputs, targets)
        loss.backward()
        optimizer.step()

        running_loss += loss.item() * inputs.size(0)
        _, preds = outputs.max(1)
        correct += preds.eq(targets).sum().item()
        total += targets.size(0)

        if limit_batches is not None and batch_idx >= limit_batches:
            break

    avg_loss = running_loss / max(total, 1)
    acc = correct / max(total, 1)
    print(f"Epoch [{epoch_idx}/{total_epochs}] - train loss: {avg_loss:.4f} acc: {acc:.4f}")
    return avg_loss, acc


def evaluate(
    model: nn.Module,
    loader: DataLoader,
    criterion: nn.Module,
    device: torch.device,
    limit_batches: int | None,
) -> tuple[float, float]:
    model.eval()
    running_loss = 0.0
    correct = 0
    total = 0

    with torch.no_grad():
        for batch_idx, (inputs, targets) in enumerate(loader, start=1):
            inputs = inputs.to(device)
            targets = targets.to(device)
            outputs = model(inputs)
            loss = criterion(outputs, targets)

            running_loss += loss.item() * inputs.size(0)
            _, preds = outputs.max(1)
            correct += preds.eq(targets).sum().item()
            total += targets.size(0)

            if limit_batches is not None and batch_idx >= limit_batches:
                break

    avg_loss = running_loss / max(total, 1)
    acc = correct / max(total, 1)
    print(f"Validation - loss: {avg_loss:.4f} acc: {acc:.4f}")
    return avg_loss, acc


def save_model(model: nn.Module, path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    torch.save(model.state_dict(), path)
    print(f"Saved model to {path}")


def parse_args() -> TrainConfig:
    parser = argparse.ArgumentParser(description="RNN (LSTM) MNIST classifier demo")
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--learning-rate", type=float, default=1e-3)
    parser.add_argument("--hidden-size", type=int, default=128)
    parser.add_argument("--num-layers", type=int, default=2)
    parser.add_argument("--bidirectional", action="store_true")
    parser.add_argument("--dropout", type=float, default=0.1)
    parser.add_argument("--limit-train-batches", type=int, default=None)
    parser.add_argument("--limit-test-batches", type=int, default=None)
    parser.add_argument("--data-dir", type=str, default="./data")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    return TrainConfig(
        epochs=args.epochs,
        batch_size=args.batch_size,
        learning_rate=args.learning_rate,
        hidden_size=args.hidden_size,
        num_layers=args.num_layers,
        bidirectional=args.bidirectional,
        dropout=args.dropout,
        limit_train_batches=args.limit_train_batches,
        limit_test_batches=args.limit_test_batches,
        data_dir=args.data_dir,
        seed=args.seed,
    )


# New: inference on saved PNG images like mnist_sample_{i}.png
def infer_on_images(
    config: TrainConfig,
    checkpoint_path: str,
    device: torch.device,
    image_paths: list[str],
) -> None:
    model = RNNMnistClassifier(
        hidden_size=config.hidden_size,
        num_layers=config.num_layers,
        bidirectional=config.bidirectional,
        dropout=config.dropout,
    ).to(device)
    if not os.path.exists(checkpoint_path):
        print(f"Checkpoint not found: {checkpoint_path}. Please train first or provide a valid path.")
        return
    state_dict = torch.load(checkpoint_path, map_location=device)
    model.load_state_dict(state_dict)
    model.eval()

    preprocess = transforms.Compose(
        [
            transforms.ToTensor(),
            transforms.Normalize((0.1307,), (0.3081,)),
        ]
    )

    print(f"Loaded model from {checkpoint_path}. Running inference on {len(image_paths)} image(s)...")

    with torch.no_grad():
        for image_path in image_paths:
            try:
                image = Image.open(image_path).convert("L")
                # Ensure 28x28 size
                if image.size != (28, 28):
                    image = image.resize((28, 28))
                tensor = preprocess(image).unsqueeze(0).to(device)  # [1, 1, 28, 28]
                logits = model(tensor)
                probabilities = torch.softmax(logits, dim=1)
                predicted_class = int(probabilities.argmax(dim=1).item())
                confidence = float(probabilities[0, predicted_class].item())
                print(f"{os.path.basename(image_path)} -> pred: {predicted_class} (conf {confidence:.3f})")
            except Exception as e:
                print(f"Failed to run inference on {image_path}: {e}")


def train(config: TrainConfig, device: torch.device, train_loader: DataLoader, test_loader: DataLoader, checkpoint_path: str, save_path: str) -> None:

    model = RNNMnistClassifier(
        hidden_size=config.hidden_size,
        num_layers=config.num_layers,
        bidirectional=config.bidirectional,
        dropout=config.dropout,
    ).to(device)

    # Resume from last saved weights if available
    # checkpoint_path = os.path.join("app", "example", f"rnn_mnist_{config.epochs}.pt")
    if os.path.exists(checkpoint_path):
        try:
            state_dict = torch.load(checkpoint_path, map_location=device)
            model.load_state_dict(state_dict)
            print(f"Resumed model weights from {checkpoint_path}")
        except Exception as e:
            print(f"Could not load checkpoint from {checkpoint_path}: {e}")

    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.parameters(), lr=config.learning_rate)

    # 收集训练指标
    train_losses = []
    train_accs = []
    val_losses = []
    val_accs = []

    for epoch in range(1, config.epochs + 1):
        train_loss, train_acc = train_one_epoch(
            model,
            train_loader,
            criterion,
            optimizer,
            device,
            config.limit_train_batches,
            epoch,
            config.epochs,
        )
        val_loss, val_acc = evaluate(
            model,
            test_loader,
            criterion,
            device,
            config.limit_test_batches,
        )
        
        # 保存每轮的指标
        train_losses.append(train_loss)
        train_accs.append(train_acc)
        val_losses.append(val_loss)
        val_accs.append(val_acc)

    save_model(model, save_path)

    # 绘制训练和验证指标图表
    plot_training_metrics(train_losses, train_accs, val_losses, val_accs, config.epochs)


def plot_training_metrics(train_losses, train_accs, val_losses, val_accs, epochs):
    """绘制训练和验证的loss和accuracy图表"""
    epochs_range = range(1, epochs + 1)
    
    # 创建子图
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 5))
    
    # 绘制Loss图表
    ax1.plot(epochs_range, train_losses, 'b-', label='train Loss', linewidth=2, marker='o')
    ax1.plot(epochs_range, val_losses, 'r-', label='val Loss', linewidth=2, marker='s')
    ax1.set_xlabel('(Epoch)')
    ax1.set_ylabel('Loss')
    ax1.set_title('train and val Loss')
    ax1.legend()
    ax1.grid(True, alpha=0.3)
    
    # 绘制Accuracy图表
    ax2.plot(epochs_range, train_accs, 'b-', label='train Accuracy', linewidth=2, marker='o')
    ax2.plot(epochs_range, val_accs, 'r-', label='val Accuracy', linewidth=2, marker='s')
    ax2.set_xlabel('(Epoch)')
    ax2.set_ylabel('Accuracy')
    ax2.set_title('train and val Accuracy')
    ax2.legend()
    ax2.grid(True, alpha=0.3)
    
    # 调整布局
    plt.tight_layout()
    
    # 保存图表
    plt.savefig('training_metrics.png', dpi=300, bbox_inches='tight')
    print("训练指标图表已保存为 'training_metrics.png'")
    
    # 显示图表
    plt.show()
    
    # 打印最终指标
    print(f"\n最终训练结果:")
    print(f"训练Loss: {train_losses[-1]:.4f}, 训练准确率: {train_accs[-1]:.4f}")
    print(f"验证Loss: {val_losses[-1]:.4f}, 验证准确率: {val_accs[-1]:.4f}")


def inference(config: TrainConfig, device: torch.device, checkpoint_path: str) -> None:
    sample_image_glob = os.path.join(config.data_dir, "mnist_sample_*.png")
    image_paths = sorted(glob.glob(sample_image_glob))
    if len(image_paths) == 0:
        print(f"No images found matching: {sample_image_glob}")
    else:
        infer_on_images(
            config=config,
            checkpoint_path=checkpoint_path,
            device=device,
            image_paths=image_paths,
        )

if __name__ == "__main__":
    # config = parse_args()
    config = TrainConfig(
        epochs=5,
        batch_size=128,
        learning_rate=1e-3,
        hidden_size=128,
        num_layers=2,
        bidirectional=False,
        dropout=0.1,
        limit_train_batches=None,
        limit_test_batches=None,
        data_dir="./data",
        seed=42,
    )
    # set_seed(config.seed)
    device = get_device()
    print(f"Using device: {device}")

    train_loader, test_loader = build_dataloaders(config)
    
    train_path = os.path.join("pt",f"rnn_mnist_save.pt")
    save_path = os.path.join(f"pt","rnn_mnist_save2.pt")
    train(config, device, train_loader, test_loader, train_path, save_path)
    

    # Inference on saved sample images (mnist_sample_{i}.png)
    inference(config, device, save_path)
    
    
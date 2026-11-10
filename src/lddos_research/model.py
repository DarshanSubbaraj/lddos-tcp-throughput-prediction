from __future__ import annotations

try:
    import torch
    from torch import nn
except ImportError as exc:  # pragma: no cover - exercised only without the ML extra
    raise ImportError("Install the 'ml' extra to use neural models: pip install -e .[ml]") from exc


class Chomp1d(nn.Module):
    def __init__(self, amount: int):
        super().__init__()
        self.amount = amount

    def forward(self, values: torch.Tensor) -> torch.Tensor:
        return values[:, :, :-self.amount] if self.amount else values


class TemporalBlock(nn.Module):
    def __init__(self, in_channels: int, out_channels: int, kernel_size: int, dilation: int, dropout: float):
        super().__init__()
        padding = (kernel_size - 1) * dilation
        self.network = nn.Sequential(
            nn.Conv1d(in_channels, out_channels, kernel_size, padding=padding, dilation=dilation),
            Chomp1d(padding),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Conv1d(out_channels, out_channels, kernel_size, padding=padding, dilation=dilation),
            Chomp1d(padding),
            nn.ReLU(),
            nn.Dropout(dropout),
        )
        self.residual = nn.Identity() if in_channels == out_channels else nn.Conv1d(in_channels, out_channels, 1)

    def forward(self, values: torch.Tensor) -> torch.Tensor:
        return torch.relu(self.network(values) + self.residual(values))


class TemporalAttention(nn.Module):
    def __init__(self, width: int):
        super().__init__()
        self.score = nn.Sequential(nn.Linear(width, width), nn.Tanh(), nn.Linear(width, 1, bias=False))

    def forward(self, sequence: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        weights = torch.softmax(self.score(sequence).squeeze(-1), dim=1)
        context = torch.sum(sequence * weights.unsqueeze(-1), dim=1)
        return context, weights


class TCNBiLSTM(nn.Module):
    """Causal TCN over the historical window, followed by BiLSTM and temporal attention.

    Bidirectionality is confined to the already-observed history window; no future sample enters
    the input. This is the implemented architecture and is not labelled MPCFF.
    """

    def __init__(
        self,
        input_features: int,
        tcn_channels: tuple[int, ...] = (32, 32, 64),
        kernel_size: int = 3,
        lstm_hidden: int = 64,
        lstm_layers: int = 1,
        dropout: float = 0.2,
    ):
        super().__init__()
        blocks = []
        previous = input_features
        for level, channels in enumerate(tcn_channels):
            blocks.append(TemporalBlock(previous, channels, kernel_size, 2**level, dropout))
            previous = channels
        self.tcn = nn.Sequential(*blocks)
        self.bilstm = nn.LSTM(
            input_size=previous,
            hidden_size=lstm_hidden,
            num_layers=lstm_layers,
            dropout=dropout if lstm_layers > 1 else 0.0,
            batch_first=True,
            bidirectional=True,
        )
        self.attention = TemporalAttention(2 * lstm_hidden)
        self.output = nn.Sequential(
            nn.Linear(2 * lstm_hidden, lstm_hidden), nn.ReLU(), nn.Dropout(dropout), nn.Linear(lstm_hidden, 1)
        )

    def forward(self, values: torch.Tensor, return_attention: bool = False):
        encoded = self.tcn(values.transpose(1, 2)).transpose(1, 2)
        recurrent, _ = self.bilstm(encoded)
        context, weights = self.attention(recurrent)
        prediction = self.output(context).squeeze(-1)
        return (prediction, weights) if return_attention else prediction


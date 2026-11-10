"""
models.py  --  six sequence regressors with one interface.

Every model maps  (batch, window, n_features) -> (batch,)  (scaled throughput).
Names: cnn, lstm, bilstm, tcn, cnn_bilstm, tcn_bilstm
"""
import torch
import torch.nn as nn
import torch.nn.functional as F


# ---------------------------------------------------------------- building blocks
class CausalConv1d(nn.Module):
    """Conv1d that only looks at the past (left padding), keeps sequence length."""
    def __init__(self, c_in, c_out, k, dilation=1):
        super().__init__()
        self.pad = (k - 1) * dilation
        self.conv = nn.utils.parametrizations.weight_norm(
            nn.Conv1d(c_in, c_out, k, dilation=dilation))

    def forward(self, x):                       # x: (B, C, L)
        return self.conv(F.pad(x, (self.pad, 0)))


class TCNBlock(nn.Module):
    def __init__(self, c_in, c_out, k, dilation, dropout):
        super().__init__()
        self.c1 = CausalConv1d(c_in, c_out, k, dilation)
        self.c2 = CausalConv1d(c_out, c_out, k, dilation)
        self.drop = nn.Dropout(dropout)
        self.res = nn.Conv1d(c_in, c_out, 1) if c_in != c_out else nn.Identity()

    def forward(self, x):
        h = self.drop(F.relu(self.c1(x)))
        h = self.drop(F.relu(self.c2(h)))
        return F.relu(h + self.res(x))


class TCNEncoder(nn.Module):
    """Stack of dilated causal blocks. Input/Output: (B, C, L)."""
    def __init__(self, c_in, channels=64, levels=4, k=3, dropout=0.1):
        super().__init__()
        blocks = []
        for i in range(levels):
            blocks.append(TCNBlock(c_in if i == 0 else channels, channels, k, 2 ** i, dropout))
        self.net = nn.Sequential(*blocks)
        self.out_channels = channels

    def forward(self, x):
        return self.net(x)


class ConvEncoder(nn.Module):
    """Plain (non-causal) conv front-end, length preserved. Input/Output: (B, C, L)."""
    def __init__(self, c_in, channels=64, layers=2, k=5, dropout=0.1):
        super().__init__()
        mods, c = [], c_in
        for _ in range(layers):
            mods += [nn.Conv1d(c, channels, k, padding=k // 2), nn.BatchNorm1d(channels),
                     nn.ReLU(), nn.Dropout(dropout)]
            c = channels
        self.net = nn.Sequential(*mods)
        self.out_channels = channels

    def forward(self, x):
        return self.net(x)


def head(d_in, dropout):
    return nn.Sequential(nn.Linear(d_in, 64), nn.ReLU(), nn.Dropout(dropout), nn.Linear(64, 1))


# ---------------------------------------------------------------- the six models
class CNN(nn.Module):
    def __init__(self, n_features, channels=64, dropout=0.1, **_):
        super().__init__()
        self.enc = ConvEncoder(n_features, channels, layers=3, k=5, dropout=dropout)
        self.head = head(2 * channels, dropout)

    def forward(self, x):
        h = self.enc(x.transpose(1, 2))                         # (B, C, L)
        h = torch.cat([h.mean(-1), h.amax(-1)], dim=1)          # global avg + max pool
        return self.head(h).squeeze(-1)


class LSTM(nn.Module):
    def __init__(self, n_features, hidden=64, layers=2, dropout=0.1, **_):
        super().__init__()
        self.rnn = nn.LSTM(n_features, hidden, layers, batch_first=True,
                           dropout=dropout if layers > 1 else 0.0)
        self.head = head(hidden, dropout)

    def forward(self, x):
        o, _ = self.rnn(x)
        return self.head(o[:, -1]).squeeze(-1)


class BiLSTM(nn.Module):
    def __init__(self, n_features, hidden=64, layers=2, dropout=0.1, **_):
        super().__init__()
        self.rnn = nn.LSTM(n_features, hidden, layers, batch_first=True, bidirectional=True,
                           dropout=dropout if layers > 1 else 0.0)
        self.head = head(2 * hidden, dropout)

    def forward(self, x):
        o, _ = self.rnn(x)                                      # (B, L, 2H)
        H = o.size(-1) // 2
        last = torch.cat([o[:, -1, :H], o[:, 0, H:]], dim=1)    # fwd at end, bwd at start
        return self.head(last).squeeze(-1)


class TCN(nn.Module):
    def __init__(self, n_features, channels=64, levels=4, k=3, dropout=0.1, **_):
        super().__init__()
        self.enc = TCNEncoder(n_features, channels, levels, k, dropout)
        self.head = head(channels, dropout)

    def forward(self, x):
        h = self.enc(x.transpose(1, 2))
        return self.head(h[:, :, -1]).squeeze(-1)               # last (causal) time step


class CNNBiLSTM(nn.Module):
    def __init__(self, n_features, channels=64, hidden=64, dropout=0.1, **_):
        super().__init__()
        self.enc = ConvEncoder(n_features, channels, layers=2, k=5, dropout=dropout)
        self.rnn = nn.LSTM(channels, hidden, 1, batch_first=True, bidirectional=True)
        self.head = head(2 * hidden, dropout)

    def forward(self, x):
        h = self.enc(x.transpose(1, 2)).transpose(1, 2)         # (B, L, C)
        o, _ = self.rnn(h)
        H = o.size(-1) // 2
        last = torch.cat([o[:, -1, :H], o[:, 0, H:]], dim=1)
        return self.head(last).squeeze(-1)


class TCNBiLSTM(nn.Module):
    def __init__(self, n_features, channels=64, levels=4, k=3, hidden=64, dropout=0.1, **_):
        super().__init__()
        self.enc = TCNEncoder(n_features, channels, levels, k, dropout)
        self.rnn = nn.LSTM(channels, hidden, 1, batch_first=True, bidirectional=True)
        self.head = head(2 * hidden, dropout)

    def forward(self, x):
        h = self.enc(x.transpose(1, 2)).transpose(1, 2)         # (B, L, C)
        o, _ = self.rnn(h)
        H = o.size(-1) // 2
        last = torch.cat([o[:, -1, :H], o[:, 0, H:]], dim=1)
        return self.head(last).squeeze(-1)


class TCNBiLSTMAttention(nn.Module):
    """Attention over observed history only; no forecast-target samples enter the encoder."""
    def __init__(self, n_features, channels=64, hidden=64, dropout=0.1, **_):
        super().__init__()
        self.enc = TCNEncoder(n_features, channels=channels, dropout=dropout)
        self.rnn = nn.LSTM(channels, hidden, 1, batch_first=True, bidirectional=True)
        self.score = nn.Sequential(nn.Linear(2 * hidden, hidden), nn.Tanh(), nn.Linear(hidden, 1))
        self.head = head(2 * hidden, dropout)

    def forward(self, x):
        states, _ = self.rnn(self.enc(x.transpose(1, 2)).transpose(1, 2))
        weights = torch.softmax(self.score(states), dim=1)
        return self.head((weights * states).sum(dim=1)).squeeze(-1)

MODELS = {"cnn": CNN, "lstm": LSTM, "bilstm": BiLSTM, "tcn": TCN,
          "cnn_bilstm": CNNBiLSTM, "tcn_bilstm": TCNBiLSTM, "tcn_bilstm_attention": TCNBiLSTMAttention}


def build(name, n_features, **kw):
    return MODELS[name](n_features=n_features, **kw)


if __name__ == "__main__":
    x = torch.randn(8, 64, 5)
    for n in MODELS:
        m = build(n, 5)
        print(f"{n:11s} out {tuple(m(x).shape)}  params {sum(p.numel() for p in m.parameters()):,}")
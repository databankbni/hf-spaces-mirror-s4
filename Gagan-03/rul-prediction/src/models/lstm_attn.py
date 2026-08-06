"""
Bidirectional LSTM with Attention mechanism for RUL prediction.

Primary model architecture. The attention mechanism learns which timesteps
in the input window are most relevant for predicting remaining life —
typically the most recent cycles carry the strongest degradation signal.

Architecture: Input → BiLSTM (2-layer) → Temporal Attention → FC Regressor
Expected FD001 RMSE: ~14-16 with proper tuning.
"""

import torch
import torch.nn as nn


class Attention(nn.Module):
    """
    Learned temporal attention over LSTM hidden states.

    Computes a scalar importance weight for each timestep, then produces
    a weighted sum (context vector). The attention weights are returned
    for visualization — they show which cycles the model focuses on.
    """

    def __init__(self, hidden_dim: int):
        super().__init__()
        self.attn = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.Tanh(),
            nn.Linear(hidden_dim // 2, 1),
        )

    def forward(self, lstm_out: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        """
        Parameters
        ----------
        lstm_out : Tensor, shape (batch, seq_len, hidden_dim)

        Returns
        -------
        context : Tensor, shape (batch, hidden_dim) — weighted sum
        weights : Tensor, shape (batch, seq_len) — attention weights for viz
        """
        scores = self.attn(lstm_out)  # (batch, seq, 1)
        weights = torch.softmax(scores, dim=1)  # (batch, seq, 1)
        context = (weights * lstm_out).sum(dim=1)  # (batch, hidden)
        return context, weights.squeeze(-1)


class BiLSTMAttention(nn.Module):
    """
    Bidirectional LSTM with temporal attention for RUL regression.

    The bidirectional LSTM captures both forward (degradation trend) and
    backward (contextual) patterns. Attention then selectively focuses
    on the most informative timesteps.

    Parameters
    ----------
    input_size : int
        Number of sensor features per timestep (14 after selection).
    hidden_size : int
        LSTM hidden dimension per direction (total = hidden_size * 2).
    num_layers : int
        Number of stacked LSTM layers.
    dropout : float
        Dropout rate between LSTM layers and in regressor.
    """

    def __init__(
        self,
        input_size: int = 14,
        hidden_size: int = 128,
        num_layers: int = 2,
        dropout: float = 0.3,
    ):
        super().__init__()

        self.lstm = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            bidirectional=True,
            dropout=dropout if num_layers > 1 else 0,
        )

        # *2 because bidirectional concatenates forward and backward
        self.attention = Attention(hidden_size * 2)

        self.regressor = nn.Sequential(
            nn.Dropout(dropout),
            nn.Linear(hidden_size * 2, 64),
            nn.ReLU(),
            nn.Linear(64, 1),
        )

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        """
        Parameters
        ----------
        x : Tensor, shape (batch, seq_len, input_size)
            Sensor readings over a time window.

        Returns
        -------
        rul_pred : Tensor, shape (batch,) — predicted RUL
        attn_weights : Tensor, shape (batch, seq_len) — for visualization
        """
        lstm_out, _ = self.lstm(x)  # (batch, seq, hidden*2)
        context, attn_w = self.attention(lstm_out)  # (batch, hidden*2)
        rul_pred = self.regressor(context).squeeze(-1)  # (batch,)
        return rul_pred, attn_w

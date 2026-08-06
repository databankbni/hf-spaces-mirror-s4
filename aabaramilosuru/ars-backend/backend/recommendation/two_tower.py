"""
Two-tower neural network for user-content engagement prediction.

One tower processes the user interest vector, the other processes the content
embedding. The output is the dot product (or cosine similarity) passed through
a sigmoid → predicted probability of positive engagement.

This module supports:
- Online inference (predict engagement for a (user, content) pair)
- Offline training from logged interactions
- Periodic model checkpointing
"""

import json
import logging
import os
import pickle
import time
from typing import Optional

import numpy as np

# PyTorch is an optional dependency; the model gracefully degrades
# to a dot-product baseline if torch is not available.
try:
    import torch
    import torch.nn as nn
    import torch.optim as optim

    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False
    nn = None
    optim = None

from .storage import get_user_vector, get_content_embedding
from .storage import log_interaction, get_recent_interactions

logger = logging.getLogger(__name__)

_EMBEDDING_DIM = 128
_MODEL_CHECKPOINT = os.path.join(
    os.path.dirname(__file__), "..", ".rec_two_tower.pt"
)# ---------------------------------------------------------------------------
# PyTorch model definition (only when torch is available)
# ---------------------------------------------------------------------------

_model = None
_trained_steps = 0


if TORCH_AVAILABLE:

    class TwoTowerModel(nn.Module):
        """Simple two-tower network.

        User tower:    user_vec (128) → BN → Linear(128→64) → ReLU → Dropout(0.2)
        Content tower: content_vec (128) → BN → Linear(128→64) → ReLU → Dropout(0.2)
        Output:        dot(user_out, content_out) → sigmoid
        """

        def __init__(self, dim: int = _EMBEDDING_DIM):
            super().__init__()
            self.user_tower = nn.Sequential(
                nn.BatchNorm1d(dim),
                nn.Linear(dim, 64),
                nn.ReLU(),
                nn.Dropout(0.2),
            )
            self.content_tower = nn.Sequential(
                nn.BatchNorm1d(dim),
                nn.Linear(dim, 64),
                nn.ReLU(),
                nn.Dropout(0.2),
            )

        def forward(
            self,
            user_vec: torch.Tensor,
            content_vec: torch.Tensor,
        ) -> torch.Tensor:
            user_out = self.user_tower(user_vec)
            content_out = self.content_tower(content_vec)
            logits = (user_out * content_out).sum(dim=1, keepdim=True)
            return torch.sigmoid(logits)

        def predict(self, user_vec: np.ndarray, content_vec: np.ndarray) -> float:
            with torch.no_grad():
                u = torch.from_numpy(user_vec).unsqueeze(0).float()
                c = torch.from_numpy(content_vec).unsqueeze(0).float()
                prob = self.forward(u, c)
                return float(prob.item())


    _TwoTowerModel = TwoTowerModel  # type alias for type hints


# ---------------------------------------------------------------------------
# Global model singleton
# ---------------------------------------------------------------------------

_model = None
_TWO_TOWER_CLASS = TwoTowerModel if TORCH_AVAILABLE else None


def get_model() -> Optional["TwoTowerModel"]:
    """Lazy-initialise and return the global model instance."""
    global _model
    if _model is not None:
        return _model
    if not TORCH_AVAILABLE:
        logger.info("PyTorch not available — two-tower model disabled, using dot-product fallback")
        return None
    _model = TwoTowerModel()
    if os.path.exists(_MODEL_CHECKPOINT):
        try:
            _model.load_state_dict(torch.load(_MODEL_CHECKPOINT))
            _model.eval()
            logger.info("Loaded two-tower model from checkpoint")
        except Exception as e:
            logger.warning("Failed to load model checkpoint: %s", e)
    return _model


def predict_engagement(user_id: str, content_id: str) -> float:
    """Return predicted probability of positive engagement ∈ [0, 1].

    Falls back to a simple dot-product if the neural model is unavailable.
    """
    model = get_model()
    user_vec = get_user_vector(user_id)
    content_vec = get_content_embedding(content_id)

    if content_vec is None:
        return 0.5  # unknown content → neutral

    if model is not None and TORCH_AVAILABLE:
        try:
            return model.predict(user_vec, content_vec)
        except Exception as e:
            logger.debug("Two-tower inference failed: %s — fallback", e)

    # Fallback: normalised dot product → sigmoid
    norm = np.linalg.norm(user_vec) * np.linalg.norm(content_vec)
    dot = float(np.dot(user_vec, content_vec))
    score = dot / (norm + 1e-10)
    return 1.0 / (1.0 + np.exp(-score))


# ---------------------------------------------------------------------------
# Training
# ---------------------------------------------------------------------------


def _prepare_training_data(
    interactions: list[dict],
) -> tuple[list[tuple[np.ndarray, np.ndarray, float]], int]:
    """Convert raw interaction log to (user_vec, content_vec, label) tuples.

    Positive labels for watch > 50% / like / share / comment / rewatch.
    Negative labels for skip-immediately / not-interested / fast-scroll-past.
    """
    data: list[tuple[np.ndarray, np.ndarray, float]] = []
    skipped = 0

    for record in interactions:
        uid = record["user_id"]
        cid = record["content_id"]
        itype = record.get("type", "")

        user_vec = get_user_vector(uid)
        content_vec = get_content_embedding(cid)

        if content_vec is None or np.all(content_vec == 0):
            skipped += 1
            continue

        if itype in ("skip_immediately", "not_interested", "scroll_past_fast"):
            label = 0.0
        elif itype in (
            "watch_75",
            "like",
            "share",
            "comment",
            "rewatch",
            "save",
        ):
            label = 1.0
        elif itype == "watch_50":
            label = 0.8
        elif itype == "scroll_past_slow":
            label = 0.2
        else:
            continue  # skip unknown types

        data.append((user_vec, content_vec, label))

    return data, skipped


def train_epoch(
    model: "TwoTowerModel",
    data: list[tuple[np.ndarray, np.ndarray, float]],
    lr: float = 1e-3,
    batch_size: int = 32,
) -> float:
    """Train the model for one epoch. Returns the average loss."""
    if not TORCH_AVAILABLE or not data:
        return 0.0

    criterion = nn.BCELoss()
    optimizer = optim.Adam(model.parameters(), lr=lr)
    model.train()

    total_loss = 0.0
    n_batches = 0
    rng = np.random.RandomState(int(time.time()))

    indices = list(range(len(data)))
    rng.shuffle(indices)

    for start in range(0, len(indices), batch_size):
        batch_idx = indices[start : start + batch_size]
        batch = [data[i] for i in batch_idx]

        u = torch.from_numpy(np.stack([b[0] for b in batch])).float()
        c = torch.from_numpy(np.stack([b[1] for b in batch])).float()
        labels = torch.tensor([[b[2]] for b in batch], dtype=torch.float32)

        optimizer.zero_grad()
        outputs = model.forward(u, c)
        loss = criterion(outputs, labels)
        loss.backward()
        optimizer.step()

        total_loss += loss.item()
        n_batches += 1

    return total_loss / max(n_batches, 1)


def retrain(
    epochs: int = 3,
    lr: float = 1e-3,
) -> dict:
    """Retrain the two-tower model from the recent interaction log.

    Call this periodically (e.g., every 500 interactions or via a cron job).
    """
    model = get_model()
    if model is None:
        return {"status": "skipped", "reason": "PyTorch unavailable"}

    interactions = get_recent_interactions()
    data, skipped = _prepare_training_data(interactions)

    if not data:
        return {"status": "skipped", "reason": "no training data"}

    losses = []
    for epoch in range(epochs):
        loss = train_epoch(model, data, lr=lr)
        losses.append(round(loss, 6))

    model.eval()
    # Save checkpoint
    try:
        os.makedirs(os.path.dirname(_MODEL_CHECKPOINT), exist_ok=True)
        torch.save(model.state_dict(), _MODEL_CHECKPOINT)
    except Exception as e:
        logger.warning("Failed to save model checkpoint: %s", e)

    global _trained_steps
    _trained_steps += 1

    return {
        "status": "ok",
        "epochs": epochs,
        "losses": losses,
        "samples": len(data),
        "skipped": skipped,
        "total_interactions": len(interactions),
    }

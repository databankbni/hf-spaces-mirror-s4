"""Inference helpers shared by the Gradio portfolio demo and its tests."""

from __future__ import annotations

import csv
import time
from dataclasses import dataclass
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch

from src.models.lstm_attn import BiLSTMAttention


FEATURE_COLS = [
    "s2", "s3", "s4", "s7", "s8", "s9", "s11",
    "s12", "s13", "s14", "s15", "s17", "s20", "s21",
]
WINDOW_SIZE = 50
RUL_CAP = 125.0


class SensorInputError(ValueError):
    """Raised when an uploaded sensor window cannot be used for inference."""


@dataclass(frozen=True)
class PredictionResult:
    predicted_rul: float
    attention: np.ndarray
    raw_window: np.ndarray
    normalized_window: np.ndarray
    latency_ms: float


def read_sensor_csv(path: str | Path) -> np.ndarray:
    """Read a headered or headerless CSV containing exactly 50 x 14 values."""
    path = Path(path)
    try:
        with path.open(newline="", encoding="utf-8-sig") as handle:
            rows = [row for row in csv.reader(handle) if any(cell.strip() for cell in row)]
    except OSError as exc:
        raise SensorInputError(f"Could not read the CSV file: {exc}") from exc

    if not rows:
        raise SensorInputError("The CSV file is empty.")

    try:
        [float(value) for value in rows[0]]
    except ValueError:
        header = [value.strip() for value in rows.pop(0)]
        if header != FEATURE_COLS:
            raise SensorInputError(
                "CSV header must contain the selected sensors in this order: "
                + ", ".join(FEATURE_COLS)
            )

    if len(rows) != WINDOW_SIZE:
        raise SensorInputError(
            f"Expected exactly {WINDOW_SIZE} sensor cycles, but found {len(rows)}."
        )

    if any(len(row) != len(FEATURE_COLS) for row in rows):
        bad_row = next(i for i, row in enumerate(rows, start=1) if len(row) != len(FEATURE_COLS))
        raise SensorInputError(
            f"Row {bad_row} must have {len(FEATURE_COLS)} values "
            f"({', '.join(FEATURE_COLS)})."
        )

    try:
        window = np.asarray(rows, dtype=np.float32)
    except ValueError as exc:
        raise SensorInputError(f"Every sensor value must be numeric: {exc}") from exc

    if not np.isfinite(window).all():
        raise SensorInputError("Sensor values cannot contain blanks, NaN, or infinity.")
    return window


class RULPredictor:
    """Load the model once and perform CPU inference on raw FD001 sensor data."""

    def __init__(self, model_path: str | Path, scaler_path: str | Path):
        self.model = BiLSTMAttention(
            input_size=len(FEATURE_COLS),
            hidden_size=64,
            num_layers=1,
            dropout=0.307,
        )
        state_dict = torch.load(model_path, map_location="cpu", weights_only=True)
        self.model.load_state_dict(state_dict)
        self.model.eval()
        self.scaler = joblib.load(scaler_path)

    def predict(self, raw_window: np.ndarray) -> PredictionResult:
        raw_window = np.asarray(raw_window, dtype=np.float32)
        expected_shape = (WINDOW_SIZE, len(FEATURE_COLS))
        if raw_window.shape != expected_shape:
            raise SensorInputError(
                f"Expected a {expected_shape[0]} x {expected_shape[1]} window, "
                f"but received {tuple(raw_window.shape)}."
            )
        if not np.isfinite(raw_window).all():
            raise SensorInputError("Sensor values must all be finite numbers.")

        started = time.perf_counter()
        # Equivalent to MinMaxScaler.transform, without requiring a DataFrame
        # solely to preserve the feature names stored by scikit-learn.
        normalized = (raw_window * self.scaler.scale_ + self.scaler.min_).astype(np.float32)
        tensor = torch.from_numpy(normalized).unsqueeze(0)
        with torch.inference_mode():
            prediction, attention = self.model(tensor)
        latency_ms = (time.perf_counter() - started) * 1000

        return PredictionResult(
            predicted_rul=float(np.clip(prediction.item(), 0.0, RUL_CAP)),
            attention=attention.squeeze(0).cpu().numpy(),
            raw_window=raw_window,
            normalized_window=normalized,
            latency_ms=latency_ms,
        )


def diagnostic_plot(result: PredictionResult):
    """Plot the most-changing normalized sensors and learned temporal attention."""
    ranges = np.ptp(result.normalized_window, axis=0)
    sensor_indices = np.argsort(ranges)[-4:][::-1]
    cycles = np.arange(1, WINDOW_SIZE + 1)

    fig, (sensor_ax, attention_ax) = plt.subplots(
        2,
        1,
        figsize=(10, 6),
        gridspec_kw={"height_ratios": [2.2, 1]},
        constrained_layout=True,
    )
    colors = ["#f97316", "#0ea5e9", "#8b5cf6", "#10b981"]
    for index, color in zip(sensor_indices, colors):
        sensor_ax.plot(
            cycles,
            result.normalized_window[:, index],
            label=FEATURE_COLS[index],
            color=color,
            linewidth=1.8,
        )
    sensor_ax.set_title("Most-changing sensors in this 50-cycle window")
    sensor_ax.set_ylabel("Normalized reading")
    sensor_ax.grid(alpha=0.18)
    sensor_ax.legend(ncol=4, frameon=False, loc="upper left")

    attention_ax.fill_between(cycles, result.attention, color="#fb7185", alpha=0.3)
    attention_ax.plot(cycles, result.attention, color="#e11d48", linewidth=1.8)
    attention_ax.set_title("Temporal attention (which cycles influenced the model)")
    attention_ax.set_xlabel("Cycle within input window (oldest to newest)")
    attention_ax.set_ylabel("Weight")
    attention_ax.set_xlim(1, WINDOW_SIZE)
    attention_ax.grid(alpha=0.18)
    return fig

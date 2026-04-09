from collections import deque
from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class Prediction:
    label: str
    confidence: float


class DummyCnnLstmModel:
    """
    Heuristic CNN+LSTM-style placeholder with stronger temporal modeling.
    Uses adaptive baselines, cleaned motion regions, and multi-frame consensus
    to improve stability while keeping inference lightweight.
    """

    labels = ["normal", "suspicious", "theft", "fight"]

    def __init__(self) -> None:
        self.prev_gray: np.ndarray | None = None
        self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(
            history=90,
            varThreshold=20,
            detectShadows=False,
        )
        self.motion_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        self.feature_history = deque(maxlen=16)
        self.motion_baseline = 0.03
        self.motion_var = 0.001
        self.edge_baseline = 0.08
        self.edge_var = 0.001
        self.smooth_scores: dict[str, float] = {
            "normal": 0.70,
            "suspicious": 0.10,
            "theft": 0.10,
            "fight": 0.10,
        }
        self.last_label = "normal"
        self.high_risk_streak = 0

    @staticmethod
    def _safe_sigmoid(value: float) -> float:
        return float(1.0 / (1.0 + np.exp(-np.clip(value, -8.0, 8.0))))

    @staticmethod
    def _mean_history(feature_history: deque[dict[str, float]], key: str) -> float:
        return float(np.mean([item[key] for item in feature_history])) if feature_history else 0.0

    @staticmethod
    def _max_history(feature_history: deque[dict[str, float]], key: str) -> float:
        return float(np.max([item[key] for item in feature_history])) if feature_history else 0.0

    def _update_baselines(self, motion_ratio: float, edge_density: float) -> None:
        beta = 0.05
        self.motion_baseline = (1.0 - beta) * self.motion_baseline + beta * motion_ratio
        self.edge_baseline = (1.0 - beta) * self.edge_baseline + beta * edge_density
        self.motion_var = (1.0 - beta) * self.motion_var + beta * (motion_ratio - self.motion_baseline) ** 2
        self.edge_var = (1.0 - beta) * self.edge_var + beta * (edge_density - self.edge_baseline) ** 2

    def _extract_features(self, frame_bgr: np.ndarray) -> dict[str, float]:
        resized = cv2.resize(frame_bgr, (480, 270), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (5, 5), 0)

        brightness = float(np.mean(gray) / 255.0)
        contrast = float(np.std(gray) / 128.0)

        motion_ratio = 0.0
        motion_energy = 0.0
        motion_regions = 0.0
        if self.prev_gray is not None and self.prev_gray.shape == gray.shape:
            diff = cv2.absdiff(gray, self.prev_gray)
            motion_energy = float(np.mean(diff) / 255.0)
            _, motion_mask = cv2.threshold(diff, 20, 255, cv2.THRESH_BINARY)
            motion_mask = cv2.morphologyEx(motion_mask, cv2.MORPH_OPEN, self.motion_kernel)
            motion_mask = cv2.dilate(motion_mask, self.motion_kernel, iterations=1)
            motion_ratio = float(np.mean(motion_mask > 0))
            contours, _ = cv2.findContours(motion_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            significant_regions = 0
            for contour in contours:
                if cv2.contourArea(contour) >= 45:
                    significant_regions += 1
            motion_regions = min(1.0, significant_regions / 6.0)
        self.prev_gray = gray

        edges = cv2.Canny(gray, 70, 150)
        edge_density = float(np.mean(edges > 0))

        fg_mask = self.bg_subtractor.apply(gray)
        _, fg_binary = cv2.threshold(fg_mask, 220, 255, cv2.THRESH_BINARY)
        fg_binary = cv2.morphologyEx(fg_binary, cv2.MORPH_OPEN, self.motion_kernel)
        foreground_ratio = float(np.mean(fg_binary > 0))

        # Sample chroma cheaply from downscaled channels instead of full HSV conversion.
        b_channel, g_channel, r_channel = cv2.split(resized)
        saturation_proxy = np.maximum.reduce([r_channel, g_channel, b_channel]) - np.minimum.reduce(
            [r_channel, g_channel, b_channel]
        )
        saturation = float(np.mean(saturation_proxy) / 255.0)

        self._update_baselines(motion_ratio, edge_density)
        motion_z = (motion_ratio - self.motion_baseline) / float(np.sqrt(self.motion_var + 1e-6))
        edge_z = (edge_density - self.edge_baseline) / float(np.sqrt(self.edge_var + 1e-6))

        return {
            "brightness": brightness,
            "contrast": contrast,
            "motion_ratio": motion_ratio,
            "motion_energy": motion_energy,
            "motion_regions": motion_regions,
            "edge_density": edge_density,
            "foreground_ratio": foreground_ratio,
            "saturation": saturation,
            "motion_z": motion_z,
            "edge_z": edge_z,
        }

    def _compute_raw_scores(self, features: dict[str, float]) -> dict[str, float]:
        history_motion = self._mean_history(self.feature_history, "motion_ratio")
        history_edge = self._mean_history(self.feature_history, "edge_density")
        history_foreground = self._mean_history(self.feature_history, "foreground_ratio")
        history_regions = self._mean_history(self.feature_history, "motion_regions")
        peak_motion_energy = self._max_history(self.feature_history, "motion_energy")
        burst_motion = max(0.0, features["motion_ratio"] - history_motion)
        burst_edge = max(0.0, features["edge_density"] - history_edge)
        burst_foreground = max(0.0, features["foreground_ratio"] - history_foreground)
        region_spike = max(0.0, features["motion_regions"] - history_regions)
        energy_spike = max(0.0, features["motion_energy"] - peak_motion_energy * 0.75)

        theft_logit = (
            1.05 * features["motion_z"]
            + 0.95 * features["foreground_ratio"]
            + 0.75 * burst_foreground
            + 0.60 * burst_motion
            + 0.45 * region_spike
            + 0.25 * energy_spike
            + 0.20 * features["contrast"]
            - 0.45 * features["brightness"]
            - 0.25 * max(0.0, features["saturation"] - 0.45)
        )
        fight_logit = (
            1.15 * features["motion_z"]
            + 0.80 * features["edge_z"]
            + 0.45 * features["saturation"]
            + 0.40 * burst_motion
            + 0.35 * features["motion_regions"]
            + 0.25 * energy_spike
            + 0.25 * features["contrast"]
            - 0.20 * features["brightness"]
        )
        suspicious_logit = (
            0.90 * features["motion_z"]
            + 0.50 * features["edge_z"]
            + 0.40 * features["foreground_ratio"]
            + 0.30 * features["motion_regions"]
            + 0.35 * features["contrast"]
            - 0.15 * features["brightness"]
        )

        theft_score = self._safe_sigmoid(theft_logit)
        fight_score = self._safe_sigmoid(fight_logit)
        suspicious_score = self._safe_sigmoid(suspicious_logit)

        anomaly = max(theft_score, fight_score, suspicious_score)
        normal_score = max(
            0.03,
            1.0
            - (
                0.60 * anomaly
                + 0.20 * features["foreground_ratio"]
                + 0.12 * max(0.0, features["motion_ratio"] - 0.05)
                + 0.08 * max(0.0, features["edge_density"] - 0.10)
            ),
        )

        return {
            "normal": float(normal_score),
            "suspicious": float(suspicious_score),
            "theft": float(theft_score),
            "fight": float(fight_score),
        }

    def predict_from_frame(self, frame_bgr: np.ndarray) -> Prediction:
        features = self._extract_features(frame_bgr)
        self.feature_history.append(features)
        raw_scores = self._compute_raw_scores(features)

        # Temporal smoothing and inertial bias reduce single-frame spikes.
        alpha = 0.28
        for label in self.labels:
            self.smooth_scores[label] = alpha * raw_scores[label] + (1.0 - alpha) * self.smooth_scores[label]

        if self.last_label in self.smooth_scores:
            self.smooth_scores[self.last_label] *= 1.02
        total = sum(max(0.0, score) for score in self.smooth_scores.values()) + 1e-6
        normalized = {k: max(0.0, v) / total for k, v in self.smooth_scores.items()}

        ranked = sorted(normalized.items(), key=lambda kv: kv[1], reverse=True)
        label = ranked[0][0]
        second_prob = ranked[1][1]
        top_prob = ranked[0][1]

        strong_motion_evidence = (
            features["motion_z"] > 0.9
            and features["foreground_ratio"] > 0.015
            and (features["motion_regions"] > 0.10 or features["motion_energy"] > 0.035)
        )

        if label in {"theft", "fight"} and top_prob > 0.40 and strong_motion_evidence:
            self.high_risk_streak += 1
        else:
            self.high_risk_streak = max(0, self.high_risk_streak - 1)

        # Demand consistent evidence before entering high-risk state.
        if label in {"theft", "fight"} and (self.high_risk_streak < 3 or not strong_motion_evidence):
            label = "suspicious" if normalized["suspicious"] >= normalized["normal"] else "normal"
            top_prob = normalized[label]
            second_prob = ranked[0][1] if ranked[0][0] != label else ranked[1][1]

        margin = max(0.0, top_prob - second_prob)
        confidence = float(np.clip(0.58 * top_prob + 0.42 * margin + 0.12, 0.01, 0.99))

        if label == "normal":
            confidence = max(0.55, min(0.97, confidence))
        else:
            confidence = max(0.45, min(0.99, confidence))

        self.last_label = label

        return Prediction(label=label, confidence=confidence)

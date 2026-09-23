from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

import cv2
import numpy as np


@dataclass
class Prediction:
    label: str
    confidence: float
    people_count: int
    behavior: str
    evidence: list[str]


@dataclass
class CameraContext:
    previous_gray: np.ndarray | None = None
    history: deque[dict[str, float]] = field(default_factory=lambda: deque(maxlen=45))
    suspicious_frames: int = 0
    pickup_frames: int = 0


class ContextualActivityModel:
    """Per-camera temporal activity classifier with conservative crowd context.

    A CPU-safe fallback while a trained video model is deployed. It requires a
    sequence of corroborating cues, never treating a single frame as theft.
    """

    def __init__(self) -> None:
        self.contexts: dict[str, CameraContext] = {}
        self.people_detector = cv2.HOGDescriptor()
        self.people_detector.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())

    @staticmethod
    def _sigmoid(value: float) -> float:
        return float(1 / (1 + np.exp(-np.clip(value, -8, 8))))

    def _people_count(self, frame: np.ndarray) -> int:
        small = cv2.resize(frame, (320, 240), interpolation=cv2.INTER_AREA)
        _, weights = self.people_detector.detectMultiScale(small, winStride=(8, 8), padding=(8, 8), scale=1.08)
        return min(12, sum(float(weight) >= 0.35 for weight in weights))

    def predict_from_frame(self, frame_bgr: np.ndarray, camera_name: str) -> Prediction:
        context = self.contexts.setdefault(camera_name or "default", CameraContext())
        resized = cv2.resize(frame_bgr, (480, 270), interpolation=cv2.INTER_AREA)
        gray = cv2.GaussianBlur(cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY), (5, 5), 0)
        people_count = self._people_count(frame_bgr)
        motion_ratio = motion_energy = exit_speed = 0.0
        moving_regions = 0
        if context.previous_gray is not None:
            diff = cv2.absdiff(gray, context.previous_gray)
            motion_energy = float(diff.mean() / 255.0)
            _, mask = cv2.threshold(diff, 22, 255, cv2.THRESH_BINARY)
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
            motion_ratio = float(np.mean(mask > 0))
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            moving_regions = sum(cv2.contourArea(c) >= 80 for c in contours)
            points = cv2.goodFeaturesToTrack(context.previous_gray, 80, 0.01, 8)
            if points is not None:
                next_points, status, _ = cv2.calcOpticalFlowPyrLK(context.previous_gray, gray, points, None)
                if next_points is not None and status is not None and np.any(status):
                    delta = next_points[status.ravel() == 1] - points[status.ravel() == 1]
                    exit_speed = float(np.median(np.linalg.norm(delta, axis=2)) / 100.0)
        context.previous_gray = gray
        baseline = float(np.mean([x["motion"] for x in context.history])) if context.history else motion_ratio
        burst = max(0.0, motion_ratio - baseline)
        pickup = self._sigmoid(18 * burst + 5 * motion_energy + .25 * moving_regions - 1.2)
        flee = self._sigmoid(10 * exit_speed + 12 * burst - 1.1)
        crowd_discount = .42 if people_count >= 2 else 0.0
        suspicious = float(np.clip(.62 * pickup + .45 * flee - crowd_discount, 0, 1))
        theft = float(np.clip(.50 * pickup + .65 * flee - crowd_discount, 0, 1))
        active = suspicious >= .58 and (people_count <= 1 or theft >= .78)
        context.suspicious_frames = context.suspicious_frames + 1 if active else max(0, context.suspicious_frames - 2)
        context.pickup_frames = context.pickup_frames + 1 if pickup >= .60 else max(0, context.pickup_frames - 1)
        context.history.append({"motion": motion_ratio})
        evidence = []
        if pickup >= .60: evidence.append("possible object pickup")
        if flee >= .62: evidence.append("rapid departure after movement")
        if people_count >= 2: evidence.append("multi-person context applied")
        if context.suspicious_frames >= 3:
            label = "theft" if theft >= .68 and context.pickup_frames >= 2 else "suspicious"
            behavior = "possible pickup and flee" if label == "theft" else "prolonged unusual activity"
            confidence = max(theft if label == "theft" else suspicious, .55)
        else:
            label, behavior, confidence = "normal", "normal activity", max(.55, 1 - suspicious)
        return Prediction(label, round(float(confidence), 4), people_count, behavior, evidence)

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timezone
from threading import Lock


@dataclass(slots=True)
class CameraDetectionState:
    history: deque[dict]
    streak_label: str = "normal"
    streak_count: int = 0
    suspicious_since: datetime | None = None


class DetectionStabilizer:
    """Smooth model output per camera to suppress one-off spikes."""

    def __init__(self, history_size: int = 6, min_high_risk_streak: int = 2) -> None:
        self.history_size = history_size
        self.min_high_risk_streak = min_high_risk_streak
        self._states: dict[str, CameraDetectionState] = {}
        self._lock = Lock()

    def stabilize(self, *, camera_name: str, prediction: dict) -> dict:
        with self._lock:
            state = self._states.setdefault(
                camera_name,
                CameraDetectionState(history=deque(maxlen=self.history_size)),
            )
            state.history.append(prediction)

            label_weights: dict[str, float] = defaultdict(float)
            label_hits: dict[str, int] = defaultdict(int)
            confidence_total: dict[str, float] = defaultdict(float)
            history_length = len(state.history)
            for index, item in enumerate(state.history, start=1):
                label = str(item["label"]).strip().lower()
                recency_weight = index / history_length
                weight = float(item["confidence"]) * recency_weight
                label_weights[label] += weight
                confidence_total[label] += weight
                label_hits[label] += 1

            best_label = max(label_weights.items(), key=lambda entry: entry[1])[0]
            avg_confidence = confidence_total[best_label] / max(1, label_hits[best_label])

            latest_label = str(prediction["label"]).strip().lower()
            if latest_label == state.streak_label:
                state.streak_count += 1
            else:
                state.streak_label = latest_label
                state.streak_count = 1

            event_at = prediction.get("received_at") or datetime.now(timezone.utc).isoformat()
            event_dt = datetime.fromisoformat(event_at.replace("Z", "+00:00"))
            risk_active = latest_label in {"suspicious", "theft", "fight"} and float(prediction["confidence"]) >= 0.55
            if risk_active:
                state.suspicious_since = state.suspicious_since or event_dt
            else:
                state.suspicious_since = None
            duration_seconds = max(0, int((event_dt - state.suspicious_since).total_seconds())) if state.suspicious_since else 0

            if best_label in {"theft", "fight"} and state.streak_label != best_label:
                best_label = "suspicious"
                avg_confidence = max(0.45, avg_confidence * 0.82)

            if best_label in {"theft", "fight"} and state.streak_count < self.min_high_risk_streak:
                best_label = "suspicious"
                avg_confidence = max(0.45, avg_confidence * 0.86)

            if best_label == "normal":
                avg_confidence = min(0.98, max(avg_confidence, 0.52))
            else:
                avg_confidence = min(0.995, max(avg_confidence, float(prediction["confidence"]) * 0.75))

            return {
                **prediction,
                "label": best_label,
                "confidence": round(avg_confidence, 4),
                "event_at": event_at,
                "frames_considered": history_length,
                "streak_count": state.streak_count if state.streak_label == best_label else 1,
                "suspicious_duration_seconds": duration_seconds,
            }

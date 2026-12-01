"""Camera-specific polygon lane lookup; lane geometry is never inferred by YOLO."""

import json
from pathlib import Path

from backend.models.lane import Lane


class LaneDetector:
    """Assign image points to explicitly configured lane polygons."""

    def __init__(
        self,
        lanes: list[Lane] | None = None,
        forbidden_transitions: set[tuple[str, str]] | None = None,
    ) -> None:
        self.lanes = lanes if lanes is not None else []
        self.forbidden_transitions = (
            forbidden_transitions if forbidden_transitions is not None else set()
        )

    @classmethod
    def from_json(cls, path: Path | None) -> "LaneDetector":
        if path is None:
            return cls()
        if not path.is_file():
            raise FileNotFoundError(f"Lane configuration was not found: {path}")
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Lane configuration contains invalid JSON: {path}") from exc

        if not isinstance(payload, dict):
            raise ValueError("Lane configuration must be a JSON object.")

        raw_lanes = payload.get("lanes")
        if not isinstance(raw_lanes, list):
            raise ValueError("Lane configuration must contain a 'lanes' array.")

        forbidden_transitions: set[tuple[str, str]] = set()
        for transition in payload.get("forbidden_transitions", []):
            if not isinstance(transition, list) or len(transition) != 2:
                raise ValueError(
                    "Each forbidden transition must be a [source_lane, destination_lane] pair."
                )
            forbidden_transitions.add((str(transition[0]), str(transition[1])))

        return cls(
            [Lane.model_validate(item) for item in raw_lanes],
            forbidden_transitions,
        )

    def lane_for(self, point: tuple[float, float]) -> Lane | None:
        """Return the first configured lane containing the image point, if any."""
        for lane in self.lanes:
            if lane.contains(point):
                return lane
        return None

    def lane_at(self, point: tuple[float, float]) -> str | None:
        """Return the first lane ID containing the image point, if any."""
        lane = self.lane_for(point)
        return lane.lane_id if lane is not None else None

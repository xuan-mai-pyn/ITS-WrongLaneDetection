"""Display the annotated analysis of the project's configured single video."""

import sys
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.config import Settings
from backend.core.alert_manager import AlertManager
from backend.core.detector import YOLODetector
from backend.core.lane_detector import LaneDetector
from backend.core.video_processor import VideoProcessor
from backend.core.wrong_lane_detector import WrongLaneDetector

VIDEO_PATH = Path(r"C:\Users\khang\Downloads\traffic (1).mp4")
LANE_CONFIG_NAME = "single_video_lanes.json"


def main() -> None:
    settings = Settings()
    settings.prepare_directories()

    if not VIDEO_PATH.is_file():
        raise FileNotFoundError(f"Single video was not found: {VIDEO_PATH}")

    lane_config_path = settings.project_root / "configs" / LANE_CONFIG_NAME
    lane_detector = LaneDetector.from_json(lane_config_path)
    run_id = uuid4().hex
    processor = VideoProcessor(
        detector=YOLODetector(settings.model_path),
        lane_detector=lane_detector,
        wrong_lane_detector=WrongLaneDetector(
            lane_detector.forbidden_transitions,
            confirm_frames=settings.violation_confirm_frames,
        ),
        alert_manager=AlertManager(settings.evidence_dir, run_id),
    )

    output_path = settings.processed_dir / f"{VIDEO_PATH.stem}_annotated.mp4"
    result = processor.process(
        input_path=VIDEO_PATH,
        output_path=output_path,
        display_window=True,
    )

    print(f"Processed frames: {result['processed_frames']}")
    print(f"Tracked vehicles: {result['unique_tracked_vehicles']}")
    print(f"Violations: {result['violation_count']}")
    print(f"Annotated video: {output_path}")
    for warning in result["warnings"]:
        print(f"Warning: {warning}")


if __name__ == "__main__":
    main()

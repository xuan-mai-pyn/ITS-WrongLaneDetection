
"""Asynchronous detection orchestration and task-state persistence."""

import json
import logging
from uuid import uuid4

from backend.config import Settings
from backend.core.alert_manager import AlertManager
from backend.core.detector import YOLODetector
from backend.core.lane_detector import LaneDetector
from backend.core.video_processor import VideoProcessor
from backend.core.wrong_lane_detector import WrongLaneDetector
from backend.database.repository import Repository
from backend.models.violation import Violation
from backend.schemas.detection import DetectionTaskRead

logger = logging.getLogger(__name__)


class DetectionService:
    def __init__(self, settings: Settings, repository: Repository) -> None:
        self.settings = settings
        self.repository = repository

    def create_task(self, video_id: str) -> DetectionTaskRead:
        if self.repository.get_video(video_id) is None:
            raise LookupError("Video not found.")

        return self.repository.create_task(
            uuid4().hex,
            video_id,
        )

    def process_task(self, task_id: str) -> None:
        """Run processing and persist explicit success or failure state."""

        task = self.repository.get_task(task_id)

        if task is None:
            raise LookupError(
                f"Detection task {task_id} no longer exists."
            )

        video = self.repository.get_video(task.video_id)

        if video is None:
            self.repository.update_task(
                task_id,
                status="failed",
                error="Source video was not found.",
            )
            return

        output_path = (
            self.settings.processed_dir / f"{task_id}.mp4"
        )

        try:
            self.repository.update_task(
                task_id,
                status="running",
                progress=0,
            )

            # Get the source video path from the database.
            video_path = self.repository.get_video_path(
                task.video_id
            )

            if video_path is None or not video_path.is_file():
                raise FileNotFoundError(
                    "Source video file was not found."
                )

            # Initialize vehicle detection and lane detection.
            detector = YOLODetector(
                self.settings.model_path
            )

            lane_detector = LaneDetector.from_json(
                self.settings.lane_config_path
            )

            # Load forbidden lane transitions.
            forbidden_transitions: set[
                tuple[str, str]
            ] = set()

            if self.settings.lane_config_path is not None:
                config = json.loads(
                    self.settings.lane_config_path.read_text(
                        encoding="utf-8"
                    )
                )

                for transition in config.get(
                    "forbidden_transitions", []
                ):
                    if (
                        not isinstance(transition, list)
                        or len(transition) != 2
                    ):
                        raise ValueError(
                            "Each forbidden transition must be a "
                            "[source_lane, destination_lane] pair."
                        )

                    forbidden_transitions.add(
                        (
                            str(transition[0]),
                            str(transition[1]),
                        )
                    )

            # Initialize video processing components.
            processor = VideoProcessor(
                detector=detector,
                lane_detector=lane_detector,
                wrong_lane_detector=WrongLaneDetector(
                    forbidden_transitions,
                    confirm_frames=(
                        self.settings.violation_confirm_frames
                    ),
                ),
                alert_manager=AlertManager(
                    self.settings.evidence_dir,
                    task_id,
                ),
            )

            # Process the uploaded video.
            result = processor.process(
                input_path=video_path,
                output_path=output_path,
                progress_callback=lambda progress, frame:
                    self.repository.update_task(
                        task_id,
                        progress=progress,
                        current_frame=frame,
                    ),
            )

            # ==========================================
            # TASK 22: Validate vehicle recognition data
            # ==========================================

            if "vehicles" not in result:
                raise ValueError(
                    "Missing vehicles in detection result."
                )

            vehicles = result["vehicles"]

            if not isinstance(vehicles, list):
                raise ValueError(
                    "Vehicle data must be a list."
                )

            required_fields = [
                "track_id",
                "vehicle_type",
                "lane_id",
                "violation_status",
                "source_lane",
                "destination_lane",
                "frame_index",
                "timestamp_seconds",
            ]

            seen_ids = set()

            for vehicle in vehicles:
                if not isinstance(vehicle, dict):
                    raise ValueError(
                        "Each vehicle must be a dictionary."
                    )

                for field in required_fields:
                    if field not in vehicle:
                        raise ValueError(
                            f"Vehicle data missing field: {field}"
                        )

                track_id = vehicle["track_id"]

                if (
                    not isinstance(track_id, int)
                    or isinstance(track_id, bool)
                ):
                    raise ValueError(
                        "Invalid vehicle track_id."
                    )

                if track_id in seen_ids:
                    raise ValueError(
                        "Duplicate vehicle track_id."
                    )

                seen_ids.add(track_id)

                if (
                    not isinstance(
                        vehicle["vehicle_type"], str
                    )
                    or not vehicle["vehicle_type"]
                ):
                    raise ValueError(
                        "Invalid vehicle type."
                    )

                lane_id = vehicle["lane_id"]

                if (
                    lane_id is not None
                    and not isinstance(lane_id, str)
                ):
                    raise ValueError(
                        "Invalid lane ID."
                    )

                status = vehicle["violation_status"]

                if status not in (
                    "detected",
                    "not_detected",
                ):
                    raise ValueError(
                        "Invalid violation status."
                    )

                source_lane = vehicle["source_lane"]
                destination_lane = vehicle["destination_lane"]

                for lane in (
                    source_lane,
                    destination_lane,
                ):
                    if (
                        lane is not None
                        and not isinstance(lane, str)
                    ):
                        raise ValueError(
                            "Invalid transition lane."
                        )

                if status == "detected":
                    if (
                        not source_lane
                        or not destination_lane
                    ):
                        raise ValueError(
                            "Detected violation is missing "
                            "source or destination lane."
                        )

                frame_index = vehicle["frame_index"]

                if (
                    not isinstance(frame_index, int)
                    or isinstance(frame_index, bool)
                    or frame_index < 1
                ):
                    raise ValueError(
                        "Invalid frame index."
                    )

                timestamp = vehicle[
                    "timestamp_seconds"
                ]

                if (
                    not isinstance(timestamp, (int, float))
                    or isinstance(timestamp, bool)
                    or timestamp < 0
                ):
                    raise ValueError(
                        "Invalid timestamp."
                    )

            # Compare the number of vehicle records.
            if (
                len(vehicles)
                != result["unique_tracked_vehicles"]
            ):
                raise ValueError(
                    "Vehicle count does not match "
                    "tracked vehicles."
                )

            logger.info(
                "Task %s: validated %d vehicle records",
                task_id,
                len(vehicles),
            )

            # ==========================================
            # Save violations to SQLite.
            # ==========================================

            self.repository.save_violations(
                task_id,
                task.video_id,
                [
                    Violation.model_validate(item)
                    for item in result["violations"]
                ],
            )

            # Update video processing metrics.
            self.repository.update_video_metrics(
                task.video_id,
                processing_seconds=result[
                    "processing_seconds"
                ],
                vehicle_type_counts=result[
                    "vehicle_type_counts"
                ],
                processed_frames=result[
                    "processed_frames"
                ],
                vehicle_count=result[
                    "unique_tracked_vehicles"
                ],
                violation_count=result[
                    "violation_count"
                ],
            )

            # Save the complete result, including vehicles.
            self.repository.update_task(
                task_id,
                status="completed",
                progress=100,
                current_frame=result[
                    "processed_frames"
                ],
                result=result,
                output_path=output_path,
            )

        except Exception as exc:
            logger.exception(
                "Detection task %s failed",
                task_id,
            )

            output_path.unlink(
                missing_ok=True
            )

            self.repository.update_video_status(
                task.video_id,
                "failed",
            )

            self.repository.update_task(
                task_id,
                status="failed",
                error=str(exc),
            )

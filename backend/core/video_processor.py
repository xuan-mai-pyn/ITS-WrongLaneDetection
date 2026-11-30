
"""Frame-by-frame video analysis and annotated-video export."""

from collections import Counter
from pathlib import Path
from time import perf_counter
from typing import Any, Callable

import numpy as np

from backend.core.alert_manager import AlertManager
from backend.core.detector import YOLODetector
from backend.core.lane_detector import LaneDetector
from backend.core.tracker import VehicleTracker
from backend.core.wrong_lane_detector import (
    LaneRestrictionDetector,
    WrongLaneDetector,
)
from backend.models.violation import Violation
from backend.utils.file_handler import ensure_parent
from backend.utils.image_utils import vehicle_foot_point


class VideoProcessor:
    """Compose the detection, tracking, lane, and violation components."""

    def __init__(
        self,
        detector: YOLODetector,
        lane_detector: LaneDetector,
        wrong_lane_detector: WrongLaneDetector,
        alert_manager: AlertManager,
    ) -> None:
        self.detector = detector
        self.tracker = VehicleTracker(detector)
        self.lane_detector = lane_detector
        self.wrong_lane_detector = wrong_lane_detector
        self.lane_restriction_detector = LaneRestrictionDetector(
            wrong_lane_detector.confirm_frames
        )
        self.alert_manager = alert_manager

    def process(
        self,
        input_path: Path,
        output_path: Path,
        progress_callback: Callable[[int, int], None] | None = None,
        display_window: bool = False,
        window_name: str = "ITS Video Detection",
    ) -> dict[str, Any]:
        """Process a video; optionally display annotated frames in a GUI window."""
        import cv2

        capture = cv2.VideoCapture(str(input_path))
        if not capture.isOpened():
            raise ValueError(
                f"OpenCV could not open the uploaded video: {input_path.name}"
            )

        fps = capture.get(cv2.CAP_PROP_FPS) or 25.0
        total_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))

        if width <= 0 or height <= 0:
            capture.release()
            raise ValueError(
                "The uploaded video has invalid frame dimensions."
            )

        ensure_parent(output_path)

        writer = cv2.VideoWriter(
            str(output_path),
            cv2.VideoWriter_fourcc(*"mp4v"),
            fps,
            (width, height),
        )

        if not writer.isOpened():
            capture.release()
            raise OSError(
                f"OpenCV could not create the processed video: {output_path}"
            )

        started = perf_counter()
        frame_index = 0
        last_progress = -1
        window_created = False

        vehicle_ids: set[int] = set()
        vehicle_classes: dict[int, str] = {}
        vehicle_data: dict[int, dict[str, Any]] = {}
        violations: list[Violation] = []
        confirmed_lane_restrictions: set[tuple[int, str, str]] = set()

        try:
            if display_window:
                cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
                window_created = True

            while True:
                ok, frame = capture.read()
                if not ok:
                    break

                frame_index += 1
                timestamp = (frame_index - 1) / fps
                tracks = self.tracker.update(frame)

                # Draw configured lane polygons.
                for lane in self.lane_detector.lanes:
                    polygon = np.asarray(
                        lane.polygon, dtype=np.int32
                    )

                    cv2.polylines(
                        frame,
                        [polygon],
                        True,
                        (255, 180, 0),
                        2,
                    )

                    cv2.putText(
                        frame,
                        lane.id,
                        tuple(polygon[0]),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (255, 180, 0),
                        2,
                    )

                # Detect and track vehicles.
                for vehicle in tracks:
                    x1, y1, x2, y2 = (
                        int(value) for value in vehicle.box
                    )

                    color = (0, 180, 0)
                    label = (
                        f"{vehicle.label} "
                        f"{vehicle.confidence:.2f}"
                    )

                    if vehicle.track_id is not None:
                        track_id = vehicle.track_id

                        vehicle_ids.add(track_id)
                        vehicle_type = vehicle_classes.setdefault(
                            track_id,
                            vehicle.label,
                        )

                        label = (
                            f"ID {track_id} | {vehicle_type} "
                            f"{vehicle.confidence:.2f}"
                        )

                        # Determine the current lane.
                        lane = self.lane_detector.lane_for(
                            vehicle_foot_point(vehicle)
                        )
                        lane_id = lane.id if lane is not None else None
                        label += f" | {lane_id or 'lane unknown'}"

                        # Check forbidden lane transitions.
                        # Always use the actual lane result of this frame.
                        detected_violations = [
                            self.wrong_lane_detector.update(
                                track_id,
                                lane_id,
                                frame_index,
                                timestamp,
                            ),
                            self.lane_restriction_detector.update(
                                track_id,
                                lane,
                                vehicle_type,
                                frame_index,
                                timestamp,
                            ),
                        ]

                        # TASK 22: Store vehicle recognition data.
                        if track_id not in vehicle_data:
                            vehicle_data[track_id] = {
                                "track_id": track_id,
                                "vehicle_type": vehicle_type,
                                "lane_id": lane_id,
                                "violation_status": "not_detected",
                                "violation_type": None,
                                "source_lane": None,
                                "destination_lane": None,
                                "frame_index": frame_index,
                                "timestamp_seconds": round(
                                    timestamp, 2
                                ),
                            }
                        else:
                            # TASK 22: Keep the last valid lane.
                            # Do not overwrite a valid lane with None.
                            if lane_id is not None:
                                vehicle_data[track_id]["lane_id"] = lane_id

                            vehicle_data[track_id]["frame_index"] = frame_index
                            vehicle_data[track_id]["timestamp_seconds"] = round(
                                timestamp, 2
                            )

                        # Update the violation status.
                        for violation in detected_violations:
                            if violation is None:
                                continue

                            vehicle_data[track_id][
                                "violation_status"
                            ] = "detected"
                            vehicle_data[track_id][
                                "violation_type"
                            ] = violation.violation_type

                            vehicle_data[track_id][
                                "source_lane"
                            ] = violation.source_lane

                            vehicle_data[track_id][
                                "destination_lane"
                            ] = violation.destination_lane

                            violations.append(violation)

                            color = (0, 0, 255)
                            if violation.violation_type == "vehicle_in_wrong_lane":
                                if (
                                    violation.lane_id is not None
                                    and violation.vehicle_type is not None
                                ):
                                    confirmed_lane_restrictions.add(
                                        (
                                            track_id,
                                            violation.lane_id,
                                            violation.vehicle_type,
                                        )
                                    )
                                label = (
                                    f"WRONG LANE | {vehicle_type} in "
                                    f"{violation.lane_id} | ID {track_id}"
                                )
                            else:
                                label = f"WRONG LANE | ID {track_id}"

                            evidence_path = (
                                self.alert_manager.save_evidence(
                                    violation,
                                    frame,
                                )
                            )

                            if evidence_path is not None:
                                violation.evidence_path = str(
                                    evidence_path
                                )

                        if (
                            lane is not None
                            and lane.allowed_vehicle_types is not None
                            and vehicle_type not in lane.allowed_vehicle_types
                            and (
                                track_id,
                                lane.id,
                                vehicle_type,
                            )
                            in confirmed_lane_restrictions
                        ):
                            color = (0, 0, 255)
                            label = (
                                f"WRONG LANE | {vehicle_type} in "
                                f"{lane.id} | ID {track_id}"
                            )

                    cv2.rectangle(
                        frame,
                        (x1, y1),
                        (x2, y2),
                        color,
                        2,
                    )

                    cv2.putText(
                        frame,
                        label,
                        (x1, max(y1 - 8, 15)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5,
                        color,
                        2,
                    )

                writer.write(frame)

                if display_window:
                    cv2.imshow(window_name, frame)
                    delay_ms = max(1, round(1000 / fps))
                    if cv2.waitKey(delay_ms) & 0xFF in (ord("q"), 27):
                        break

                if progress_callback and total_frames > 0:
                    progress = min(
                        int(frame_index * 100 / total_frames),
                        99,
                    )

                    if progress > last_progress:
                        progress_callback(
                            progress,
                            frame_index,
                        )
                        last_progress = progress

        finally:
            capture.release()
            writer.release()
            if window_created:
                cv2.destroyWindow(window_name)

        if frame_index == 0:
            raise ValueError(
                "The uploaded video contains no readable frames."
            )

        elapsed = perf_counter() - started

        warnings: list[str] = []
        has_vehicle_class_rules = any(
            lane.allowed_vehicle_types is not None
            for lane in self.lane_detector.lanes
        )
        has_lane_rules = (
            bool(self.wrong_lane_detector.forbidden_transitions)
            or has_vehicle_class_rules
        )

        if not self.lane_detector.lanes:
            warnings.append(
                "No lane polygons were configured; "
                "wrong-lane behavior was not evaluated."
            )

        elif not has_lane_rules:
            warnings.append(
                "No lane restrictions were configured; "
                "wrong-lane behavior was not evaluated."
            )

        return {
            "processed_frames": frame_index,
            "unique_tracked_vehicles": len(vehicle_ids),
            "vehicle_type_counts": dict(
                Counter(vehicle_classes.values())
            ),
            "violation_count": len(violations),
            "processing_seconds": round(elapsed, 3),
            "analysis_scope": (
                "configured_lane_rules"
                if (
                    self.lane_detector.lanes
                    and has_lane_rules
                )
                else "detection_only"
            ),
            "warnings": warnings,
            "violations": [
                violation.model_dump(mode="json")
                for violation in violations
            ],

            # TASK 22: Data for the user interface.
            # lane_id stores the last valid observed lane.
            "vehicles": list(vehicle_data.values()),
        }

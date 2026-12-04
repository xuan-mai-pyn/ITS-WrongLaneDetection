"""
Điều phối toàn bộ quá trình phân tích video theo từng khung hình.

Đây là module trung tâm của pipeline xử lý, kết nối tất cả các thành phần:
    YOLODetector → VehicleTracker → LaneDetector → WrongLaneDetector → AlertManager

Quy trình xử lý mỗi khung hình (frame):
    1. Đọc frame từ video nguồn.
    2. Phát hiện phương tiện bằng YOLO (detector).
    3. Gán và theo dõi ID phương tiện qua ByteTrack (tracker).
    4. Xác định phương tiện thuộc làn nào bằng Polygon (lane_detector).
    5. Kiểm tra vi phạm chuyển làn trái phép (wrong_lane_detector).
    6. Lưu ảnh bằng chứng nếu có vi phạm (alert_manager).
    7. Vẽ bounding box, ID, nhãn lên frame và ghi vào video đầu ra.

"""

from __future__ import annotations

import logging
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

logger = logging.getLogger(__name__)

# ── Màu sắc hiển thị trên video (BGR) ──
COLOR_NORMAL = (0, 180, 0)       # Xanh lá: phương tiện bình thường
COLOR_VIOLATION = (0, 0, 255)    # Đỏ: phương tiện vi phạm
COLOR_LANE_BORDER = (255, 180, 0)  # Vàng cam: viền làn đường


def _open_video_writer(
    cv2_module: Any,
    output_path: Path,
    fps: float,
    width: int,
    height: int,
) -> Any:
    """Ưu tiên xuất H.264 (tương thích trình duyệt Web), fallback về mp4v nếu cần."""
    candidates: list[tuple[int, str]] = []
    if hasattr(cv2_module, "CAP_MSMF") and width % 2 == 0 and height % 2 == 0:
        candidates.append((cv2_module.CAP_MSMF, "avc1"))
    candidates.append((cv2_module.CAP_ANY, "mp4v"))

    for api_pref, codec in candidates:
        writer = cv2_module.VideoWriter(
            str(output_path),
            api_pref,
            cv2_module.VideoWriter_fourcc(*codec),
            fps,
            (width, height),
        )
        if writer.isOpened():
            logger.info("Khởi tạo VideoWriter thành công với codec %s.", codec)
            return writer
        writer.release()

    raise OSError(f"OpenCV không thể tạo video đầu ra: {output_path}")


class VideoProcessor:
    """
    Điều phối toàn bộ quá trình xử lý video.

    Ghép nối các module phát hiện, theo dõi, xác định làn và nhận diện vi phạm
    thành một pipeline xử lý hoàn chỉnh. Không viết lại thuật toán YOLO,
    tracker hay thuật toán xác định làn trong file này.

    Attributes:
        detector: Module phát hiện phương tiện bằng YOLO.
        tracker: Module theo dõi phương tiện qua ByteTrack.
        lane_detector: Module xác định làn đường bằng Polygon.
        wrong_lane_detector: Module kiểm tra vi phạm chuyển làn.
        alert_manager: Module quản lý cảnh báo và lưu ảnh bằng chứng.
    """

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
    ) -> dict[str, Any]:
        """
        Xử lý toàn bộ video từ đầu đến cuối.

        Args:
            input_path: Đường dẫn file video nguồn cần phân tích.
            output_path: Đường dẫn file video đầu ra (đã vẽ bounding box).
            progress_callback: Hàm callback nhận (phần_trăm, số_frame) để
                               cập nhật thanh tiến trình trên Frontend.

        Returns:
            dict: Kết quả tổng hợp bao gồm:
                - processed_frames: Tổng số khung hình đã xử lý.
                - unique_tracked_vehicles: Số phương tiện duy nhất.
                - vehicle_type_counts: Thống kê theo loại xe.
                - violation_count: Số vi phạm phát hiện được.
                - processing_seconds: Thời gian xử lý (giây).
                - analysis_scope: Phạm vi phân tích (detection_only hoặc configured_lane_rules).
                - warnings: Danh sách cảnh báo.
                - violations: Chi tiết từng vụ vi phạm.

        Raises:
            ValueError: Video không mở được hoặc không có khung hình hợp lệ.
            OSError: Không thể tạo file video đầu ra.
        """
        import cv2

        # ── Bước 1: Mở video nguồn và đọc thông số kỹ thuật ──
        capture = cv2.VideoCapture(str(input_path))
        if not capture.isOpened():
            raise ValueError(
                f"OpenCV không thể mở video: {input_path.name}"
            )

        fps = capture.get(cv2.CAP_PROP_FPS) or 25.0
        total_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))

        if width <= 0 or height <= 0:
            capture.release()
            raise ValueError("Video có kích thước khung hình không hợp lệ.")

        logger.info(
            "Bắt đầu xử lý video: %s (%dx%d, %.1f FPS, ~%d frames)",
            input_path.name, width, height, fps, total_frames,
        )

        # ── Bước 2: Khởi tạo VideoWriter để ghi video đầu ra ──
        ensure_parent(output_path)
        try:
            writer = _open_video_writer(cv2, output_path, fps, width, height)
        except OSError:
            capture.release()
            raise

        # ── Bước 3: Vòng lặp xử lý từng khung hình ──
        started = perf_counter()
        frame_index = 0
        last_progress = -1
        vehicle_ids: set[int] = set()
        vehicle_classes: dict[int, str] = {}
        vehicle_data: dict[int, dict[str, Any]] = {}
        violations: list[Violation] = []
        confirmed_lane_restrictions: set[tuple[int, str, str]] = set()

        try:
            while True:
                ok, frame = capture.read()
                if not ok:
                    break
                frame_index += 1
                timestamp = (frame_index - 1) / fps

                # ── 3a. Phát hiện và theo dõi phương tiện ──
                tracks = self.tracker.update(frame)

                # ── 3b. Vẽ viền và nhãn các làn đường lên khung hình ──
                for lane in self.lane_detector.lanes:
                    polygon = np.asarray(lane.polygon, dtype=np.int32)
                    cv2.polylines(frame, [polygon], True, COLOR_LANE_BORDER, 2)
                    # Đặt nhãn tại trọng tâm vùng làn để tránh chồng chéo ở đỉnh hội tụ
                    label_x = min(max(int(np.mean(polygon[:, 0])) - 30, 10), max(width - 95, 10))
                    label_y = min(max(int(np.mean(polygon[:, 1])) + 40, 30), max(height - 15, 30))
                    cv2.putText(
                        frame,
                        lane.lane_id,
                        (label_x, label_y),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        COLOR_LANE_BORDER,
                        2,
                    )

                # ── 3c. Xử lý từng phương tiện được phát hiện ──
                for vehicle in tracks:
                    x1, y1, x2, y2 = (int(v) for v in vehicle.box)
                    color = COLOR_NORMAL
                    label = f"{vehicle.label} {vehicle.confidence:.2f}"

                    if vehicle.track_id is not None:
                        track_id = vehicle.track_id
                        vehicle_ids.add(track_id)
                        vehicle_type = vehicle_classes.setdefault(track_id, vehicle.label)

                        # Xác định làn hiện tại bằng điểm bottom-center
                        lane = self.lane_detector.lane_for(
                            vehicle_foot_point(vehicle)
                        )
                        lane_id = lane.lane_id if lane is not None else None
                        label = f"ID {track_id} | {vehicle_type} {vehicle.confidence:.2f}"
                        if lane_id is not None:
                            label += f" | {lane_id}"

                        # Kiểm tra cả 2 loại quy tắc: chuyển làn cấm & sai loại xe của làn
                        detected_violations = [
                            self.wrong_lane_detector.update(
                                track_id,
                                lane_id,
                                frame_index,
                                timestamp,
                                vehicle_type,
                            ),
                            self.lane_restriction_detector.update(
                                track_id,
                                lane,
                                vehicle_type,
                                frame_index,
                                timestamp,
                            ),
                        ]

                        # Lưu/cập nhật thông tin nhận diện mới nhất của phương tiện
                        record = vehicle_data.get(track_id)
                        if record is None:
                            record = {
                                "track_id": track_id,
                                "vehicle_type": vehicle_type,
                                "lane_id": lane_id,
                                "violation_status": "not_detected",
                                "violation_type": None,
                                "source_lane": None,
                                "destination_lane": None,
                                "frame_index": frame_index,
                                "timestamp_seconds": round(timestamp, 2),
                            }
                            vehicle_data[track_id] = record
                        else:
                            # Chỉ cập nhật lane_id khi xác định được làn hợp lệ
                            if lane_id is not None:
                                record["lane_id"] = lane_id
                            record["frame_index"] = frame_index
                            record["timestamp_seconds"] = round(timestamp, 2)

                        # Nếu phát hiện vi phạm: cập nhật trạng thái, đổi màu đỏ và lưu bằng chứng
                        for violation in detected_violations:
                            if violation is None:
                                continue
                            record["violation_status"] = "detected"
                            record["violation_type"] = violation.violation_type
                            record["source_lane"] = violation.source_lane
                            record["destination_lane"] = violation.destination_lane
                            violations.append(violation)
                            color = COLOR_VIOLATION
                            if violation.violation_type == "vehicle_in_wrong_lane":
                                if violation.lane_id is not None and violation.vehicle_type is not None:
                                    confirmed_lane_restrictions.add(
                                        (track_id, violation.lane_id, violation.vehicle_type)
                                    )
                                label = f"WRONG LANE | {vehicle_type} in {violation.lane_id} | ID {track_id}"
                            else:
                                label = f"WRONG LANE | ID {track_id}"
                            evidence_path = self.alert_manager.save_evidence(
                                violation, frame
                            )
                            if evidence_path is not None:
                                violation.evidence_path = str(evidence_path)

                        # Giữ cảnh báo đỏ liên tục khi xe vi phạm vẫn còn ở trong làn cấm
                        if (
                            lane is not None
                            and lane.allowed_vehicle_types is not None
                            and vehicle_type not in lane.allowed_vehicle_types
                            and (track_id, lane.lane_id, vehicle_type) in confirmed_lane_restrictions
                        ):
                            color = COLOR_VIOLATION
                            label = f"WRONG LANE | {vehicle_type} in {lane.lane_id} | ID {track_id}"

                    # Vẽ bounding box và nhãn lên khung hình
                    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                    cv2.putText(
                        frame,
                        label,
                        (x1, max(y1 - 8, 15)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5,
                        color,
                        2,
                    )

                # ── 3d. Ghi khung hình đã xử lý vào video đầu ra ──
                writer.write(frame)

                # ── 3e. Cập nhật tiến trình cho Frontend ──
                if progress_callback and total_frames > 0:
                    progress = min(int(frame_index * 100 / total_frames), 99)
                    if progress > last_progress:
                        progress_callback(progress, frame_index)
                        last_progress = progress

        finally:
            capture.release()
            writer.release()

        # ── Bước 4: Kiểm tra kết quả và tổng hợp báo cáo ──
        if frame_index == 0:
            raise ValueError("Video không chứa khung hình nào có thể đọc được.")

        elapsed = perf_counter() - started
        logger.info(
            "Hoàn thành xử lý: %d frames, %d phương tiện, %d vi phạm (%.2fs)",
            frame_index, len(vehicle_ids), len(violations), elapsed,
        )

        # Thu thập cảnh báo về cấu hình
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
                "Chưa cấu hình polygon làn đường; không thể đánh giá vi phạm sai làn."
            )
        elif not has_lane_rules:
            warnings.append(
                "Chưa cấu hình quy tắc chuyển làn cấm hoặc loại xe cho phép; không thể đánh giá vi phạm sai làn."
            )

        return {
            "processed_frames": frame_index,
            "unique_tracked_vehicles": len(vehicle_ids),
            "vehicle_type_counts": dict(Counter(vehicle_classes.values())),
            "violation_count": len(violations),
            "processing_seconds": round(elapsed, 3),
            "analysis_scope": (
                "configured_lane_rules"
                if self.lane_detector.lanes and has_lane_rules
                else "detection_only"
            ),
            "warnings": warnings,
            "violations": [
                violation.model_dump(mode="json") for violation in violations
            ],
            "vehicles": list(vehicle_data.values()),
        }

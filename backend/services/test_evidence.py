
from pathlib import Path

import numpy as np

from backend.core.alert_manager import AlertManager
from backend.core.wrong_lane_detector import WrongLaneDetector

detector = WrongLaneDetector(
    {("lane_2", "lane_3")},
    confirm_frames=8
)

manager = AlertManager(
    Path("storage/evidence"),
    "test_violation"
)

# Tao anh gia lap
frame_image = np.zeros((720, 1280, 3), dtype=np.uint8)

# Xe di trong lane_2
for frame in range(1, 9):
    detector.update(10, "lane_2", frame, frame / 25)

# Xe chuyen sang lane_3
for frame in range(9, 21):
    violation = detector.update(
        10, "lane_3", frame, frame / 25
    )

    if violation is not None:
        path = manager.save_evidence(
            violation, frame_image
        )

        print("PHAT HIEN VI PHAM!")
        print("Anh bang chung:", path)
        print("File ton tai:", path.is_file() if path else False)
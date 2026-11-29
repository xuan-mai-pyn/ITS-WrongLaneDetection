import json
import os
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

from backend.core.lane_detector import LaneDetector

VIDEO = r"storage\uploads\688f46a987c54b2cbb826af4d1c0fafa.mp4"  # ĐÃ SỬA: video đường phố mới
WEIGHTS = r"models\weights\yolo11n.pt"
LANES = Path(r"configs\lanes_selected.json")
FRAMES = {0, 23, 53, 84, 110, 145}
OUT = "scratch_out_new"  # ĐÃ SỬA: lưu sang thư mục mới, không ghi đè ảnh cũ
os.makedirs(OUT, exist_ok=True)

detector = LaneDetector.from_json(LANES)
payload = json.loads(LANES.read_text(encoding="utf-8"))


def find_points(item):
    for val in item.values():
        if (isinstance(val, list) and val and isinstance(val[0], (list, tuple))
                and len(val[0]) == 2):
            return val
    return None


polys = []
for item in payload["lanes"]:
    pts = find_points(item)
    if pts:
        polys.append((item.get("id", "?"), np.array(pts, dtype=np.int32)))
print("Số đa giác đọc được:", len(polys), [lid for lid, _ in polys])

LANE_COLORS = [(255, 128, 0), (0, 200, 255), (0, 255, 128), (200, 0, 255)]
FONT = cv2.FONT_HERSHEY_SIMPLEX
counts = Counter()

model = YOLO(WEIGHTS)
for i, r in enumerate(model.track(source=VIDEO, stream=True, persist=True,
        tracker="bytetrack.yaml", conf=0.35, classes=[2, 3, 5, 7], verbose=False)):
    frame = None
    if i in FRAMES:
        frame = r.orig_img.copy()
        overlay = frame.copy()
        for k, (_, poly) in enumerate(polys):
            cv2.fillPoly(overlay, [poly], LANE_COLORS[k % 4])
        frame = cv2.addWeighted(overlay, 0.25, frame, 0.75, 0)
        for k, (lid, poly) in enumerate(polys):
            cv2.polylines(frame, [poly], True, LANE_COLORS[k % 4], 3)
            cv2.putText(frame, lid, tuple(int(v) for v in poly[0]),
                        FONT, 1.2, LANE_COLORS[k % 4], 3)

    if r.boxes.id is not None:
        for tid, (x1, y1, x2, y2) in zip(r.boxes.id.int().tolist(),
                                         r.boxes.xyxy.tolist()):
            pt = ((x1 + x2) / 2, y2)
            lane = detector.lane_at(pt)
            counts[lane or "None"] += 1
            if frame is not None:
                color = (0, 200, 0) if lane else (0, 0, 255)
                cv2.rectangle(frame, (int(x1), int(y1)), (int(x2), int(y2)), color, 2)
                cv2.circle(frame, (int(pt[0]), int(pt[1])), 10, color, -1)
                cv2.putText(frame, f"id{tid} {lane or 'None'}",
                            (int(x1), max(int(y1) - 8, 20)), FONT, 0.9, color, 2)

    if frame is not None:
        cv2.imwrite(os.path.join(OUT, f"lane_view_frame{i:03d}.jpg"), frame)

print("\nSố lượt quan sát theo làn:")
for name, n in counts.most_common():
    print(f"  {name}: {n}")
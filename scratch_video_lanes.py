from collections import Counter, defaultdict
from pathlib import Path

import cv2
from ultralytics import YOLO

from backend.core.lane_detector import LaneDetector
from backend.core.wrong_lane_detector import WrongLaneDetector

VIDEO = r"data\samples\Video02.mp4"
WEIGHTS = r"models\weights\yolo11n.pt"
LANES = Path(r"configs\lanes_selected.json")
FORBIDDEN = {("lane_2", "lane_3")}

fps = cv2.VideoCapture(VIDEO).get(cv2.CAP_PROP_FPS) or 25.0
lane_detector = LaneDetector.from_json(LANES)
wrong = WrongLaneDetector(FORBIDDEN, confirm_frames=8)
model = YOLO(WEIGHTS)

history = defaultdict(list)      # track_id -> [(frame, lane)]
violations = []
total_obs = 0
none_obs = 0

for i, r in enumerate(model.track(source=VIDEO, stream=True, persist=True,
        tracker="bytetrack.yaml", conf=0.35, classes=[2, 3, 5, 7], verbose=False)):
    if r.boxes.id is None:
        continue
    ids = r.boxes.id.int().tolist()
    boxes = r.boxes.xyxy.tolist()
    for tid, (x1, y1, x2, y2) in zip(ids, boxes):
        lane = lane_detector.lane_at(((x1 + x2) / 2, y2))
        history[tid].append((i, lane))
        total_obs += 1
        none_obs += lane is None
        v = wrong.update(tid, lane, i, i / fps)
        if v is not None:
            violations.append(v)

print(f"FPS video: {fps:.1f}")
print(f"Tổng lượt quan sát: {total_obs}, trong đó ngoài mọi làn (None): "
      f"{none_obs} ({100 * none_obs / max(total_obs, 1):.1f}%)")
print(f"Số cảnh báo: {len(violations)}")
for v in violations:
    print("  ", v)

transitions = Counter()
forbidden_tracks = []
for tid, seq in history.items():
    lanes = [ln for _, ln in seq if ln is not None]
    runs = []
    for ln in lanes:
        if not runs or runs[-1][0] != ln:
            runs.append([ln, 1])
        else:
            runs[-1][1] += 1
    for a, b in zip(runs, runs[1:]):
        transitions[(a[0], b[0])] += 1
        if (a[0], b[0]) in FORBIDDEN:
            forbidden_tracks.append((tid, runs))

print("\nSố lần chuyển làn quan sát được:")
for (a, b), n in sorted(transitions.items()):
    mark = "  <-- bị cấm" if (a, b) in FORBIDDEN else ""
    print(f"  {a} -> {b}: {n}{mark}")

print(f"\nXe có chuyển lane_2 -> lane_3: {len(forbidden_tracks)}")
for tid, runs in forbidden_tracks:
    print(f"  ID {tid}: {[(ln, n) for ln, n in runs]}")
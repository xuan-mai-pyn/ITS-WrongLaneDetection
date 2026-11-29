import os
import cv2
from collections import defaultdict
from ultralytics import YOLO

VIDEO = r"data\samples\Video02.mp4"
IDS = [1, 46, 20, 31]            # các ID muốn xem
OUT = "scratch_out"
EXTRA = {110, 130, 145, 148}     # frame bổ sung cần lưu ảnh cho ID 46
os.makedirs(OUT, exist_ok=True)

model = YOLO(r"models\weights\yolo11n.pt")
timeline = defaultdict(list)
last_label = {}

for i, r in enumerate(model.track(source=VIDEO, stream=True, persist=True,
        tracker="bytetrack.yaml", conf=0.35, classes=[2, 3, 5, 7], verbose=False)):
    if r.boxes.id is None:
        continue
    for tid, cl in zip(r.boxes.id.int().tolist(), r.boxes.cls.int().tolist()):
        if tid not in IDS:
            continue
        label = model.names[cl]
        timeline[tid].append((i, label))
        if tid not in last_label:
            cv2.imwrite(os.path.join(OUT, f"id{tid}_frame{i:03d}_dau.jpg"), r.plot())
        elif label != last_label[tid]:
            cv2.imwrite(os.path.join(OUT, f"id{tid}_frame{i:03d}_doi_{label}.jpg"), r.plot())
        elif tid == 46 and i in EXTRA:
            cv2.imwrite(os.path.join(OUT, f"id{tid}_frame{i:03d}_them.jpg"), r.plot())
        last_label[tid] = label

for tid in IDS:
    print(f"\nID {tid}:")
    runs = []
    for i, lb in timeline[tid]:
        if runs and runs[-1][0] == lb and i - runs[-1][2] <= 1:
            runs[-1][2] = i
        else:
            runs.append([lb, i, i])
    for lb, a, b in runs:
        print(f"  frame {a}-{b}: {lb}")
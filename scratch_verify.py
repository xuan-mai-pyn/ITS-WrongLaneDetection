import os
import cv2
from ultralytics import YOLO

VIDEO = r"data\samples\Video02.mp4"
WEIGHTS = r"models\weights\yolo11n.pt"
FRAMES = {0, 11, 23, 53, 84, 110, 145}
OUT = "scratch_out"
os.makedirs(OUT, exist_ok=True)

CONFIGS = {
    "A": dict(conf=0.35),
    "B": dict(conf=0.35, agnostic_nms=True),
}

counts = {name: {} for name in CONFIGS}

for name, params in CONFIGS.items():
    model = YOLO(WEIGHTS)
    for i, r in enumerate(model.track(source=VIDEO, stream=True, persist=True,
            tracker="bytetrack.yaml", classes=[2, 3, 5, 7], verbose=False, **params)):
        if i in FRAMES:
            counts[name][i] = len(r.boxes)
            cv2.imwrite(os.path.join(OUT, f"{name}_frame{i:03d}.jpg"), r.plot())

print("Frame | A (hiện tại) | B (agnostic_nms)")
for i in sorted(FRAMES):
    print(f"{i:5d} | {counts['A'].get(i, 0):12d} | {counts['B'].get(i, 0):16d}")
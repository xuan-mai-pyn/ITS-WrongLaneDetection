from collections import defaultdict
from ultralytics import YOLO

VIDEO = r"data\samples\Video02.mp4"
WEIGHTS = r"models\weights\yolo11n.pt"

CONFIGS = {
    "A. Hiện tại (conf=0.35)": dict(conf=0.35),
    "B. conf=0.35 + agnostic_nms": dict(conf=0.35, agnostic_nms=True),
    "C. conf=0.25 + agnostic_nms": dict(conf=0.25, agnostic_nms=True),
}


def run(name, params):
    model = YOLO(WEIGHTS)  # tạo model mới để tracker không giữ trạng thái cũ
    frames = defaultdict(int)
    labels = defaultdict(lambda: defaultdict(int))
    for r in model.track(source=VIDEO, stream=True, persist=True,
                         tracker="bytetrack.yaml", classes=[2, 3, 5, 7],
                         verbose=False, **params):
        if r.boxes.id is None:
            continue
        for tid, cl in zip(r.boxes.id.int().tolist(), r.boxes.cls.int().tolist()):
            frames[tid] += 1
            labels[tid][model.names[cl]] += 1

    short = sum(1 for t in frames if frames[t] < 15)
    flip = sum(1 for t in labels if len(labels[t]) > 1)
    heavy = 0  # ID có nhãn thiểu số chiếm hơn 20% số khung hình
    for t in labels:
        counts = list(labels[t].values())
        if len(counts) > 1 and 1 - max(counts) / sum(counts) > 0.2:
            heavy += 1
    print(f"{name}: tổng ID={len(frames)}, ID<15 frame={short}, "
          f"ID đổi nhãn={flip}, ID đổi nhãn nặng={heavy}")


for name, params in CONFIGS.items():
    run(name, params)
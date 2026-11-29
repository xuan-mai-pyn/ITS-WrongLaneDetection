import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from ultralytics import YOLO

from backend.core.lane_detector import LaneDetector

VIDEO = r"data\samples\Video02.mp4"
WEIGHTS = r"models\weights\yolo11n.pt"
LANES = Path(r"configs\lanes_selected.json")
CONFIGS = {
    "A. Hiện tại": dict(conf=0.35),
    "B. + agnostic_nms": dict(conf=0.35, agnostic_nms=True),
}

detector = LaneDetector.from_json(LANES)
payload = json.loads(LANES.read_text(encoding="utf-8"))


def find_points(item):
    for val in item.values():
        if (isinstance(val, list) and val and isinstance(val[0], (list, tuple))
                and len(val[0]) == 2):
            return val
    return None


pts = [p for it in payload["lanes"] for p in (find_points(it) or [])]
y_top = min(p[1] for p in pts)
y_bottom = max(p[1] for p in pts)
print(f"Vùng làn trải từ y={y_top} đến y={y_bottom} (ảnh cao 1080)")


def analyse(name, params):
    model = YOLO(WEIGHTS)
    seqs = defaultdict(list)   # track_id -> danh sách làn theo từng lần quan sát
    where = Counter()
    for r in model.track(source=VIDEO, stream=True, persist=True,
                         tracker="bytetrack.yaml", classes=[2, 3, 5, 7],
                         verbose=False, **params):
        if r.boxes.id is None:
            continue
        for tid, (x1, y1, x2, y2) in zip(r.boxes.id.int().tolist(),
                                         r.boxes.xyxy.tolist()):
            lane = detector.lane_at(((x1 + x2) / 2, y2))
            seqs[tid].append(lane)
            if lane is None:
                if y2 < y_top:
                    where["phía trên vùng làn (xa camera)"] += 1
                elif y2 > y_bottom:
                    where["phía dưới vùng làn (sát camera)"] += 1
                else:
                    where["cùng độ cao với vùng làn nhưng ngoài đa giác"] += 1

    total = sum(len(s) for s in seqs.values())
    none = sum(1 for s in seqs.values() for ln in s if ln is None)
    print(f"\n=== {name} ===")
    print(f"Tổng ID: {len(seqs)}, lượt quan sát: {total}, "
          f"None: {none} ({100 * none / total:.1f}%)")
    for k, v in where.most_common():
        print(f"   None {k}: {v}")

    never = sum(1 for s in seqs.values() if all(ln is None for ln in s))
    print(f"ID không bao giờ vào làn nào: {never}")

    best_runs, gaps, tracks_with_gap = [], [], 0
    for seq in seqs.values():
        cur = best = 0
        for ln in seq:
            if ln is None:
                cur = 0
            else:
                cur += 1
                best = max(best, cur)
        if best > 0:
            best_runs.append(best)
        idx = [i for i, ln in enumerate(seq) if ln is not None]
        g = [b - a - 1 for a, b in zip(idx, idx[1:]) if b - a > 1]
        gaps += g
        tracks_with_gap += bool(g)

    ok8 = sum(1 for x in best_runs if x >= 8)
    print(f"ID từng vào làn: {len(best_runs)}; "
          f"có ít nhất 8 quan sát liên tiếp trong làn: {ok8}")
    print(f"Đoạn liên tiếp trong làn dài nhất: trung vị {np.median(best_runs):.0f}, "
          f"nhỏ nhất {min(best_runs)}, lớn nhất {max(best_runs)}")
    print(f"Khoảng None xen giữa hai quan sát có làn: {len(gaps)} "
          f"(ở {tracks_with_gap} ID); độ dài thường gặp: {Counter(gaps).most_common(5)}")


for name, params in CONFIGS.items():
    analyse(name, params)
"""Thống kê độ ổn định ID của YOLO + ByteTrack trên một video mẫu.

Đặt file này ở thư mục gốc dự án (E:\\ITS-WrongLaneDetection) rồi chạy:
    python scratch_ids.py
Lưu kết quả ra file:
    python scratch_ids.py | Out-File -Encoding utf8 ket_qua_id.txt
"""
import statistics
from collections import defaultdict

from ultralytics import YOLO

# ====== CẤU HÌNH (giữ giống cấu hình hệ thống) ======
VIDEO = "data/samples/Video01.mp4"  # đổi thành Video02.mp4 nếu cần
WEIGHTS = "models/weights/yolo11n.pt"
CONF = 0.35
VEHICLE_CLASS_IDS = [2, 3, 5, 7]  # car, motorcycle, bus, truck
SHORT_LIMIT = 15  # ID sống ít hơn số khung này bị coi là "ngắn"
FLICKER_MISSED = 10  # bỏ lỡ từ số khung này trở lên bị coi là "chập chờn"

# ====== CHẠY TRACKING VÀ THU THẬP DỮ LIỆU ======
model = YOLO(WEIGHTS)
frames = defaultdict(int)  # ID -> số khung được phát hiện
first = {}  # ID -> khung xuất hiện đầu tiên
last = {}  # ID -> khung xuất hiện cuối cùng
classes = defaultdict(set)  # ID -> tập nhãn loại xe đã gán

total_frames = 0
results = model.track(
    source=VIDEO,
    stream=True,
    persist=True,
    tracker="bytetrack.yaml",
    conf=CONF,
    classes=VEHICLE_CLASS_IDS,
    verbose=False,
)
for idx, r in enumerate(results):
    total_frames = idx + 1
    boxes = r.boxes
    if boxes is None or boxes.id is None:
        continue
    ids = boxes.id.int().cpu().tolist()
    cls = boxes.cls.int().cpu().tolist()
    for tid, c in zip(ids, cls):
        frames[tid] += 1
        first.setdefault(tid, idx)
        last[tid] = idx
        classes[tid].add(model.names[c])

if not frames:
    raise SystemExit("Không có ID nào được theo dõi. Kiểm tra lại VIDEO / WEIGHTS.")

# ====== THỐNG KÊ ======
n = len(frames)
lens = list(frames.values())
short = [t for t in sorted(frames) if frames[t] < SHORT_LIMIT]
tiny = [t for t in sorted(frames) if frames[t] <= 2]
flip = [t for t in sorted(classes) if len(classes[t]) > 1]
# Số khung bị bỏ lỡ trong khoảng sống của ID (dấu hiệu phát hiện chập chờn)
missed = {t: (last[t] - first[t] + 1) - frames[t] for t in frames}
flicker = [t for t in sorted(frames) if missed[t] >= FLICKER_MISSED]

print(f"Video: {VIDEO} | Tổng số khung: {total_frames}")
print(f"Cấu hình: weights={WEIGHTS}, conf={CONF}, tracker=bytetrack.yaml")

print("\n===== THỐNG KÊ TỔNG HỢP =====")
print(f"Tổng số ID: {n} | ID lớn nhất: {max(frames)}")
print(f"Độ dài sống TB: {statistics.mean(lens):.1f} khung | trung vị: {statistics.median(lens)}")
print(f"ID sống < {SHORT_LIMIT} khung: {len(short)} ({len(short) / n:.0%})")
print(f"ID sống <= 2 khung: {len(tiny)} ({len(tiny) / n:.0%})")
print(f"ID bị đổi loại xe: {len(flip)} ({len(flip) / n:.0%})")
print(f"ID phát hiện chập chờn (bỏ lỡ >= {FLICKER_MISSED} khung): {flicker}")

print(f"\nID sống ngắn (<{SHORT_LIMIT} khung hình), nghi ngờ đổi ID hoặc nhiễu:")
for tid in short:
    print(f"  ID {tid}: frame {first[tid]}-{last[tid]} ({frames[tid]} frame)")

print("\nID bị đổi loại xe:")
for tid in flip:
    print(f"  ID {tid}: {sorted(classes[tid])}")

print("\nID chập chờn (khoảng sống vs số khung thực sự phát hiện):")
for tid in flicker:
    print(
        f"  ID {tid}: frame {first[tid]}-{last[tid]}, "
        f"phát hiện {frames[tid]} khung, bỏ lỡ {missed[tid]} khung"
    )
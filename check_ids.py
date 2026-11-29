"""
Kiểm tra khả năng duy trì ID của ByteTrack trên một video (mục 6 của task 12).

Chạy từ thư mục gốc dự án:

    python check_ids.py --video data/samples/Video01.mp4

In ra, với mỗi ID: khung hình đầu, khung hình cuối và số khung hình xuất hiện.
ID chỉ tồn tại rất ngắn (vài khung hình) có thể là dấu hiệu track bị đứt/đổi ID,
nhưng cần xem lại hình ảnh để kết luận; số liệu này không thay thế việc quan sát.
"""

import argparse
from pathlib import Path

import cv2

from backend.core.detector import YOLODetector


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", required=True)
    parser.add_argument("--weights", default="models/weights/yolo11n.pt")
    args = parser.parse_args()

    capture = cv2.VideoCapture(args.video)
    if not capture.isOpened():
        raise SystemExit(f"Không mở được video: {args.video}")
    detector = YOLODetector(Path(args.weights))

    seen: dict[int, list[int]] = {}
    frame_count = 0
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        for vehicle in detector.track(frame):
            if vehicle.track_id is not None:
                seen.setdefault(vehicle.track_id, []).append(frame_count)
        frame_count += 1
    capture.release()

    print(f"Số khung hình đã xử lý: {frame_count}")
    print(f"Số ID khác nhau: {len(seen)}")
    print("ID | khung đầu | khung cuối | số khung xuất hiện")
    for track_id, frames in sorted(seen.items()):
        print(f"{track_id:>3} | {frames[0]:>9} | {frames[-1]:>10} | {len(frames):>18}")
    short = [t for t, f in seen.items() if len(f) < 5]
    print(f"ID xuất hiện dưới 5 khung hình: {len(short)} {sorted(short)}")


if __name__ == "__main__":
    main()

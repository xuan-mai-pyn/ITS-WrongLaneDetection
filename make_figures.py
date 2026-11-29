"""
Tạo ảnh minh họa cho tiểu luận mục 4.1.2: phát hiện phương tiện và gán ID.

Chạy từ thư mục gốc dự án (cần có file trọng số trong models/weights/):

    python make_figures.py --video data/input/ten_video.mp4

Kết quả lưu trong thư mục figures/:
    - hinh_phat_hien.jpg : khung hình có khung bao + nhãn lớp + độ tin cậy (chưa có ID)
    - hinh_gan_id.jpg    : khung hình có khung bao + nhãn dạng 'ID 12 | car 0.92' (ByteTrack)

Script dùng đúng lớp YOLODetector của dự án nên cấu hình (độ tin cậy 0.35, bốn lớp
xe, ByteTrack) trùng với hệ thống thật.
"""

import argparse
from pathlib import Path

import cv2

from backend.core.detector import YOLODetector


def draw(frame, vehicles, show_id: bool):
    """Vẽ khung bao và nhãn giống cách VideoProcessor của hệ thống vẽ."""
    out = frame.copy()
    color = (0, 180, 0)  # xanh lá, trùng màu xe hợp lệ trong VideoProcessor
    for v in vehicles:
        x1, y1, x2, y2 = (int(value) for value in v.box)
        label = f"{v.label} {v.confidence:.2f}"
        if show_id and v.track_id is not None:
            label = f"ID {v.track_id} | {label}"
        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        cv2.putText(out, label, (x1, max(y1 - 8, 15)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", required=True, help="Đường dẫn video đầu vào")
    parser.add_argument("--weights", default="models/weights/yolo11n.pt")
    parser.add_argument("--start", type=int, default=0, help="Khung hình bắt đầu")
    parser.add_argument("--frames", type=int, default=90,
                        help="Số khung hình chạy tracking trước khi lưu ảnh gán ID")
    parser.add_argument("--out", default="figures")
    args = parser.parse_args()

    capture = cv2.VideoCapture(args.video)
    if not capture.isOpened():
        raise SystemExit(f"Không mở được video: {args.video}")
    capture.set(cv2.CAP_PROP_POS_FRAMES, args.start)

    detector = YOLODetector(Path(args.weights))
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    detect_saved = False
    last_frame = last_vehicles = None
    for index in range(args.frames):
        ok, frame = capture.read()
        if not ok:
            break
        if not detect_saved:
            # Ảnh 1: chỉ phát hiện, ảnh lấy từ khung hình đầu tiên.
            cv2.imwrite(str(out_dir / "hinh_phat_hien.jpg"),
                        draw(frame, detector.detect(frame), show_id=False))
            detect_saved = True
        # Ảnh 2: chạy tracking liên tục để ID ổn định rồi lấy khung hình cuối.
        last_vehicles = detector.track(frame)
        last_frame = frame
    capture.release()

    if last_frame is None:
        raise SystemExit("Video không có khung hình để xử lý.")
    cv2.imwrite(str(out_dir / "hinh_gan_id.jpg"), draw(last_frame, last_vehicles, show_id=True))
    ids = sorted({v.track_id for v in last_vehicles if v.track_id is not None})
    print(f"Đã lưu ảnh vào {out_dir}/. Số xe có ID ở khung cuối: {len(ids)} {ids}")


if __name__ == "__main__":
    main()

# Mô hình sử dụng trong hệ thống

Thư mục này mô tả các mô hình dùng để nhận diện phương tiện đi sai làn đường.

## 1. Mô hình phát hiện phương tiện (YOLO)

| Thông tin | Giá trị |
|-----------|---------|
| Họ mô hình | YOLO (Ultralytics) |
| Phiên bản | YOLO11n |
| File trọng số | `yolo11n.pt` |
| Vị trí file | `models/weights/` (thư mục gốc dự án) |
| Thiết bị chạy | CPU (không bắt buộc GPU) |
| Mã nguồn sử dụng | `backend/core/detector.py` (lớp `YOLODetector`) |

Các loại phương tiện được giữ lại: ô tô (`car`), xe máy (`motorcycle`), xe buýt (`bus`), xe tải (`truck`).
Các lớp khác bị bỏ qua. Mỗi phát hiện gồm bounding box, loại xe và confidence score.

## 2. Theo dõi phương tiện (ByteTrack)

| Thông tin | Giá trị |
|-----------|---------|
| Thuật toán | ByteTrack |
| Mã nguồn | `backend/core/tracker.py` |
| Vai trò | Gán và duy trì `track_id` cho mỗi xe qua các khung hình |

ByteTrack nhận kết quả phát hiện của YOLO ở từng khung hình và trả về cùng bounding box
kèm `track_id`. ID này là khóa để `WrongLaneDetector` theo dõi lịch sử làn của từng xe.

## 3. Cách chuẩn bị trọng số

1. File trọng số YOLO11n được đặt tại `models/weights/yolo11n.pt`.
2. Có thể đặt `ITS_MODEL_PATH` trong `.env` để dùng file trọng số ở vị trí khác.
3. Chạy `python scripts\run_single_video.py` để kiểm tra mô hình trên video cấu hình sẵn.

Nếu file trọng số bị thiếu, script sẽ báo lỗi thay vì hiển thị kết quả giả.

## 4. Lưu ý

- Chạy trên CPU nên tốc độ xử lý phụ thuộc cấu hình máy và độ phân giải video.
- Mô hình chỉ phát hiện và theo dõi xe. Việc xác định sai làn do `core/wrong_lane_detector.py`
  xử lý bằng quy tắc, không dùng mô hình học máy riêng (xem `docs/algorithms.md`).

# Hệ thống nhận diện phương tiện đi sai làn đường

Đồ án xây dựng hệ thống phân tích video giao thông: phát hiện và theo dõi một số
loại phương tiện, gán phương tiện vào các vùng làn đường được cấu hình thủ công,
rồi ghi nhận một số hành vi vi phạm theo quy tắc. Backend cung cấp REST API và
phục vụ luôn giao diện web.

> Đây là hệ thống phân tích video theo cấu hình camera, chưa phải hệ thống xử
> phạt tự động hay hệ thống đã được đánh giá độ chính xác trong môi trường thực
> tế. Kết quả phụ thuộc vào model, chất lượng video và cấu hình làn phù hợp.

## 1. Giới thiệu

- **Tên đề tài:** XÂY DỰNG HỆ THỐNG NHẬN DIỆN PHƯƠNG TIỆN ĐI SAI LÀN ĐƯỜNG.
- **Mục đích:** dùng Computer Vision để phân tích video camera giao thông, định
  danh phương tiện qua các frame và kiểm tra một số quy tắc làn đường.
- **Bài toán:** nhận diện phương tiện, theo dõi ID, xác định vùng làn chứa điểm
  tiếp xúc mặt đường của phương tiện và xác nhận vi phạm khi quy tắc cấu hình
  được duy trì đủ số frame.
- **Phạm vi hiện có:** video tải lên, xử lý nền theo từng frame, video kết quả,
  bản ghi vi phạm, lưu trữ SQLite, thống kê và các trang web dashboard/nhận
  diện/lịch sử/thống kê.

Hệ thống hiện giữ các lớp COCO tương ứng `car`, `motorcycle`, `bus`, `truck`.
Không có module nhận diện biển số xe (ANPR/LPR), không tự phát hiện vạch làn và
không xử lý luồng camera trực tiếp.

## 2. Tính năng đã triển khai

- Tải video `.mp4`, `.avi`, `.mov`, `.mkv` lên; kiểm tra phần mở rộng, file rỗng
  và giới hạn dung lượng; lưu video bằng tên UUID.
- Phát hiện các lớp phương tiện được chọn bằng Ultralytics YOLO.
- Theo dõi ID phương tiện bằng ByteTrack thông qua API `model.track()` của
  Ultralytics.
- Xác định làn bằng polygon cấu hình theo tọa độ pixel và điểm bottom-center
  của bounding box.
- Kiểm tra hai loại quy tắc: chuyển làn bị cấm và phương tiện không thuộc loại
  được phép trong một làn; yêu cầu xác nhận nhiều frame.
- Ghi video MP4 có bounding box, nhãn, ID và thông tin làn; lưu ảnh JPEG minh
  chứng khi phát hiện vi phạm.
- Ghi metadata video, trạng thái/tiến trình tác vụ, kết quả và vi phạm trong
  SQLite.
- Cung cấp trang web để tải video, theo dõi tiến độ, xem video đầu ra, xem lịch
  sử và các số liệu tổng hợp.
- Cung cấp health check và tài liệu API tương tác qua Swagger UI.

Tác vụ nhận diện chạy bằng `BackgroundTasks` của FastAPI trong tiến trình
backend; đây không phải hàng đợi công việc độc lập hoặc bền vững qua lần khởi
động lại server.

## 3. Công nghệ sử dụng

| Công nghệ | Vai trò |
|---|---|
| Python 3.10+ | Backend, xử lý video và logic nghiệp vụ |
| FastAPI, Pydantic | REST API, kiểm tra dữ liệu request/response |
| Uvicorn | ASGI server |
| Ultralytics YOLO | Phát hiện phương tiện; tích hợp gọi ByteTrack |
| ByteTrack | Theo dõi phương tiện và duy trì `track_id` |
| OpenCV (`opencv-python-headless`) | Đọc/ghi video, thao tác và vẽ lên frame |
| NumPy | Biểu diễn polygon và dữ liệu ảnh |
| SQLite (`sqlite3`) | Lưu video, tác vụ, vi phạm và số liệu |
| HTML, CSS, JavaScript thuần | Giao diện web và gọi API bằng Fetch |
| pytest, unittest, HTTPX | Hạ tầng kiểm thử; các test hiện tại viết bằng `unittest` và FastAPI `TestClient` |

Không có dependency SORT riêng: code gọi ByteTrack qua Ultralytics. Giao diện
không dùng framework JavaScript hoặc thư viện biểu đồ bên ngoài.

## 4. Kiến trúc hệ thống

```mermaid
flowchart LR
    U[Người dùng] --> FE[Frontend HTML/CSS/JavaScript]
    FE -->|HTTP REST, multipart, polling| API[FastAPI routes]
    API --> VS[VideoService / DetectionService / StatisticsService]
    VS --> DB[(SQLite Repository)]
    VS --> VP[VideoProcessor]
    VP --> YOLO[YOLO detector]
    YOLO --> BT[ByteTrack qua Ultralytics]
    BT --> LD[LaneDetector: polygon lookup]
    LD --> WLD[WrongLaneDetector và LaneRestrictionDetector]
    WLD --> AM[AlertManager]
    VP --> OUT[Video MP4 đã xử lý]
    AM --> IMG[Ảnh minh chứng JPEG]
    VP --> VS
    VS --> DB
    API --> FE
```

- **Frontend:** các trang tĩnh được FastAPI phục vụ cùng origin với API.
- **API routes:** nhận upload, tạo/truy vấn tác vụ, trả video kết quả, vi phạm,
  thống kê và trạng thái hệ thống.
- **Services:** kiểm tra/lưu upload, điều phối pipeline, ghi nhận trạng thái và
  tổng hợp thống kê.
- **VideoProcessor:** đọc video bằng OpenCV theo từng frame; nối detector,
  tracker, tra cứu làn, detector vi phạm và ghi video đầu ra.
- **YOLO / ByteTrack:** YOLO nhận diện lớp phương tiện; ByteTrack được kích hoạt
  qua `YOLO.track(..., tracker="bytetrack.yaml", persist=True)`.
- **Lane / wrong-lane detectors:** quy đổi điểm xe sang làn polygon, sau đó áp
  dụng các luật cấu hình; đây là kiểm tra theo quy tắc, không phải model phân
  loại hành vi.
- **SQLite Repository:** lưu metadata và kết quả. File video và ảnh minh chứng
  nằm trên filesystem, không nằm trong SQLite.

## 5. Luồng hoạt động

1. Người dùng chọn hoặc thả video tại trang **Nhận diện video**.
2. Frontend gửi `multipart/form-data` lên `POST /api/videos/upload`. Backend
   lưu tệp trong `storage/uploads/` và trả metadata cùng `video_id`.
3. Frontend gửi `POST /api/detection/start` với `video_id`. Backend tạo task ở
   trạng thái `queued`, sau đó đưa việc xử lý vào `BackgroundTasks` và trả
   HTTP `202`.
4. `DetectionService` khởi tạo model YOLO, đọc cấu hình làn và gọi
   `VideoProcessor`. OpenCV đọc từng frame; YOLO phát hiện phương tiện và
   ByteTrack gán ID.
5. Với mỗi phương tiện có ID, hệ thống lấy điểm bottom-center của bounding box,
   tra polygon làn, rồi áp dụng quy tắc chuyển làn cấm và loại phương tiện được
   phép. Vi phạm được xác nhận theo `ITS_VIOLATION_CONFIRM_FRAMES`.
6. `VideoProcessor` vẽ kết quả và ghi video vào `storage/processed/`.
   `AlertManager` cố gắng ghi frame minh chứng vào `storage/evidence/`.
   `DetectionService` cập nhật tiến độ, kết quả và bản ghi vi phạm trong SQLite.
7. Frontend polling endpoint trạng thái mỗi khoảng 1,2 giây; khi hoàn tất, hiển
   thị tóm tắt và phát video kết quả. Dashboard, lịch sử và thống kê đọc dữ liệu
   đã lưu qua API.

Nếu file weights hoặc file lane config được tham chiếu không tồn tại, task có
thể thất bại với lỗi được lưu trong trạng thái tác vụ. Nếu file cấu hình hợp lệ
nhưng không có quy tắc đánh giá làn, kết quả có thể ở phạm vi
`detection_only`.

## 6. Cấu trúc thư mục

```text
ITS-WrongLaneDetection/
├── backend/
│   ├── api/routes/       # Các endpoint health, video, detection, violations, statistics
│   ├── core/             # YOLO, tracking, lane, luật vi phạm, video processor, evidence
│   ├── database/         # Kết nối SQLite và Repository
│   ├── models/           # Domain models: Lane, Vehicle, Violation
│   ├── schemas/          # Pydantic request/response
│   ├── services/         # Xử lý video, điều phối nhận diện, thống kê
│   ├── utils/            # Tiện ích file và tọa độ ảnh
│   ├── config.py         # Settings, biến môi trường và đường dẫn mặc định
│   └── main.py           # Tạo FastAPI app, đăng ký routes và phục vụ frontend
├── configs/
│   ├── lanes.json
│   ├── lanes_selected.json
│   └── single_video_lanes.json
├── data/
│   ├── input/            # Video đầu vào có trong workspace hiện tại
│   ├── samples/          # Video mẫu có trong workspace hiện tại
│   └── datasets/
├── docs/                 # Tài liệu thuật toán, API, kiến trúc, phát triển
├── frontend/
│   ├── pages/            # dashboard, detection, history, statistics
│   └── assets/
│       ├── css/          # CSS dùng chung và CSS theo trang
│       ├── js/           # API client và logic theo trang
│       └── images/
├── models/weights/       # Vị trí weights YOLO
├── scripts/
│   ├── run_backend.py    # Chạy Uvicorn theo Settings
│   └── setup_database.py # Khởi tạo thư mục và schema SQLite
├── storage/
│   ├── uploads/          # Video tải lên
│   ├── processed/        # Video kết quả
│   ├── evidence/         # Ảnh minh chứng
│   └── lane_inspection/  # Ảnh kiểm tra/cấu hình làn có sẵn trong workspace
├── tests/                # Test API, detector, tracker và luật làn
├── .env.example          # Mẫu cấu hình; không chứa bí mật
├── requirements.txt
└── select_lanes.py       # Tiện ích chọn polygon bằng giao diện OpenCV
```

Trong workspace được kiểm tra có các file weights `yolo11n.pt`, `yolov8n.pt`,
video mẫu, database SQLite và một số file runtime. Tuy nhiên `.gitignore` loại
trừ weights, video trong `data/input/` và `data/samples/`, database và phần lớn
storage runtime; do đó không thể giả định các tệp này sẽ có sẵn sau khi clone.
Model mặc định được code chọn là `models/weights/yolo11n.pt`.

## 7. Yêu cầu môi trường

- Python **3.10 trở lên**. Cần Python 3.10+ do source sử dụng cú pháp type
  annotation `|`.
- Cài các package trong `requirements.txt`; cần có PyTorch/Ultralytics tương
  thích với môi trường máy để chạy YOLO.
- Cần dung lượng đĩa cho weights, video tải lên/kết quả, ảnh minh chứng và
  database. Upload mặc định giới hạn **500 MiB** mỗi video.
- Repository không định nghĩa cấu hình phần cứng tối thiểu hoặc benchmark.
  Code không khóa thiết bị chạy; hiệu năng và GPU phụ thuộc vào bộ PyTorch/
  Ultralytics được cài và phần cứng.
- Cần file weights Ultralytics `.pt` có các lớp COCO được code lọc.
- Cần cấu hình polygon theo camera/video nếu muốn kết quả gán làn có ý nghĩa.

## 8. Cài đặt

### 8.1. Clone và cài dependencies

```powershell
git clone https://github.com/xuan-mai-pyn/ITS-WrongLaneDetection.git
Set-Location ITS-WrongLaneDetection

py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Trên macOS/Linux, lệnh kích hoạt môi trường ảo là:

```bash
source .venv/bin/activate
```

### 8.2. Tạo cấu hình môi trường

Tạo `.env` từ file mẫu:

```powershell
Copy-Item .env.example .env
```

Các biến được `Settings` hỗ trợ:

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `ITS_HOST` | `127.0.0.1` | Địa chỉ bind của server |
| `ITS_PORT` | `8000` | Cổng backend |
| `ITS_DATABASE_PATH` | `storage/its_wrong_lane.db` | Đường dẫn SQLite |
| `ITS_UPLOAD_DIR` | `storage/uploads` | Thư mục video gốc |
| `ITS_PROCESSED_DIR` | `storage/processed` | Thư mục video đầu ra |
| `ITS_EVIDENCE_DIR` | `storage/evidence` | Thư mục ảnh minh chứng |
| `ITS_MODEL_PATH` | `models/weights/yolo11n.pt` | File weights YOLO |
| `ITS_LANE_CONFIG` | `configs/single_video_lanes.json` | File JSON cấu hình làn |
| `ITS_MAX_UPLOAD_BYTES` | `524288000` | Giới hạn upload theo byte |
| `ITS_VIOLATION_CONFIRM_FRAMES` | `8` | Số frame để xác nhận vi phạm |
| `ITS_LOG_LEVEL` | `INFO` | Mức logging; khai báo trong code, không có trong `.env.example` |

Đường dẫn tương đối được tính từ thư mục gốc dự án; đường dẫn tuyệt đối cũng
được chấp nhận. Đảm bảo file cấu hình được chọn tồn tại: file lane config bị
thiếu hoặc JSON không hợp lệ sẽ làm tác vụ xử lý báo lỗi.

### 8.3. Chuẩn bị model và database

Đặt weights tương thích tại `models/weights/yolo11n.pt`, hoặc cập nhật
`ITS_MODEL_PATH` trong `.env`. Code không tải weights tự động. Dù workspace
hiện tại có hai file weights, `.gitignore` loại trừ chúng khỏi Git; hãy kiểm tra
và tự chuẩn bị file weights trong bản clone của bạn.

Khởi tạo database và các thư mục lưu trữ:

```powershell
python scripts\setup_database.py
```

Bước này có thể bỏ qua khi chạy ứng dụng lần đầu: app cũng khởi tạo các thư mục
và schema SQLite khi được tạo. Dữ liệu camera cụ thể phải được cấu hình trong
file JSON làn đường.

## 9. Chạy chương trình

Từ thư mục gốc, với virtual environment đã kích hoạt:

```powershell
python scripts\run_backend.py
```

Script đọc `ITS_HOST` và `ITS_PORT`; mặc định server chạy tại
`http://127.0.0.1:8000`.

| Thành phần | URL |
|---|---|
| Dashboard | <http://127.0.0.1:8000/> hoặc `/dashboard` |
| Nhận diện video | <http://127.0.0.1:8000/detection> |
| Lịch sử | <http://127.0.0.1:8000/history> |
| Thống kê | <http://127.0.0.1:8000/statistics> |
| Swagger UI | <http://127.0.0.1:8000/docs> |
| ReDoc | <http://127.0.0.1:8000/redoc> |
| Health check | <http://127.0.0.1:8000/api/health> |

Frontend được phục vụ bởi FastAPI; không cần chạy frontend server riêng hoặc
mở HTML bằng `file://`.

## 10. API

Swagger UI tại `/docs` là tài liệu tương tác sinh từ FastAPI. Các endpoint chính:

| Method | Endpoint | Chức năng | Request | Response chính |
|---|---|---|---|---|
| `GET` | `/api/health` | Kiểm tra API, database và mức sẵn sàng của model/lane config | Không có | `status`, `database`, `model_ready`, `lane_config_ready`, `warnings` |
| `POST` | `/api/videos/upload` | Upload video | `multipart/form-data`, field `file` | `VideoRead` (HTTP 201) |
| `GET` | `/api/videos` | Danh sách video mới nhất trước | Không có | `VideoRead[]` |
| `GET` | `/api/videos/{video_id}` | Metadata một video | Path `video_id` | `VideoRead`, hoặc HTTP 404 |
| `POST` | `/api/detection/start` | Tạo task nhận diện | JSON `{"video_id":"..."}` | `DetectionTaskRead` (HTTP 202) |
| `GET` | `/api/detection/{task_id}/status` | Đọc trạng thái và tiến độ task | Path `task_id` | `DetectionTaskRead` |
| `GET` | `/api/detection/{task_id}/result` | Đọc task/result | Path `task_id` | `DetectionTaskRead`; HTTP 409 nếu task chưa hoàn tất; task `failed` cũng trả về |
| `GET` | `/api/detection/{task_id}/video` | Tải/phát video đã xử lý | Path `task_id` | File `video/mp4`, hoặc HTTP 404 nếu chưa có |
| `GET` | `/api/violations?limit=100` | Danh sách vi phạm gần nhất | `limit` tùy chọn, từ 1 đến 500 | `ViolationRead[]` |
| `GET` | `/api/statistics` | Thống kê từ các bản ghi SQLite | Không có | Tổng video/xe/vi phạm, loại xe, `detection_rate` |

Task có trạng thái `queued`, `running`, `completed` hoặc `failed`. Kết quả hoàn
thành gồm số frame, số phương tiện theo dõi, đếm theo loại, vi phạm, thời gian
xử lý, `analysis_scope`, cảnh báo và danh sách trạng thái phương tiện.

`detection_rate` là tỷ lệ **video đã xử lý có ít nhất một vi phạm** trên tổng
số video đã xử lý (làm tròn 4 chữ số), không phải accuracy/độ chính xác của mô
hình. Ảnh minh chứng được lưu bằng đường dẫn trong bản ghi vi phạm; hiện không
có endpoint riêng để truy xuất ảnh đó.

## 11. Cấu hình làn đường và luật vi phạm

Lane được mô tả bằng polygon tĩnh trong hệ tọa độ pixel của video nguồn. Mỗi
polygon cần tối thiểu ba đỉnh; điểm được kiểm tra bằng thuật toán point-in-
polygon (ray casting). Điểm kiểm tra của xe là **bottom-center** của bounding
box: `((x1 + x2) / 2, y2)`. Nếu polygon chồng lấn, `LaneDetector` chọn làn đầu
tiên trong danh sách chứa điểm.

Ví dụ cấu trúc JSON:

```json
{
  "lanes": [
    {
      "id": "lane_car",
      "name": "Làn ô tô",
      "polygon": [[10, 100], [200, 100], [250, 400], [5, 400]],
      "allowed_vehicle_types": ["car", "bus", "truck"]
    },
    {
      "id": "lane_motorcycle",
      "polygon": [[205, 100], [300, 100], [350, 400], [255, 400]],
      "allowed_vehicle_types": ["motorcycle"]
    }
  ],
  "forbidden_transitions": [["lane_car", "lane_motorcycle"]]
}
```

Thay tọa độ minh họa bằng tọa độ phù hợp với từng video/camera. Các trường:

- `id` (hoặc `lane_id`): mã làn; `name` tùy chọn và mặc định bằng mã làn.
- `polygon`: danh sách các cặp `[x, y]`, đơn vị pixel; các đỉnh phải đi quanh
  biên vùng làn.
- `allowed_vehicle_types`: các nhãn xe được phép, ví dụ `car`, `motorcycle`,
  `bus`, `truck`. Bỏ trường hoặc đặt `null` nếu không áp dụng luật hạn chế loại
  xe cho làn đó.
- `forbidden_transitions`: cặp có thứ tự `[làn_nguồn, làn_đích]`; chỉ chiều
  được khai báo mới bị cấm.

Hai detector áp dụng độc lập:

1. **Forbidden transition:** xe chuyển từ làn nguồn sang làn đích trong danh
   sách cấm và duy trì ở làn đích đủ `confirm_frames`.
2. **Vehicle in wrong lane:** loại xe không nằm trong
   `allowed_vehicle_types` của lane và hiện diện đủ `confirm_frames`.

`ITS_VIOLATION_CONFIRM_FRAMES` mặc định là `8`. Việc không xác định được lane
(`lane_id = None`) làm mất chuỗi xác nhận đang chờ. Mỗi tổ hợp vi phạm theo
track/rule chỉ được ghi nhận một lần trong task.

Cấu hình mặc định `configs/single_video_lanes.json` có polygon và luật loại
phương tiện theo làn, nhưng `forbidden_transitions` rỗng. Vì vậy cấu hình mặc
định có thể đánh giá loại xe đi vào làn, nhưng không khai báo chuyển làn cấm
theo cặp nguồn/đích. `configs/lanes.json` và `configs/lanes_selected.json` là
các cấu hình khác; cần chọn file phù hợp với cảnh quay.

`select_lanes.py` là tiện ích chọn polygon nhưng hiện yêu cầu file
`lane_reference.jpg` ở thư mục làm việc, file này không có trong cấu trúc đã
kiểm tra. Script còn mở cửa sổ OpenCV trong khi `requirements.txt` cài bản
headless; cần chuẩn bị ảnh tham chiếu và môi trường OpenCV có GUI để dùng tiện
ích như hiện viết.

## 12. Kiểm thử

Các test hiện có trong `tests/`:

- `test_api.py`: health, upload, validation, persistence, task/result/video,
  violations và statistics qua FastAPI `TestClient`.
- `test_detection.py`: adapter YOLO với model stub, lọc class và trường hợp
  thiếu weights.
- `test_tracking.py`: gán ID, lịch sử vị trí, bottom-center, reset và dọn track
  cũ.
- `test_wrong_lane.py`: polygon, đọc lane config, forbidden transitions,
  confirm frames và luật loại xe theo lane.

Chạy từ thư mục gốc:

```powershell
python -m unittest discover -s tests -v
```

Đã chạy bộ test trong môi trường hiện tại: **34 test passed**. Các test nhận
diện dùng model giả/stub; chưa có kiểm thử tích hợp tự động chạy YOLO thật trên
video và xác nhận chất lượng kết quả thực tế.

## 13. Hạn chế hiện tại

- Không nhận diện biển số, không định danh chủ phương tiện, không tự tìm vạch
  làn và không xử lý camera live.
- Polygon phải cấu hình thủ công cho phối cảnh/kích thước video cụ thể; tọa độ
  không khớp sẽ làm gán lane sai.
- Chỉ lọc bốn lớp phương tiện COCO nêu trên; khả năng phát hiện còn phụ thuộc
  model, góc camera, ánh sáng, độ phân giải và che khuất.
- Một số chuyển làn chỉ được phát hiện khi cặp lane được khai báo; cấu hình mặc
  định không có `forbidden_transitions`.
- Xác nhận theo số frame có thể báo trễ; ID tracker không ổn định có thể làm
  đứt lịch sử xác nhận. Trạng thái nội bộ của detector vi phạm không có cơ chế
  dọn theo track hết hạn.
- `BackgroundTasks` không phải worker/queue bền vững; không có cơ chế khôi phục
  hoặc tiếp tục task sau khi backend dừng đột ngột.
- Lịch sử API trả giới hạn tối đa 500 vi phạm, chưa có phân trang/filter server
  side; trang thống kê phân bổ loại xe chỉ tải 100 vi phạm mới nhất theo giới
  hạn mặc định của API, dù các tổng số chính được tính từ toàn bộ database.
  Ảnh evidence chỉ được lưu path, không có route phục vụ ảnh.
- Health endpoint hiện trả `status: "ok"` cố định; cần đọc riêng trường
  `database`, `model_ready`, `lane_config_ready` và `warnings` để đánh giá cấu
  hình, không nên dựa riêng vào `status`.
- Chưa có authentication/authorization; CORS được cấu hình cho mọi origin.
  Không nên đưa backend lên mạng công khai mà chưa bổ sung bảo vệ phù hợp.
- Có weights, video, database và runtime files trong workspace hiện tại nhưng
  nhiều loại dữ liệu này bị `.gitignore` loại trừ; clone mới có thể cần chuẩn
  bị lại.

## 14. Hướng phát triển

- Thêm công cụ cấu hình polygon theo frame/video đang chọn, kèm kiểm tra kích
  thước và xem trước overlay.
- Hoàn thiện bộ quy tắc theo hướng di chuyển, loại phương tiện và vùng camera;
  bổ sung kiểm thử tích hợp bằng video có nhãn tham chiếu.
- Đánh giá precision/recall, false positive/negative và hiệu năng trên nhiều
  điều kiện quay trước khi dùng làm công cụ giám sát thực tế.
- Thêm hàng đợi worker bền vững, hủy task, retry và dọn dữ liệu runtime có kiểm
  soát.
- Bổ sung phân trang, truy vấn lịch sử, endpoint ảnh minh chứng và quản lý/xóa
  video.
- Bổ sung xác thực, phân quyền, giới hạn CORS và chính sách lưu giữ dữ liệu.
- Chỉ nghiên cứu tích hợp nhận diện biển số nếu có yêu cầu, dữ liệu phù hợp và
  cơ sở pháp lý/quyền riêng tư rõ ràng; chức năng này hiện chưa tồn tại.

## Tài liệu liên quan

- [Thuật toán](docs/algorithms.md)
- [Kiến trúc](docs/architecture.md)
- [API](docs/api_documentation.md)
- [Hướng dẫn phát triển](docs/development_guide.md)
- [Mô hình](models/README.md)

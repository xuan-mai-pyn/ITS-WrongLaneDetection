from backend.core.wrong_lane_detector import WrongLaneDetector

FPS = 25
FORBIDDEN = {("lane_2", "lane_3")}


def seq(lane, n, tid=10):
    return [(tid, lane)] * n


def run(events, confirm=8):
    det = WrongLaneDetector(FORBIDDEN, confirm_frames=confirm)
    found = []
    for frame, (tid, lane) in enumerate(events, start=1):
        v = det.update(tid, lane, frame, frame / FPS)
        if v is not None:
            found.append((frame, v.source_lane, v.destination_lane))
    return found


# (tên, chuỗi sự kiện, số cảnh báo kỳ vọng hợp lý)
SCENARIOS = [
    ("1. Đi đúng làn", seq("lane_2", 20), 0),
    ("2. Chuyển sang làn cấm, giữ 8 khung",
     seq("lane_2", 8) + seq("lane_3", 12), 1),
    ("3. Chuyển sang làn cấm chỉ 7 khung rồi quay lại",
     seq("lane_2", 8) + seq("lane_3", 7) + seq("lane_2", 8), 0),
    ("4. Chuyển làn hợp lệ (cặp không bị cấm)",
     seq("lane_1", 8) + seq("lane_2", 12), 0),
    ("5. Chiều ngược lại lane_3 -> lane_2",
     seq("lane_3", 8) + seq("lane_2", 12), 0),
    ("6. Dao động sát ranh giới",
     [(10, "lane_2"), (10, "lane_3")] * 10, 0),
    ("7. Mất làn (None) 1 khung giữa chừng",
     seq("lane_2", 8) + seq("lane_3", 4) + [(10, None)] + seq("lane_3", 10), 1),
    ("8. Đổi ID giữa chừng (cùng một xe)",
     seq("lane_2", 8) + seq("lane_3", 4, 10) + seq("lane_3", 10, 11), 1),
    ("9. Không báo trùng",
     seq("lane_2", 8) + seq("lane_3", 40), 1),
    ("10. Tái phạm cùng cặp làn",
     seq("lane_2", 8) + seq("lane_3", 10) + seq("lane_2", 8) + seq("lane_3", 10), 2),
    ("11. Xe xuất hiện lần đầu đã ở lane_3",
     seq("lane_3", 30), 0),
]

for name, events, expected in SCENARIOS:
    found = run(events)
    status = "ĐÚNG" if len(found) == expected else "KHÁC KỲ VỌNG"
    print(f"{name}")
    print(f"    kỳ vọng {expected}, thực tế {len(found)} {found} -> {status}")
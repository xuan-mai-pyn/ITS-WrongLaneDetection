
from backend.core.wrong_lane_detector import WrongLaneDetector

detector = WrongLaneDetector(
    {("lane_2", "lane_3")},
    confirm_frames=8
)

print("Bat dau kiem tra chuyen lan...")

# Xe ID 10 di trong lane_2
for frame in range(1, 9):
    result = detector.update(10, "lane_2", frame, frame / 25)
    print("Frame", frame, ":", result)

# Xe ID 10 chuyen sang lane_3
for frame in range(9, 21):
    result = detector.update(10, "lane_3", frame, frame / 25)
    print("Frame", frame, ":", result)
    if result is not None:
        print("PHAT HIEN VI PHAM!")
        print(result)
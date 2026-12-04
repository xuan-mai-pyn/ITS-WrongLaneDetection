
import cv2
import json
import numpy as np

image = cv2.imread("lane_reference.jpg")

if image is None:
    raise FileNotFoundError("Khong tim thay lane_reference.jpg")

lanes = []
points = []

def click(event, x, y, flags, param):
    if event == cv2.EVENT_LBUTTONDOWN:
        points.append([x, y])
        print("Diem:", x, y)

cv2.namedWindow("Chon lan", cv2.WINDOW_NORMAL)
cv2.setMouseCallback("Chon lan", click)

while True:
    display = image.copy()

    for lane in lanes:
        polygon = np.array(lane["polygon"], np.int32)
        cv2.polylines(display, [polygon], True, (0, 255, 0), 3)

    for point in points:
        cv2.circle(display, tuple(point), 6, (0, 0, 255), -1)

    if len(points) > 1:
        cv2.polylines(
            display,
            [np.array(points, np.int32)],
            False,
            (0, 255, 255),
            2
        )

    cv2.imshow("Chon lan", display)
    key = cv2.waitKey(20) & 0xFF

    if key == ord("s") and len(points) >= 3:
        lane_id = "lane_" + str(len(lanes) + 1)
        lanes.append({
            "id": lane_id,
            "polygon": points.copy()
        })
        print("Da luu:", lane_id)
        points.clear()

    elif key == ord("u") and points:
        points.pop()

    elif key == ord("q"):
        break

cv2.destroyAllWindows()

if lanes:
    with open("configs/lanes_selected.json", "w", encoding="utf-8") as f:
        json.dump({
            "lanes": lanes,
            "forbidden_transitions": []
        }, f, indent=2)
    print("Da luu configs/lanes_selected.json")

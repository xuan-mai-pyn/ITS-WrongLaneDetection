
from pathlib import Path
from uuid import uuid4

from backend.database.repository import Repository
from backend.models.violation import Violation

# Dung database rieng de khong anh huong du lieu that
db_path = Path("storage/test_violations.db")
db_path.parent.mkdir(parents=True, exist_ok=True)

repo = Repository(db_path)
repo.initialize()

# Tao video va task gia lap
video_id = uuid4().hex
task_id = uuid4().hex

repo.create_video(
    video_id,
    "test_video.mp4",
    Path("storage/test_video.mp4"),
    1000
)

repo.create_task(task_id, video_id)

# Tao vi pham gia lap
violation = Violation(
    track_id=10,
    source_lane="lane_2",
    destination_lane="lane_3",
    frame_index=16,
    timestamp_seconds=0.64,
    evidence_path="storage/evidence/test_violation-track-10-frame-16.jpg"
)

# Luu vao SQLite
repo.save_violations(
    task_id,
    video_id,
    [violation]
)

# Doc lai du lieu
violations = repo.list_violations()

print("SO VI PHAM:", len(violations))

for item in violations:
    print("Xe:", item.track_id)
    print("Tu lan:", item.source_lane)
    print("Sang lan:", item.destination_lane)
    print("Anh:", item.evidence_path)

print("KIEM TRA SQLITE THANH CONG!")

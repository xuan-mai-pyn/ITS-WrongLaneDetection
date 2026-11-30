"""SQLite schema compatibility tests."""

import tempfile
import unittest
from pathlib import Path

from backend.database.connection import connect, initialize_database


class DatabaseTests(unittest.TestCase):
    def test_initialize_migrates_existing_violations(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "legacy.sqlite3"
            with connect(database_path) as connection:
                connection.execute(
                    """CREATE TABLE violations (
                           id INTEGER PRIMARY KEY AUTOINCREMENT,
                           task_id TEXT NOT NULL,
                           video_id TEXT NOT NULL,
                           track_id INTEGER NOT NULL,
                           source_lane TEXT NOT NULL,
                           destination_lane TEXT NOT NULL,
                           frame_index INTEGER NOT NULL,
                           timestamp_seconds REAL NOT NULL,
                           detected_at TEXT NOT NULL,
                           evidence_path TEXT
                       )"""
                )
                connection.execute(
                    """INSERT INTO violations (
                           task_id, video_id, track_id, source_lane,
                           destination_lane, frame_index, timestamp_seconds,
                           detected_at, evidence_path
                       ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        "task-1",
                        "video-1",
                        3,
                        "lane_1",
                        "lane_2",
                        10,
                        0.3,
                        "2025-01-01T00:00:00+00:00",
                        None,
                    ),
                )

            initialize_database(database_path)

            with connect(database_path) as connection:
                row = connection.execute(
                    "SELECT * FROM violations WHERE id = 1"
                ).fetchone()

        self.assertEqual(row["violation_type"], "forbidden_transition")
        self.assertIsNone(row["lane_id"])
        self.assertIsNone(row["vehicle_type"])
        self.assertEqual(row["track_id"], 3)
        self.assertEqual(row["source_lane"], "lane_1")


if __name__ == "__main__":
    unittest.main()

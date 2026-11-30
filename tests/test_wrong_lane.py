"""Lane membership and multi-frame forbidden-transition tests."""

import json
import tempfile
import unittest
from pathlib import Path

from backend.core.lane_detector import LaneDetector
from backend.core.wrong_lane_detector import (
    LaneRestrictionDetector,
    WrongLaneDetector,
)
from backend.models.lane import Lane


class WrongLaneTests(unittest.TestCase):
    def test_polygon_contains_interior_but_not_exterior_point(self) -> None:
        lane = Lane(id="lane_a", polygon=[(0, 0), (10, 0), (10, 10), (0, 10)])
        self.assertTrue(lane.contains((5, 5)))
        self.assertFalse(lane.contains((15, 5)))

    def test_forbidden_transition_requires_confirmation(self) -> None:
        detector = WrongLaneDetector({("lane_a", "lane_b")}, confirm_frames=3)
        self.assertIsNone(detector.update(9, "lane_a", 1, 0.1))
        self.assertIsNone(detector.update(9, "lane_b", 2, 0.2))
        self.assertIsNone(detector.update(9, "lane_b", 3, 0.3))
        violation = detector.update(9, "lane_b", 4, 0.4)
        self.assertIsNotNone(violation)
        self.assertEqual(violation.track_id, 9)
        self.assertEqual((violation.source_lane, violation.destination_lane), ("lane_a", "lane_b"))
        self.assertIsNone(detector.update(9, "lane_b", 5, 0.5))

    def test_unconfigured_transition_does_not_report_violation(self) -> None:
        detector = WrongLaneDetector(set(), confirm_frames=1)
        detector.update(2, "lane_a", 1, 0.1)
        self.assertIsNone(detector.update(2, "lane_b", 2, 0.2))

    def test_lane_config_loads_forbidden_transitions(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "lanes.json"
            path.write_text(
                json.dumps({
                    "lanes": [
                        {
                            "id": "lane_a",
                            "polygon": [[0, 0], [10, 0], [10, 10]],
                            "allowed_vehicle_types": ["motorcycle"],
                        }
                    ],
                    "forbidden_transitions": [["lane_a", "lane_b"]],
                }),
                encoding="utf-8",
            )

            detector = LaneDetector.from_json(path)

        self.assertEqual(
            detector.forbidden_transitions,
            {("lane_a", "lane_b")},
        )
        self.assertEqual(
            detector.lanes[0].allowed_vehicle_types,
            {"motorcycle"},
        )

    def test_single_video_config_matches_requested_lane_policy(self) -> None:
        config_path = (
            Path(__file__).resolve().parents[1]
            / "configs"
            / "single_video_lanes.json"
        )
        detector = LaneDetector.from_json(config_path)

        self.assertEqual(
            {
                lane.id: lane.allowed_vehicle_types
                for lane in detector.lanes
            },
            {
                "lane_1": {"car", "truck"},
                "lane_2": {"motorcycle"},
                "lane_3": {"motorcycle"},
            },
        )

    def test_disallowed_vehicle_class_requires_confirmation_once(self) -> None:
        lane = Lane(
            id="motorcycle_lane",
            polygon=[(0, 0), (10, 0), (10, 10)],
            allowed_vehicle_types={"motorcycle"},
        )
        detector = LaneRestrictionDetector(confirm_frames=2)

        self.assertIsNone(
            detector.update(7, lane, "car", 1, 0.1)
        )
        violation = detector.update(7, lane, "car", 2, 0.2)
        self.assertIsNotNone(violation)
        self.assertEqual(violation.violation_type, "vehicle_in_wrong_lane")
        self.assertEqual(violation.lane_id, "motorcycle_lane")
        self.assertEqual(violation.vehicle_type, "car")
        self.assertIsNone(
            detector.update(7, lane, "car", 3, 0.3)
        )

    def test_allowed_vehicle_class_clears_pending_violation(self) -> None:
        lane = Lane(
            id="motorcycle_lane",
            polygon=[(0, 0), (10, 0), (10, 10)],
            allowed_vehicle_types={"motorcycle"},
        )
        detector = LaneRestrictionDetector(confirm_frames=2)

        self.assertIsNone(
            detector.update(8, lane, "car", 1, 0.1)
        )
        self.assertIsNone(
            detector.update(8, lane, "motorcycle", 2, 0.2)
        )
        self.assertIsNone(
            detector.update(8, lane, "car", 3, 0.3)
        )
        violation = detector.update(8, lane, "car", 4, 0.4)
        self.assertIsNotNone(violation)


if __name__ == "__main__":
    unittest.main()

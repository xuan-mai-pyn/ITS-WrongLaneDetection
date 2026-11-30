# System architecture

```text
FastAPI routes ──► services ──► SQLite repository
                         │
                         └──► VideoProcessor
                                ├── YOLODetector
                                ├── VehicleTracker (Ultralytics ByteTrack)
                                ├── LaneDetector (configured polygons and class rules)
                                ├── WrongLaneDetector (configured transitions)
                                ├── LaneRestrictionDetector (vehicle class per lane)
                                └── AlertManager (evidence images)

scripts/run_single_video.py ──► VideoProcessor ──► OpenCV annotated window
```

Video uploads and task metadata are stored locally. SQLite connections are short-lived and configured with foreign keys. Processing runs as an in-process FastAPI background task; it is suitable for a local/student application, not a distributed production queue. The API remains startable without YOLO weights because the model is loaded only when a task is run. Missing processing prerequisites are recorded as task failures.

The backend exposes the REST API only; the retained frontend source is not served. A separate local runner analyzes the configured video and displays annotated frames in an OpenCV window.

Lane geometry is camera-specific. The lane detector only assigns image coordinates to configured polygons; YOLO does not infer lane boundaries. Wrong-lane decisions can be based on explicitly configured forbidden lane transitions and/or allowed vehicle classes per lane, with a multi-frame confirmation threshold. They do not establish legal compliance without validated camera geometry and traffic rules.

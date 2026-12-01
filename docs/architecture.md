# System architecture

```text
scripts/run_single_video.py ──► VideoProcessor
                                ├── YOLODetector
                                ├── VehicleTracker (Ultralytics ByteTrack)
                                ├── LaneDetector (configured polygons and class rules)
                                ├── WrongLaneDetector (configured transitions)
                                ├── LaneRestrictionDetector (vehicle class per lane)
                                └── AlertManager (evidence images)
                                      │
                                      └──► processed video + OpenCV window
```

The local runner processes the configured video synchronously, writes an annotated copy under `storage/processed/`, saves violation evidence under `storage/evidence/`, and displays frames in an OpenCV window. There is no HTTP API or database layer.

Lane geometry is camera-specific. The lane detector only assigns image coordinates to configured polygons; YOLO does not infer lane boundaries. Wrong-lane decisions can be based on explicitly configured forbidden lane transitions and/or allowed vehicle classes per lane, with a multi-frame confirmation threshold. They do not establish legal compliance without validated camera geometry and traffic rules.

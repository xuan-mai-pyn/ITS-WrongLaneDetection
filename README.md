# ITS Wrong-Lane Detection

## Project Overview

ITS Wrong-Lane Detection is a student-friendly Python project for analyzing a configured traffic video with OpenCV and Ultralytics YOLO. Run the local Python script to process and display the annotated video in an OpenCV window.

This repository is a foundation, not a finished traffic-enforcement system. Vehicle detection requires local YOLO weights. Lane polygons and forbidden transitions must be configured for the camera view. No labeled training datasets or measured results are included.

## Project Objectives

- Organize an extensible local video-analysis pipeline into detector, tracker, lane, violation, and processing modules.
- Display annotated frames in a local OpenCV window and save the processed video and violation evidence.
- Keep camera-specific lane rules configurable and make missing processing prerequisites explicit.

## Technologies Used

- Python 3.10+
- Pydantic
- OpenCV and NumPy
- Ultralytics YOLO with its ByteTrack integration
- python-dotenv

## System Architecture

The `scripts/run_single_video.py` command composes the YOLO detector, ByteTrack tracker, lane configuration, wrong-lane rule checker, and video processor. It saves the annotated video and violation evidence locally, then displays the frames in an OpenCV window. The project does not include an HTTP API, database, or web frontend.

Processing requires the dependencies and local model weights. Lane polygons and vehicle rules are configured in `configs/single_video_lanes.json`.

## Main Features

- Detect and track vehicles with a local YOLO model and Ultralytics' ByteTrack tracker.
- Configure lane polygons, allowed vehicle classes per lane, and forbidden lane transitions with a JSON file.
- Display the annotated video in an OpenCV window and save processed output and violation evidence.

## Project Structure

```text
backend/       Video processing modules, domain models, and configuration
data/          Empty input, dataset, and sample-data directories
models/        Local model-weight directory and setup notes
storage/       Processed videos and evidence images
tests/         Detection, tracking, and lane-rule tests
docs/          Architecture, algorithm, and development documentation
scripts/       Local single-video runner
```

See [docs/architecture.md](docs/architecture.md) and [docs/development_guide.md](docs/development_guide.md) for design and configuration details.

## Installation

1. Install Python 3.10 or later.
2. Create and activate a virtual environment:

   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install dependencies:

   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. Copy `.env.example` to `.env` and set `ITS_MODEL_PATH` to an existing local Ultralytics-compatible weights file. The application does not download weights.

## Running the Application

From the project root, run the local video processor:

```powershell
python scripts\run_single_video.py
```

The script analyzes `C:\Users\khang\Downloads\traffic (1).mp4` using the polygons and vehicle rules in `configs/single_video_lanes.json`, then saves an annotated copy under `storage/processed/`. The current rules allow cars and trucks in the left lane and motorcycles in the middle and right lanes; buses are not allowed in any configured lane. These polygons are specific to this video's 886×502 frame and should be checked against the camera view. Press `q` or Escape in the video window to stop early.

To run the unit tests:

```powershell
python -m unittest discover -s tests -v
```

## Team Development

- Keep camera-specific lane coordinates and traffic rules in configuration, not hard-coded assumptions.
- Do not commit `.env`, processed videos, datasets, or model weights.
- Add focused tests for new behavior and document algorithm limitations.
- Do not report unconfigured lane analysis as verified violation detection.

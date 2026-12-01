# Development guide

## Local setup

Use Python 3.10+ and install `requirements.txt` in a virtual environment. Copy `.env.example` to `.env` and set `ITS_MODEL_PATH` to a local YOLO weights file. Configure the camera's lanes in `configs/single_video_lanes.json`.

## Run and test

Run `python scripts\run_single_video.py` from the project root to process the configured video and show the OpenCV window. Press `q` or Escape to stop early. Run `python -m unittest discover -s tests -v` for the standard-library test suite; tests do not require model weights.

## Extending the pipeline

- Add camera-specific lane geometry/rules to external configuration; do not infer them from object detection.
- Do not record a violation unless a configured rule and frame-confirmation threshold are both satisfied.
- Keep large/private videos, datasets, model weights, and `.env` files out of version control.

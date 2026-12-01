
"""
Quan ly cau hinh tap trung cho toan bo Backend.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


# Thu muc goc cua du an
PROJECT_ROOT = Path(__file__).resolve().parents[1]

try:
    from dotenv import load_dotenv

    # Doc file .env neu ton tai
    load_dotenv(PROJECT_ROOT / ".env")
except ImportError:
    pass


def _project_path(value: str) -> Path:
    """
    Chuyen duong dan thanh duong dan tuyet doi.
    """
    path = Path(value).expanduser()

    if path.is_absolute():
        return path

    return PROJECT_ROOT / path


@dataclass(frozen=True)
class Settings:
    """
    Luu tru cau hinh cua Backend.
    """

    # Thu muc goc
    project_root: Path = PROJECT_ROOT

    # Thu muc luu ket qua
    processed_dir: Path = _project_path(
        os.getenv(
            "ITS_PROCESSED_DIR",
            "storage/processed",
        )
    )

    evidence_dir: Path = _project_path(
        os.getenv(
            "ITS_EVIDENCE_DIR",
            "storage/evidence",
        )
    )

    # Duong dan mo hinh YOLO
    model_path: Path = _project_path(
        os.getenv(
            "ITS_MODEL_PATH",
            "models/weights/yolo11n.pt",
        )
    )

    # So frame xac nhan vi pham
    violation_confirm_frames: int = int(
        os.getenv(
            "ITS_VIOLATION_CONFIRM_FRAMES",
            "8",
        )
    )

    def prepare_directories(self) -> None:
        """
        Tao cac thu muc luu tru neu chua ton tai.
        """
        for directory in (
            self.processed_dir,
            self.evidence_dir,
        ):
            directory.mkdir(
                parents=True,
                exist_ok=True,
            )

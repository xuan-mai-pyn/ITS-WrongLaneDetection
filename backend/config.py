
"""
Quan ly cau hinh tap trung cho toan bo Backend.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path


# Thu muc goc cua du an
PROJECT_ROOT = Path(__file__).resolve().parents[1]

try:
    from dotenv import load_dotenv

    # Doc file .env neu ton tai
    load_dotenv(PROJECT_ROOT / ".env")
except ImportError:
    pass


# Dinh dang video duoc phep upload
ALLOWED_VIDEO_EXTENSIONS = {
    ".mp4",
    ".avi",
    ".mov",
    ".mkv",
}

# Cau hinh logging
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
LOG_LEVEL = os.getenv("ITS_LOG_LEVEL", "INFO").upper()


def _project_path(value: str) -> Path:
    """
    Chuyen duong dan thanh duong dan tuyet doi.
    """
    path = Path(value).expanduser()

    if path.is_absolute():
        return path

    return PROJECT_ROOT / path


def setup_logging() -> None:
    """
    Thiet lap logging cho ung dung.
    """
    logging.basicConfig(
        format=LOG_FORMAT,
        level=LOG_LEVEL,
    )


@dataclass(frozen=True)
class Settings:
    """
    Luu tru cau hinh cua Backend.
    """

    # Thu muc goc
    project_root: Path = PROJECT_ROOT

    # Database SQLite
    database_path: Path = _project_path(
        os.getenv(
            "ITS_DATABASE_PATH",
            "storage/its_wrong_lane.db",
        )
    )

    # Thu muc luu tru
    upload_dir: Path = _project_path(
        os.getenv(
            "ITS_UPLOAD_DIR",
            "storage/uploads",
        )
    )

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

    # ==========================================
    # TASK 22: Cau hinh lan duong mac dinh
    # ==========================================

    lane_config_path: Path | None = _project_path(
        os.getenv(
            "ITS_LANE_CONFIG",
            "configs/lanes_selected.json",
        )
    )

    # Gioi han upload: 500MB
    max_upload_bytes: int = int(
        os.getenv(
            "ITS_MAX_UPLOAD_BYTES",
            "524288000",
        )
    )

    # So frame xac nhan vi pham
    violation_confirm_frames: int = int(
        os.getenv(
            "ITS_VIOLATION_CONFIRM_FRAMES",
            "8",
        )
    )

    # Cau hinh server
    host: str = os.getenv(
        "ITS_HOST",
        "127.0.0.1",
    )

    port: int = int(
        os.getenv(
            "ITS_PORT",
            "8000",
        )
    )

    # Dinh dang video hop le
    allowed_extensions: frozenset = field(
        default_factory=lambda: frozenset(
            ALLOWED_VIDEO_EXTENSIONS
        )
    )

    def prepare_directories(self) -> None:
        """
        Tao cac thu muc luu tru neu chua ton tai.
        """
        for directory in (
            self.database_path.parent,
            self.upload_dir,
            self.processed_dir,
            self.evidence_dir,
        ):
            directory.mkdir(
                parents=True,
                exist_ok=True,
            )

    def validate(self) -> list[str]:
        """
        Kiem tra cau hinh va tra ve danh sach canh bao.
        """
        warnings: list[str] = []

        # Kiem tra model YOLO
        if not self.model_path.is_file():
            warnings.append(
                f"File trong so YOLO khong ton tai: "
                f"{self.model_path}"
            )

        # Kiem tra cau hinh lan duong
        if self.lane_config_path is None:
            warnings.append(
                "Chua cau hinh lan duong."
            )

        elif not self.lane_config_path.is_file():
            warnings.append(
                f"File cau hinh lan duong khong ton tai: "
                f"{self.lane_config_path}"
            )

        # Kiem tra gioi han upload
        if self.max_upload_bytes <= 0:
            warnings.append(
                "max_upload_bytes phai lon hon 0."
            )

        # Kiem tra so frame xac nhan
        if self.violation_confirm_frames < 1:
            warnings.append(
                "violation_confirm_frames phai tu 1 tro len."
            )

        # Kiem tra port
        if not (1 <= self.port <= 65535):
            warnings.append(
                f"Port {self.port} khong hop le."
            )

        return warnings

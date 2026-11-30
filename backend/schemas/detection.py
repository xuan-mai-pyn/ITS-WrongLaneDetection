
"""
Dinh nghia cau truc du lieu (Schemas) lien quan den Nhan dien (Detection).

Bao gom:
- Yeu cau bat dau nhan dien video
- Trang thai va tien do xu ly
- Ket qua nhan dien phuong tien
- Thong tin lan duong va vi pham
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


# Trang thai cua tac vu nhan dien
TaskStatus = Literal[
    "queued",
    "running",
    "completed",
    "failed",
]


class DetectionStartRequest(BaseModel):
    """Yeu cau bat dau nhan dien video."""

    video_id: str = Field(
        ...,
        min_length=1,
        description="ID cua video can xu ly",
        examples=["a1b2c3d4e5f67890"],
    )


# ==========================================
# TASK 22: Thong tin nhan dien tung phuong tien
# ==========================================

class VehicleDetectionRead(BaseModel):
    """Du lieu nhan dien cua mot phuong tien."""

    track_id: int = Field(
        ...,
        description="ID theo doi cua phuong tien",
    )

    vehicle_type: str = Field(
        ...,
        description="Loai phuong tien: car, truck, bus...",
    )

    lane_id: str | None = Field(
        default=None,
        description="Lan duong duoc xac dinh gan nhat",
    )

    violation_status: Literal[
        "detected",
        "not_detected",
    ] = Field(
        default="not_detected",
        description="Trang thai phat hien vi pham",
    )

    violation_type: Literal[
        "forbidden_transition",
        "vehicle_in_wrong_lane",
    ] | None = Field(
        default=None,
        description="Loại vi phạm đã xác nhận gần nhất.",
    )

    source_lane: str | None = Field(
        default=None,
        description="Lan duong truoc khi chuyen lan vi pham",
    )

    destination_lane: str | None = Field(
        default=None,
        description="Lan duong sau khi chuyen lan vi pham",
    )

    frame_index: int = Field(
        ...,
        ge=1,
        description="So thu tu khung hinh gan nhat",
    )

    timestamp_seconds: float = Field(
        ...,
        ge=0,
        description="Thoi diem xuat hien trong video (giay)",
    )


class DetectionResultSummary(BaseModel):
    """
    Ket qua tong hop sau khi xu ly video.

    Bao gom thong ke, danh sach phuong tien
    va danh sach vi pham.
    """

    model_config = ConfigDict(extra="allow")

    processed_frames: int = Field(
        ...,
        ge=0,
        description="So luong khung hinh da xu ly",
    )

    unique_tracked_vehicles: int = Field(
        ...,
        ge=0,
        description="Tong so phuong tien duy nhat",
    )

    vehicle_type_counts: dict[str, int] = Field(
        default_factory=dict,
        description="Thong ke so luong theo loai xe",
    )

    # TASK 22: Danh sach du lieu tung phuong tien
    vehicles: list[VehicleDetectionRead] = Field(
        default_factory=list,
        description="Danh sach phuong tien da nhan dien",
    )

    violation_count: int = Field(
        default=0,
        ge=0,
        description="So luong vi pham phat hien duoc",
    )

    processing_seconds: float = Field(
        ...,
        ge=0,
        description="Thoi gian xu ly tinh bang giay",
    )

    analysis_scope: str = Field(
        ...,
        description=(
            "Pham vi phan tich: "
            "configured_lane_rules hoac detection_only"
        ),
    )

    warnings: list[str] = Field(
        default_factory=list,
        description="Danh sach canh bao",
    )

    violations: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Danh sach chi tiet cac vu vi pham",
    )


class DetectionTaskRead(BaseModel):
    """
    Thong tin trang thai va ket qua tac vu nhan dien.

    Frontend su dung de hien thi:
    - Tien do xu ly
    - So khung hinh
    - Ket qua nhan dien
    - Video sau khi xu ly
    """

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": "task-uuid-1234",
                "video_id": "video-uuid-5678",
                "status": "completed",
                "progress": 100,
                "current_frame": 450,
                "error": None,
                "result": {
                    "processed_frames": 450,
                    "unique_tracked_vehicles": 2,
                    "vehicle_type_counts": {
                        "car": 1,
                        "truck": 1,
                    },
                    "vehicles": [
                        {
                            "track_id": 10,
                            "vehicle_type": "car",
                            "lane_id": "lane_3",
                            "violation_status": "detected",
                            "source_lane": "lane_2",
                            "destination_lane": "lane_3",
                            "frame_index": 16,
                            "timestamp_seconds": 0.64,
                        },
                        {
                            "track_id": 11,
                            "vehicle_type": "truck",
                            "lane_id": "lane_1",
                            "violation_status": "not_detected",
                            "source_lane": None,
                            "destination_lane": None,
                            "frame_index": 30,
                            "timestamp_seconds": 1.2,
                        },
                    ],
                    "violation_count": 1,
                    "processing_seconds": 15.5,
                    "analysis_scope": "configured_lane_rules",
                    "warnings": [],
                    "violations": [],
                },
                "video_url": (
                    "/api/detection/task-uuid-1234/video"
                ),
                "created_at": "2026-11-15T09:00:00Z",
                "updated_at": "2026-11-15T09:00:15Z",
            }
        },
    )

    id: str = Field(
        ...,
        description="ID duy nhat cua tac vu nhan dien",
    )

    video_id: str = Field(
        ...,
        description="ID cua video nguon",
    )

    status: TaskStatus = Field(
        ...,
        description="Trang thai tac vu",
    )

    progress: int = Field(
        default=0,
        ge=0,
        le=100,
        description="Tien do xu ly tu 0 den 100",
    )

    current_frame: int = Field(
        default=0,
        ge=0,
        description="Khung hinh dang xu ly",
    )

    error: str | None = Field(
        default=None,
        description="Thong bao loi neu tac vu that bai",
    )

    result: dict[str, Any] | None = Field(
        default=None,
        description="Ket qua nhan dien sau khi xu ly",
    )

    output_path: Path | None = Field(
        default=None,
        exclude=True,
        description="Duong dan video dau ra tren may chu",
    )

    video_url: str | None = Field(
        default=None,
        description="Duong dan API xem video ket qua",
    )

    created_at: datetime | str = Field(
        ...,
        description="Thoi gian tao tac vu",
    )

    updated_at: datetime | str = Field(
        ...,
        description="Thoi gian cap nhat gan nhat",
    )

"""Job status management for protocol analysis."""

import json
import os
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any


class JobStatus(StrEnum):
    """Status of an analysis job."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


def _atomic_write_text(destination: Path, content: str) -> None:
    """Publish text by renaming a sibling temp file onto the destination.

    ``Path.write_text`` truncates the destination before the new contents land.
    A concurrent reader can then observe an empty or partial file. Writing
    ``.{name}.{pid}.tmp`` beside the destination and replacing it keeps readers
    on a complete file.

    Args:
        destination: Final path to publish
        content: Complete file contents
    """
    temporary = destination.with_name(f".{destination.name}.{os.getpid()}.tmp")
    temporary.write_text(content)
    temporary.replace(destination)


def write_job_metadata(
    job_dir: Path, robot_version: str, **additional_metadata: Any
) -> None:
    """Write job metadata to a metadata file.

    Args:
        job_dir: Path to the job directory
        robot_version: Robot server version to analyze against
        **additional_metadata: Additional metadata to store
    """
    metadata_file = job_dir / "metadata.json"
    metadata = {
        "robot_version": robot_version,
        "created_at": datetime.now(UTC).isoformat(),
        **additional_metadata,
    }
    _atomic_write_text(metadata_file, json.dumps(metadata, indent=2))


def read_job_metadata(job_dir: Path) -> dict:
    """Read job metadata from metadata file.

    Args:
        job_dir: Path to the job directory

    Returns:
        Dictionary containing job metadata
    """
    metadata_file = job_dir / "metadata.json"

    if not metadata_file.exists():
        return {}

    return json.loads(metadata_file.read_text())


def write_job_status(
    job_dir: Path, status: JobStatus, error: str | None = None
) -> None:
    """Write job status to a status file.

    Args:
        job_dir: Path to the job directory
        status: Current status of the job
        error: Optional error message if status is FAILED
    """
    status_file = job_dir / "status.json"
    status_data = {
        "status": status.value,
        "updated_at": datetime.now(UTC).isoformat(),
    }

    if error:
        status_data["error"] = error

    _atomic_write_text(status_file, json.dumps(status_data, indent=2))


def read_job_status(job_dir: Path) -> dict:
    """Read job status from status file.

    A missing file stays pending. An empty or partial file is also pending:
    ``json.loads`` must not raise, or a torn read becomes an HTTP 500.

    Args:
        job_dir: Path to the job directory

    Returns:
        Dictionary containing status information
    """
    status_file = job_dir / "status.json"
    pending = {"status": JobStatus.PENDING.value}

    if not status_file.exists():
        return pending

    contents = status_file.read_text()
    if not contents.strip():
        return pending

    try:
        return json.loads(contents)
    except json.JSONDecodeError:
        return pending


def is_job_completed(job_dir: Path) -> bool:
    """Check if a job has completed analysis.

    Args:
        job_dir: Path to the job directory

    Returns:
        True if completed_analysis.json exists
    """
    return (job_dir / "completed_analysis.json").exists()

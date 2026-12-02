"""Unit tests for job status file reads and writes."""

import json
from pathlib import Path

from evaluate.job_status import (
    JobStatus,
    read_job_status,
    write_job_metadata,
    write_job_status,
)


def test_write_job_status_processing_has_no_temp_leftovers(tmp_path: Path) -> None:
    """A published status file is complete and the temp sibling is removed."""
    write_job_status(tmp_path, JobStatus.PROCESSING)

    status = json.loads((tmp_path / "status.json").read_text())
    assert status["status"] == "processing"
    assert list(tmp_path.glob(".status.json.*.tmp")) == []


def test_write_job_metadata_has_no_temp_leftovers(tmp_path: Path) -> None:
    """Metadata uses the same atomic publish path as status."""
    write_job_metadata(tmp_path, "edge")

    metadata = json.loads((tmp_path / "metadata.json").read_text())
    assert metadata["robot_version"] == "edge"
    assert list(tmp_path.glob(".metadata.json.*.tmp")) == []


def test_read_job_status_missing_file_is_pending(tmp_path: Path) -> None:
    """A job directory with no status file is still pending."""
    assert read_job_status(tmp_path) == {"status": "pending"}


def test_read_job_status_empty_file_is_pending(tmp_path: Path) -> None:
    """An empty status file is a torn read, not an exception."""
    (tmp_path / "status.json").write_text("")

    assert read_job_status(tmp_path) == {"status": "pending"}


def test_read_job_status_partial_file_is_pending(tmp_path: Path) -> None:
    """A partial status file is a torn read, not an exception."""
    (tmp_path / "status.json").write_text('{"status":')

    assert read_job_status(tmp_path) == {"status": "pending"}

"""Unit tests for VenvManager."""

from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from evaluate.env_config import EnvironmentConfig
from evaluate.venv_manager import VenvManager


def test_ensure_venv_exists_reinstalls_if_opentrons_missing(tmp_path: Path):
    config = EnvironmentConfig(
        name="opentrons-test",
        python_version="3.10",
        venv_path=tmp_path / "unused",
        install_specs=["opentrons==8.7.0"],
    )

    manager = VenvManager(base_dir=tmp_path)
    venv_path = tmp_path / config.name
    (venv_path / "bin").mkdir(parents=True)
    python_path = venv_path / "bin" / "python"
    python_path.write_text("#!/bin/sh\nexit 0\n")

    with patch.object(manager, "_python_is_usable", return_value=True):
        with patch.object(manager, "_can_import", return_value=False) as can_import:
            with patch.object(manager, "_install_packages") as install:
                returned = manager.ensure_venv_exists(config)

    assert returned == python_path
    can_import.assert_called()
    install.assert_called_once()


def test_can_import_returns_false_on_subprocess_failure(tmp_path: Path):
    manager = VenvManager(base_dir=tmp_path)

    with patch("evaluate.venv_manager.subprocess.run", side_effect=Exception("boom")):
        assert manager._can_import(Path("/fake/python"), "opentrons") is False


def test_ensure_venv_exists_recreates_when_python_version_mismatch(tmp_path: Path):
    config = EnvironmentConfig(
        name="opentrons-edge",
        python_version="3.12",
        venv_path=tmp_path / "unused",
        install_specs=["opentrons==8.8.0"],
    )

    manager = VenvManager(base_dir=tmp_path)
    venv_path = tmp_path / config.name
    (venv_path / "bin").mkdir(parents=True)
    python_path = venv_path / "bin" / "python"
    python_path.write_text("#!/bin/sh\nexit 0\n")

    with patch.object(manager, "_python_is_usable", return_value=True):
        with patch.object(manager, "_python_major_minor", return_value="3.10"):
            with patch("evaluate.venv_manager.shutil.rmtree") as rmtree:
                with patch.object(manager, "_create_venv") as create:
                    with patch.object(manager, "_install_packages") as install:
                        returned = manager.ensure_venv_exists(config)

    assert returned == python_path
    rmtree.assert_called_once()
    create.assert_called_once()
    install.assert_called_once()


def test_install_packages_bootstraps_pip_when_missing(tmp_path: Path):
    manager = VenvManager(base_dir=tmp_path)

    python_path = Path("/fake/python")

    calls: list[list[str]] = []

    def fake_run(cmd: list[str], **kwargs):  # type: ignore[no-untyped-def]
        calls.append([str(c) for c in cmd])

        class Result:
            stdout = ""
            stderr = ""

        return Result()

    with patch.object(manager, "_can_import", side_effect=[False]):
        with patch("evaluate.venv_manager.subprocess.run", side_effect=fake_run):
            manager._install_packages(python_path, ["opentrons==8.7.0"])

    assert any(cmd[:3] == [str(python_path), "-m", "ensurepip"] for cmd in calls)
    assert any(cmd[:4] == [str(python_path), "-m", "pip", "install"] for cmd in calls)


def _recording_run(calls: list[list[str]]):
    def fake_run(cmd: list[str], **kwargs):  # type: ignore[no-untyped-def]
        calls.append([str(c) for c in cmd])

        class Result:
            stdout = ""
            stderr = ""

        return Result()

    return fake_run


def test_install_packages_uses_single_pip_install_for_all_specs(tmp_path: Path):
    manager = VenvManager(base_dir=tmp_path)
    python_path = Path("/fake/python")
    specs = ["opentrons==9.0.0", "pandas>=2.2.0"]
    calls: list[list[str]] = []

    with patch.object(manager, "_can_import", return_value=True):
        with patch(
            "evaluate.venv_manager.subprocess.run", side_effect=_recording_run(calls)
        ):
            manager._install_packages(python_path, specs)

    pip_prefix = [str(python_path), "-m", "pip", "install"]
    installs = [c for c in calls if c[:4] == pip_prefix]
    upgrade = [c for c in installs if "--upgrade" in c]
    spec_installs = [c for c in installs if "--upgrade" not in c]

    assert len(upgrade) == 1 and upgrade[0][-1] == "pip"
    assert len(spec_installs) == 1
    assert spec_installs[0][-len(specs) :] == specs
    # pip upgrade happens before the spec install
    assert calls.index(upgrade[0]) < calls.index(spec_installs[0])


def test_install_packages_preserves_git_spec_order(tmp_path: Path):
    manager = VenvManager(base_dir=tmp_path)
    python_path = Path("/fake/python")
    specs = [
        "git+https://example.invalid/o.git@edge#subdirectory=shared-data",
        "git+https://example.invalid/o.git@edge#subdirectory=api",
        "pandas>=2.2.0",
    ]
    calls: list[list[str]] = []

    with patch.object(manager, "_can_import", return_value=True):
        with patch(
            "evaluate.venv_manager.subprocess.run", side_effect=_recording_run(calls)
        ):
            manager._install_packages(python_path, specs)

    spec_installs = [c for c in calls if "--upgrade" not in c]
    assert len(spec_installs) == 1
    assert spec_installs[0][-3:] == specs


def test_install_packages_error_names_all_specs(tmp_path: Path):
    manager = VenvManager(base_dir=tmp_path)
    python_path = Path("/fake/python")
    specs = ["opentrons==9.0.0", "pandas>=2.2.0"]

    def fake_run(cmd: list[str], **kwargs):  # type: ignore[no-untyped-def]
        if "--upgrade" in cmd:
            return None
        raise subprocess.CalledProcessError(1, cmd, output="", stderr="resolver boom")

    with patch.object(manager, "_can_import", return_value=True):
        with patch("evaluate.venv_manager.subprocess.run", side_effect=fake_run):
            with pytest.raises(RuntimeError) as exc:
                manager._install_packages(python_path, specs)

    message = str(exc.value)
    assert "opentrons==9.0.0" in message
    assert "pandas>=2.2.0" in message
    assert "resolver boom" in message


def test_install_packages_timeout_names_all_specs(tmp_path: Path):
    manager = VenvManager(base_dir=tmp_path)
    specs = ["opentrons==9.0.0", "pandas>=2.2.0"]

    def fake_run(cmd: list[str], **kwargs):  # type: ignore[no-untyped-def]
        if "--upgrade" in cmd:
            return None
        raise subprocess.TimeoutExpired(cmd, 600)

    with patch.object(manager, "_can_import", return_value=True):
        with patch("evaluate.venv_manager.subprocess.run", side_effect=fake_run):
            with pytest.raises(
                RuntimeError, match=r"opentrons==9\.0\.0, pandas>=2\.2\.0"
            ):
                manager._install_packages(Path("/fake/python"), specs)


def test_ensure_venv_exists_recreates_when_python_unusable(tmp_path: Path):
    config = EnvironmentConfig(
        name="opentrons-broken",
        python_version="3.12",
        venv_path=tmp_path / "unused",
        install_specs=["opentrons==8.7.0"],
    )

    manager = VenvManager(base_dir=tmp_path)
    venv_path = tmp_path / config.name
    (venv_path / "bin").mkdir(parents=True)
    python_path = venv_path / "bin" / "python"
    python_path.write_text("#!/bin/sh\nexit 0\n")

    with patch.object(manager, "_python_is_usable", return_value=False):
        with patch("evaluate.venv_manager.shutil.rmtree") as rmtree:
            with patch.object(manager, "_create_venv") as create:
                with patch.object(manager, "_install_packages") as install:
                    returned = manager.ensure_venv_exists(config)

    assert returned == python_path
    rmtree.assert_called_once()
    create.assert_called_once()
    install.assert_called_once()

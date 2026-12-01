"""Real environment install checks (network, uv, and time required)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from evaluate.env_config import get_environment_for_version
from evaluate.venv_manager import VenvManager


@pytest.mark.slow
def test_install_9_0_0_env_keeps_numpy_below_2(tmp_path: Path):
    """The 9.0.0 env_config specs must resolve together with numpy<2."""
    config = get_environment_for_version("9.0.0")
    manager = VenvManager(base_dir=tmp_path)

    python_path = manager.ensure_venv_exists(config)

    proc = subprocess.run(
        [
            str(python_path),
            "-c",
            "import numpy, opentrons; print(numpy.__version__); print('ok')",
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
    )
    lines = proc.stdout.split()
    assert int(lines[0].split(".")[0]) < 2
    assert lines[-1] == "ok"

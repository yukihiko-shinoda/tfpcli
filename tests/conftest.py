# SPDX-FileCopyrightText: Copyright (c) 2026 Yukihiko Shinoda
# SPDX-License-Identifier: MIT
"""Configuration of pytest."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from pathlib import Path

collect_ignore = ["setup.py"]


@pytest.fixture
def plan_logs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Change the CWD to a temporary directory and return its empty `plan_logs` directory."""
    monkeypatch.chdir(tmp_path)
    directory = tmp_path / "plan_logs"
    directory.mkdir()
    return directory


@pytest.fixture
def fake_tenv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Put a no-op `tenv` first on PATH, since the real one accesses the network to install Terraform."""
    directory = tmp_path / "bin"
    directory.mkdir()
    tenv = directory / "tenv"
    tenv.write_text("#!/bin/sh\n")
    tenv.chmod(0o755)
    monkeypatch.setenv("PATH", str(directory), prepend=os.pathsep)

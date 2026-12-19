# SPDX-FileCopyrightText: Copyright (c) 2026 Yukihiko Shinoda
# SPDX-License-Identifier: MIT
"""Configuration of pytest."""

from __future__ import annotations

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

# SPDX-FileCopyrightText: Copyright (c) 2026 Yukihiko Shinoda
# SPDX-License-Identifier: MIT
"""Tests for `tfpcli.tests.testlibraries.runner`."""

from __future__ import annotations

import asyncio
import threading
from typing import TYPE_CHECKING

import pytest

from tfpcli.config import Project
from tfpcli.tests.testlibraries.runner import FileLock
from tfpcli.tests.testlibraries.runner import Runner

if TYPE_CHECKING:
    from pathlib import Path


class TestFileLock:
    """Tests for `tfpcli.tests.testlibraries.runner.FileLock`."""

    def test_waits_until_other_worker_releases_lock(self, plan_logs: Path) -> None:
        """The lock is acquired only after the lock file of another worker disappears."""
        lock_file = plan_logs / "plan.lock"
        lock_file.touch()
        other_worker = threading.Timer(0.4, lock_file.unlink)
        other_worker.start()
        asyncio.run(asyncio.wait_for(self.acquire_after(other_worker), timeout=10))
        assert not lock_file.exists()

    async def acquire_after(self, other_worker: threading.Timer) -> None:
        file_lock = FileLock("terraform workspace select default")
        async with file_lock:
            assert other_worker.finished.is_set()
            assert await file_lock.is_locked()


class TestRunner:
    """Tests for `tfpcli.tests.testlibraries.runner.Runner`."""

    @pytest.mark.usefixtures("plan_logs")
    def test_execute_returns_failed_result_when_setup_command_fails(self) -> None:
        """A failing command is returned as a result, not raised, and the lock is released."""
        project = Project(
            directory="missing-{{ environment }}",
            command_select_environment="true",
            command_plan="true",
            environments={"dev": {}},
        )
        result = asyncio.run(Runner(project, {"environment": "dev"}).execute())
        assert result.exited != 0
        assert "missing-dev" in result.stderr
        assert not FileLock.FILE.exists()

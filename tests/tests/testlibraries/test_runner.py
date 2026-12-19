# SPDX-FileCopyrightText: Copyright (c) 2026 Yukihiko Shinoda
# SPDX-License-Identifier: MIT
"""Tests for `tfpcli.tests.testlibraries.runner`."""

from __future__ import annotations

import asyncio
import multiprocessing
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pytest

from tfpcli.config import Project
from tfpcli.tests.testlibraries.runner import FileLock
from tfpcli.tests.testlibraries.runner import Runner

TIMEOUT = 30


class Worker:
    """Code executed in separate processes, like pytest-xdist workers.

    A spawned process doesn't inherit the CWD changed by the test, so each method receives it as `directory`.
    """

    JOURNAL = Path("journal.txt")

    @classmethod
    def hold_lock(cls, directory: Path) -> None:
        """Record when this process enters and leaves the section protected by `FileLock`."""
        os.chdir(directory)
        asyncio.run(cls.record_while_locked())

    @classmethod
    async def record_while_locked(cls) -> None:
        async with FileLock("terraform workspace select default"):
            cls.record("enter")
            await asyncio.sleep(1.2)
            cls.record("leave")

    @classmethod
    def record(cls, event: str) -> None:
        with cls.JOURNAL.open("a", encoding="utf-8") as journal:
            journal.write(f"{event}\n")

    @staticmethod
    def plan(directory: Path, project: Project, environment: str) -> str:
        os.chdir(directory)
        result = asyncio.run(Runner(project, {"environment": environment}).execute())
        return str(result.stdout).strip()


@pytest.mark.usefixtures("plan_logs")
class TestFileLock:
    """Tests for `tfpcli.tests.testlibraries.runner.FileLock`."""

    def test_excludes_other_processes(self, tmp_path: Path) -> None:
        """No process enters while another one holds the lock, including a process that arrives late."""
        journal = tmp_path / Worker.JOURNAL
        journal.touch()
        with ProcessPoolExecutor(3, mp_context=multiprocessing.get_context("spawn")) as executor:
            futures = [executor.submit(Worker.hold_lock, tmp_path) for _ in range(2)]
            deadline = time.monotonic() + TIMEOUT
            while not journal.read_text() and time.monotonic() < deadline:
                time.sleep(0.05)
            futures.append(executor.submit(Worker.hold_lock, tmp_path))
            for future in futures:
                future.result(timeout=TIMEOUT)
        assert journal.read_text().split() == ["enter", "leave"] * 3

    def test_waits_until_lock_is_released(self) -> None:
        asyncio.run(asyncio.wait_for(self.acquire_while_held(), timeout=3))

    async def acquire_while_held(self) -> None:
        """Check that a second lock is acquired only after the first one is released."""
        async with FileLock("terraform workspace select dev"):
            waiter = asyncio.ensure_future(self.acquire_and_release())
            await asyncio.sleep(0.4)
            assert not waiter.done()
        await waiter

    def test_ignores_lock_file_left_by_dead_process(self, plan_logs: Path) -> None:
        """A leftover file alone doesn't block, since the OS releases the lock of a dead process."""
        (plan_logs / "plan.lock").touch()
        asyncio.run(asyncio.wait_for(self.acquire_and_release(), timeout=3))

    async def acquire_and_release(self) -> None:
        async with FileLock("terraform workspace select default"):
            pass


@pytest.mark.usefixtures("plan_logs")
class TestRunner:
    """Tests for `tfpcli.tests.testlibraries.runner.Runner`."""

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
        assert FileLock("terraform workspace select default").lock()

    @pytest.mark.usefixtures("fake_tenv")
    def test_execute_plans_selected_environment_in_parallel_processes(self, tmp_path: Path) -> None:
        """Each plan sees the workspace its own process selected, even if it reads it after a delay."""
        environments = ["dev", "stg", "prod"]
        project = Project(
            directory=".",
            command_select_environment="echo {{ environment }} > workspace",
            command_plan="sleep 0.7 && cat workspace",
            environments={environment: {} for environment in environments},
        )
        with ProcessPoolExecutor(3, mp_context=multiprocessing.get_context("spawn")) as executor:
            futures = [executor.submit(Worker.plan, tmp_path, project, environment) for environment in environments]
            assert [future.result(timeout=TIMEOUT) for future in futures] == environments

# SPDX-FileCopyrightText: Copyright (c) 2026 Yukihiko Shinoda
# SPDX-License-Identifier: MIT
"""Tests for `tfpcli.report`."""

from __future__ import annotations

import runpy
import textwrap
from typing import TYPE_CHECKING

from tfpcli import report

if TYPE_CHECKING:
    from pathlib import Path

    import pytest

# Note: docformatter 1.7.8 mangles a triple-quoted string passed directly as an argument to
# textwrap.dedent (even via the `text=` keyword), so it's dedented as a separate statement instead.
_PLAN_LOG_NO_CHANGES_RAW = """\
    Initializing the backend...
    No changes. Your infrastructure matches the configuration.
    """
PLAN_LOG_NO_CHANGES = textwrap.dedent(_PLAN_LOG_NO_CHANGES_RAW)

_EXPECTED_REPORT_RAW = """\
    ## dev

    ```console
    No changes. Your infrastructure matches the configuration.

    ```

    ## prod

    ```console
    No changes. Your infrastructure matches the configuration.

    ```

    """
EXPECTED_REPORT = textwrap.dedent(_EXPECTED_REPORT_RAW)


class TestSplitter:
    """Tests for `tfpcli.report.Splitter`."""

    def test_cut_returns_whole_log_when_no_keyword_matches(self, tmp_path: Path) -> None:
        """A log without any known Terraform wording is kept, so unexpected errors stay visible."""
        log_file = tmp_path / "dev.log"
        log_file.write_text("\nError: Unsupported block type\n\n")
        assert report.Splitter().cut(log_file) == "Error: Unsupported block type"


class TestMain:
    """Tests for `tfpcli.report.main`."""

    def test_generates_report_from_plan_logs(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Generate report.md from plan logs and verify its content."""
        monkeypatch.chdir(tmp_path)
        plan_logs = tmp_path / "plan_logs"
        plan_logs.mkdir()
        (plan_logs / "dev.log").write_text(PLAN_LOG_NO_CHANGES)
        (plan_logs / "prod.log").write_text(PLAN_LOG_NO_CHANGES)

        report.main()

        assert (tmp_path / "report.md").read_text() == EXPECTED_REPORT

    def test_prefers_template_in_current_directory(self, plan_logs: Path) -> None:
        (plan_logs / "dev.log").write_text(PLAN_LOG_NO_CHANGES)
        (plan_logs.parent / "report.md.jinja").write_text("custom: {{ environments | join(',') }}")

        report.main()

        assert (plan_logs.parent / "report.md").read_text() == "custom: dev\n"

    def test_runs_as_script(self, plan_logs: Path) -> None:
        (plan_logs / "dev.log").write_text(PLAN_LOG_NO_CHANGES)

        runpy.run_path(report.__file__, run_name="__main__")

        assert "## dev" in (plan_logs.parent / "report.md").read_text()

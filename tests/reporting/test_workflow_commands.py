# Copyright 2026 ABSA Group Limited
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#

"""Tests for the runner protocol helpers."""

from pathlib import Path

import pytest
from pytest_mock import MockerFixture
from support import parse_outputs

from check_pr_requirements.models import CheckResult, Outcome, RunReport
from check_pr_requirements.reporting.workflow_commands import (
    WorkflowFiles,
    annotation_lines,
    append_step_summary,
    escape_data,
    escape_property,
    format_outputs,
    write_outputs,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("100%", "100%25"), ("a\r\nb", "a%0D%0Ab"), ("::x::", "::x::"), ("%0A", "%250A")],
)
def test_escape_data(value: str, expected: str) -> None:
    assert expected == escape_data(value)


def test_escape_property_also_escapes_colon_and_comma() -> None:
    assert "a%3A b%2C c%25%0A" == escape_property("a: b, c%\n")


def test_annotations_for_blocking_and_warned_rows_only() -> None:
    report = RunReport(
        (
            CheckResult("Warn Checks", Outcome.CONFIG_ERROR, "config error: unknown"),
            CheckResult("PR Title", Outcome.FAIL, "title 'bad 100%\n::x' fails", "title"),
            CheckResult("PR Size", Outcome.WARN, "big", "pr-size"),
            CheckResult("Label: one, two", Outcome.ERROR, "config error: x", "label"),
            CheckResult("Branch Name", Outcome.PASS, check_id="branch-name"),
        )
    )

    assert [
        "::error title=Warn Checks::config error: unknown",
        "::error title=PR Title::title 'bad 100%25%0A::x' fails",
        "::warning title=PR Size::big",
        "::error title=Label%3A one%2C two::config error: x",
    ] == annotation_lines(report)


def test_outputs_round_trip_multiline_values() -> None:
    outputs = {"summary": "## Title\n\n| a | b |", "skip-reason": "", "result": "fail"}

    assert outputs == parse_outputs(format_outputs(outputs))


def test_output_entry_uses_a_random_delimiter() -> None:
    lines = format_outputs({"result": "fail"}).split("\n")

    assert lines[0].startswith("result<<ghadelimiter_")
    assert ["fail", lines[0].removeprefix("result<<"), ""] == lines[1:]


def test_delimiter_is_regenerated_when_the_value_contains_it(mocker: MockerFixture) -> None:
    mocker.patch(
        "check_pr_requirements.reporting.workflow_commands.uuid.uuid4", side_effect=["clash", "clash", "fresh"]
    )

    assert "x<<ghadelimiter_fresh\nghadelimiter_clash\nghadelimiter_fresh\n" == format_outputs(
        {"x": "ghadelimiter_clash"}
    )


def test_files_are_appended_with_lf_line_endings(tmp_path: Path) -> None:
    files = WorkflowFiles(str(tmp_path / "out"), str(tmp_path / "summary"))

    write_outputs(files, {"a": "1"})
    write_outputs(files, {"b": "2"})
    append_step_summary(files, "## Summary")

    assert {"a": "1", "b": "2"} == parse_outputs((tmp_path / "out").read_text(encoding="utf-8"))
    assert b"## Summary\n" == (tmp_path / "summary").read_bytes()


def test_unset_files_are_skipped_silently() -> None:
    files = WorkflowFiles.from_environ({})

    write_outputs(files, {"a": "1"})
    append_step_summary(files, "x")

    assert WorkflowFiles("", "") == files

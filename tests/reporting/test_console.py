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

"""Tests for the log report."""

from check_pr_requirements.models import CheckResult, Outcome, RunReport
from check_pr_requirements.reporting.console import render_bypass, render_report


def test_report_is_wrapped_in_stop_commands() -> None:
    report = RunReport(
        (
            CheckResult("Warn Checks", Outcome.CONFIG_ERROR, "config error: unknown"),
            CheckResult("PR Title", Outcome.FAIL, "bad\n::error::injected", "title"),
            CheckResult("PR Size", Outcome.WARN, "big", "pr-size"),
            CheckResult("Label Presence", Outcome.ERROR, "config error: x", "label"),
            CheckResult("Branch Name", Outcome.PASS, check_id="branch-name"),
        )
    )

    assert (
        "::stop-commands::token\n"
        "\n"
        "PR Requirements: 1/4 passed, 1 with warnings, 1 configuration error(s)\n"
        "  ⚠️ Warn Checks: config error: unknown\n"
        "  ❌ PR Title: fail: bad\n"
        "::error::injected\n"
        "  🟡 PR Size: fail: big\n"
        "  ⚠️ Label Presence: config error: x\n"
        "  ✅ Branch Name\n"
        "::token::"
    ) == render_report(report, "token")


def test_default_token_is_random_and_prefixed() -> None:
    first = render_report(RunReport(())).split("\n")[0]
    second = render_report(RunReport(())).split("\n")[0]

    assert first.startswith("::stop-commands::check-pr-requirements-")
    assert first != second


def test_bypass_line() -> None:
    assert "\nPR Requirements: skipped (author bot matched skip-actors)" == render_bypass(
        "author bot matched skip-actors"
    )

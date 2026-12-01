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

"""Tests for the markdown summary."""

from check_pr_requirements.models import Bypass, CheckResult, Outcome, RunReport
from check_pr_requirements.reporting.summary import render_bypass_summary, render_summary, skip_reason

TABLE_HEADER = "## PR Requirements Check\n\n| Check | Status | Details |\n|-------|--------|---------|\n"


def test_passing_run_has_no_how_to_fix() -> None:
    report = RunReport((CheckResult("PR Title", Outcome.PASS, check_id="title"),))

    assert TABLE_HEADER + "| PR Title | ✅ Pass | - |\n\n**Result:** 1/1 checks passed" == render_summary(report)


def test_every_status_and_the_how_to_fix_section() -> None:
    report = RunReport(
        (
            CheckResult(
                "Warn Checks", Outcome.CONFIG_ERROR, "config error: unknown", remediation=("- **Warn Checks** — tip",)
            ),
            CheckResult("PR Title", Outcome.FAIL, "bad", "title", ("- **PR Title** — tip", "  - more")),
            CheckResult("PR Size", Outcome.WARN, "big", "pr-size", ("- **PR Size** — never shown",)),
            CheckResult("Label Presence", Outcome.ERROR, "config error: x", "label"),
            CheckResult("Branch Name", Outcome.PASS, check_id="branch-name"),
        )
    )

    assert (
        TABLE_HEADER + "| Warn Checks | ⚠️ Error | `config error: unknown` |\n"
        "| PR Title | ❌ Fail | `bad` |\n"
        "| PR Size | 🟡 Warning | `big` |\n"
        "| Label Presence | ⚠️ Error | `config error: x` |\n"
        "| Branch Name | ✅ Pass | - |\n"
        "\n"
        "**Result:** 1/4 checks passed, 1 with warnings, 1 configuration error(s)\n"
        "\n"
        "### How to fix\n"
        "\n"
        "The checks above must pass before this PR can merge.\n"
        "\n"
        "- **Warn Checks** — tip\n"
        "- **PR Title** — tip\n"
        "  - more\n"
        "- **Label Presence** — the action configuration in the workflow file is invalid; "
        "fix the input named in the details above."
    ) == render_summary(report)


def test_warnings_only_mention_warnings_without_how_to_fix() -> None:
    report = RunReport((CheckResult("PR Title", Outcome.WARN, "bad", "title"), CheckResult("PR Size", Outcome.PASS)))

    summary = render_summary(report)

    assert summary.endswith("**Result:** 1/2 checks passed, 1 with warnings")


def test_details_are_inert_code_spans() -> None:
    report = RunReport((CheckResult("PR Title", Outcome.FAIL, "bad `title`\nwith |pipe|"),))

    assert "| PR Title | ❌ Fail | `bad title with \\|pipe\\|` |" in render_summary(report)


def test_empty_detail_is_a_dash() -> None:
    report = RunReport((CheckResult("PR Title", Outcome.FAIL, "``"),))

    assert "| PR Title | ❌ Fail | - |" in render_summary(report)


def test_bypass_summary_and_reason_are_inert() -> None:
    bypass = Bypass("label", "skip`me\nnow", "skip-labels")

    assert (
        "## PR Requirements Check\n\nChecks skipped: label `skipme now` matched `skip-labels`."
        == render_bypass_summary(bypass)
    )
    assert "label skipme now matched skip-labels" == skip_reason(bypass)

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

"""Markdown summary shared by the job summary, the `summary` output and the PR comment."""

from check_pr_requirements.models import Bypass, CheckResult, Outcome, RunReport

HEADING = "## PR Requirements Check"

_STATUS = {
    Outcome.PASS: "✅ Pass",
    Outcome.FAIL: "❌ Fail",
    Outcome.WARN: "🟡 Warning",
    Outcome.ERROR: "⚠️ Error",
    Outcome.CONFIG_ERROR: "⚠️ Error",
}


def inert(text: str) -> str:
    """Flatten newlines and drop backticks so PR-controlled text cannot break out of a code span."""
    return text.replace("\n", " ").replace("`", "")


def _detail(result: CheckResult) -> str:
    if result.outcome is Outcome.PASS:
        return "-"
    detail = inert(result.message).replace("|", "\\|")
    return f"`{detail}`" if detail else "-"


def result_line_extras(report: RunReport) -> str:
    """The warning and configuration error suffix of the result line, e.g. ', 1 with warnings'."""
    extras = ""
    if report.warn_count:
        extras += f", {report.warn_count} with warnings"
    if report.config_error_count:
        extras += f", {report.config_error_count} configuration error(s)"
    return extras


def _how_to_fix(report: RunReport) -> list[str]:
    lines = ["", "### How to fix", "", "The checks above must pass before this PR can merge.", ""]
    for result in report.results:
        if result.outcome in (Outcome.FAIL, Outcome.CONFIG_ERROR):
            lines.extend(result.remediation)
        elif result.outcome is Outcome.ERROR:
            lines.append(
                f"- **{result.name}** — the action configuration in the workflow file is invalid; "
                "fix the input named in the details above."
            )
    return lines


def render_summary(report: RunReport) -> str:
    """The results table, the result line and, when the PR is blocked, the "How to fix" section."""
    lines = [HEADING, "", "| Check | Status | Details |", "|-------|--------|---------|"]
    lines.extend(f"| {result.name} | {_STATUS[result.outcome]} | {_detail(result)} |" for result in report.results)
    lines.append("")
    lines.append(f"**Result:** {report.pass_count}/{report.total_count} checks passed{result_line_extras(report)}")
    if report.blocking_count:
        lines.extend(_how_to_fix(report))
    return "\n".join(lines)


def skip_reason(bypass: Bypass) -> str:
    """Plain-text bypass reason, e.g. 'author dependabot[bot] matched skip-actors'."""
    return f"{bypass.subject} {inert(bypass.value)} matched {bypass.input_name}"


def render_bypass_summary(bypass: Bypass) -> str:
    """Summary of a bypassed run."""
    return f"{HEADING}\n\nChecks skipped: {bypass.subject} `{inert(bypass.value)}` matched `{bypass.input_name}`."

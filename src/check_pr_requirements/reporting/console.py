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

"""Plain-text report for the job log."""

import secrets

from check_pr_requirements.constants import STOP_COMMANDS_TOKEN_PREFIX
from check_pr_requirements.models import CheckResult, Outcome, RunReport
from check_pr_requirements.reporting.summary import result_line_extras

_ICON = {
    Outcome.PASS: "✅",
    Outcome.FAIL: "❌",
    Outcome.WARN: "🟡",
    Outcome.ERROR: "⚠️",
    Outcome.CONFIG_ERROR: "⚠️",
}


def _row(result: CheckResult) -> str:
    if result.outcome is Outcome.PASS:
        return f"  {_ICON[result.outcome]} {result.name}"
    prefix = "fail: " if result.outcome in (Outcome.FAIL, Outcome.WARN) else ""
    return f"  {_ICON[result.outcome]} {result.name}: {prefix}{result.message}"


def render_report(report: RunReport, stop_token: str | None = None) -> str:
    """The report, wrapped in ::stop-commands:: so PR-controlled text cannot issue workflow commands."""
    token = stop_token or f"{STOP_COMMANDS_TOKEN_PREFIX}{secrets.token_hex(16)}"
    lines = [
        f"::stop-commands::{token}",
        "",
        f"PR Requirements: {report.pass_count}/{report.total_count} passed{result_line_extras(report)}",
    ]
    lines.extend(_row(result) for result in report.results)
    lines.append(f"::{token}::")
    return "\n".join(lines)


def render_bypass(reason: str) -> str:
    """Log line of a bypassed run; the reason is already inert."""
    return f"\nPR Requirements: skipped ({reason})"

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

"""PR size check: changed files and, optionally, changed lines stay within limits."""

from check_pr_requirements.checks.base import Check, code_span, missing_pr_data
from check_pr_requirements.inputs import ActionInputs, is_whole_number


def _line_counts_failure(additions: str, deletions: str) -> str | None:
    """Failure message when the line counts are missing or not whole numbers."""
    for name, value in (("additions", additions), ("deletions", deletions)):
        if not value:
            return missing_pr_data(name)
    if not (is_whole_number(additions) and is_whole_number(deletions)):
        return f"invalid line counts (additions '{additions}', deletions '{deletions}')"
    return None


def evaluate(inputs: ActionInputs) -> str | None:
    """Fail when the PR changes more files (or lines, with max-lines-changed) than allowed."""
    if not inputs.text("files-changed"):
        return missing_pr_data("files-changed")
    files_changed = inputs.whole_number("files-changed")
    max_files = inputs.whole_number("max-files-changed")
    max_lines = inputs.whole_number("max-lines-changed") if inputs.text("max-lines-changed") else None

    exceeded = []
    if files_changed > max_files:
        exceeded.append(f"PR changes {files_changed} files (maximum {max_files})")
    if max_lines is not None:
        additions, deletions = inputs.text("additions"), inputs.text("deletions")
        line_counts_failure = _line_counts_failure(additions, deletions)
        if line_counts_failure:
            return line_counts_failure
        lines_changed = int(additions) + int(deletions)
        if lines_changed > max_lines:
            exceeded.append(f"PR changes {lines_changed} lines (maximum {max_lines})")
    return "; ".join(exceeded) or None


def remediation(inputs: ActionInputs) -> list[str]:
    """How to fix a failed PR size check."""
    max_files = code_span(inputs.text("max-files-changed"), "50")
    tips = [f"- **PR Size** — keep changed files at or below {max_files}; split larger changes into smaller PRs."]
    max_lines = inputs.text("max-lines-changed")
    if max_lines:
        tips.append(f"  - Keep changed lines (additions + deletions) at or below {code_span(max_lines, '-')}.")
    return tips


CHECK = Check(check_id="pr-size", name="PR Size", evaluate=evaluate, remediation=remediation)

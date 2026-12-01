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

"""Branch name check: the source branch matches a pattern and, optionally, carries a ticket."""

from check_pr_requirements.checks.base import Check, code_span, missing_pr_data
from check_pr_requirements.inputs import ActionInputs, normalize_boolean
from check_pr_requirements.regex import compile_user_pattern


def evaluate(inputs: ActionInputs) -> str | None:
    """Fail when the branch does not match branch-pattern or lacks a required ticket."""
    branch = inputs.text("pr-branch")
    if not branch:
        return missing_pr_data("pr-branch")
    pattern_text = inputs.text("branch-pattern")
    ticket_pattern_text = inputs.text("branch-ticket-pattern")
    pattern = compile_user_pattern("branch-pattern", pattern_text)
    ticket_pattern = compile_user_pattern("branch-ticket-pattern", ticket_pattern_text)
    require_ticket = inputs.boolean("branch-require-ticket")

    if not pattern.search(branch):
        return f"branch name '{branch}' does not match pattern '{pattern_text}'"
    if require_ticket and not ticket_pattern.search(branch):
        return (
            f"branch name '{branch}' must include a ticket after the prefix "
            f"(expected pattern '{ticket_pattern_text}', e.g. feature/123-user-login)"
        )
    return None


def remediation(inputs: ActionInputs) -> list[str]:
    """How to fix a failed branch name check."""
    pattern = code_span(inputs.text("branch-pattern"), "-")
    tips = [f"- **Branch Name** — the branch name must match {pattern}, e.g. `feature/add-login`."]
    if normalize_boolean(inputs.text("branch-require-ticket")) == "true":
        ticket_pattern = code_span(inputs.text("branch-ticket-pattern"), "-")
        tips.append(
            f"  - Must include a ticket after the prefix, matching {ticket_pattern}, e.g. `feature/123-add-login`."
        )
    return tips


CHECK = Check(check_id="branch-name", name="Branch Name", evaluate=evaluate, remediation=remediation)

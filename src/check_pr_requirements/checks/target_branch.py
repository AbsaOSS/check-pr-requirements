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

"""Target branch check: the PR targets an allowed branch or the head of the PR below it in a stack."""

from fnmatch import fnmatchcase

from check_pr_requirements.checks.base import Check, code_span, missing_pr_data
from check_pr_requirements.constants import DEFAULT_ALLOWED_TARGET_BRANCHES
from check_pr_requirements.github.stacks import targets_open_pr_in_stack
from check_pr_requirements.inputs import ActionInputs, split_csv


def allowed_target_branches(inputs: ActionInputs) -> str:
    """The allowed list as configured: the explicit input, else the repository default branch, else main,master.

    Trailing newlines (e.g. from a YAML block scalar) are dropped, so messages and tips stay on one line.
    """
    allowed = inputs.text("allowed-target-branches") or inputs.text("repo-default-branch")
    return (allowed or DEFAULT_ALLOWED_TARGET_BRANCHES).rstrip("\n")


def evaluate(inputs: ActionInputs) -> str | None:
    """Fail unless the target matches an allowed glob (where * also matches /) or a stacked PR head."""
    target = inputs.text("target-branch")
    if not target:
        return missing_pr_data("target-branch")
    allow_stacked_prs = inputs.boolean("allow-stacked-prs")
    allowed = allowed_target_branches(inputs)

    if any(fnmatchcase(target, pattern) for pattern in split_csv(allowed)):
        return None
    if allow_stacked_prs and targets_open_pr_in_stack(
        repository=inputs.text("repository"), pr_number=inputs.text("pr-number"), target_branch=target
    ):
        return None
    return f"target branch '{target}' not in allowed list: {allowed}"


def remediation(inputs: ActionInputs) -> list[str]:
    """How to fix a failed target branch check."""
    allowed = code_span(allowed_target_branches(inputs), "main, master")
    return [f"- **Target Branch** — retarget the PR to an allowed branch: {allowed}."]


CHECK = Check(check_id="target-branch", name="Target Branch", evaluate=evaluate, remediation=remediation)

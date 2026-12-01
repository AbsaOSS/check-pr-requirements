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

"""Label check: the PR carries at least one label, or every required label."""

from check_pr_requirements.checks.base import Check, code_span
from check_pr_requirements.inputs import ActionInputs


def evaluate(inputs: ActionInputs) -> str | None:
    """Fail when the PR has no labels or misses a required one (compared ignoring case)."""
    labels = {label.lower() for label in inputs.csv("labels")}
    if not labels:
        return "PR has no labels"
    missing = [required for required in inputs.csv("required-labels") if required.lower() not in labels]
    if missing:
        return f"missing required labels: {' '.join(missing)}"
    return None


def remediation(inputs: ActionInputs) -> list[str]:
    """How to fix a failed label check."""
    required = inputs.text("required-labels")
    if required:
        return [f"- **Label Presence** — add the required label(s): {code_span(required, '-')}."]
    return ["- **Label Presence** — add at least one label to the PR."]


CHECK = Check(check_id="label", name="Label Presence", evaluate=evaluate, remediation=remediation)

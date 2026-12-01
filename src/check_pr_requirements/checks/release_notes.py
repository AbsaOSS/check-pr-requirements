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

"""Release notes check: reports the outcome of the AbsaOSS/release-notes-presence-check step."""

from check_pr_requirements.checks.base import Check, code_span
from check_pr_requirements.inputs import ActionInputs


def evaluate(inputs: ActionInputs) -> str | None:
    """Pass when the external release notes step succeeded."""
    outcome = inputs.text("release-notes-outcome")
    if outcome == "success":
        return None
    if outcome == "failure":
        return "release notes are missing, not a bullet list, or a placeholder (see the release notes step log)"
    return "release notes result unavailable (the release notes step did not run)"


def remediation(inputs: ActionInputs) -> list[str]:
    """How to fix a failed release notes check."""
    tag = code_span(inputs.text("release-notes-tag"), "-")
    tips = [
        f"- **Release Notes** — add a heading matching {tag} followed directly by a bullet list, "
        "e.g. `- Added retry logic`."
    ]
    skip_labels = inputs.text("release-notes-skip-labels")
    if skip_labels:
        tips.append(f"  - If the change needs no release notes, add a label: {code_span(skip_labels, '-')}.")
    return tips


CHECK = Check(check_id="release-notes", name="Release Notes", evaluate=evaluate, remediation=remediation)

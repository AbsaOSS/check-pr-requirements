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

"""Tests for the release notes check."""

import pytest
from support import make_inputs

from check_pr_requirements.checks import release_notes
from check_pr_requirements.inputs import ActionInputs


@pytest.mark.parametrize(
    ("outcome", "expected"),
    [
        ("success", None),
        ("failure", "release notes are missing, not a bullet list, or a placeholder (see the release notes step log)"),
        ("", "release notes result unavailable (the release notes step did not run)"),
        ("skipped", "release notes result unavailable (the release notes step did not run)"),
        ("cancelled", "release notes result unavailable (the release notes step did not run)"),
    ],
)
def test_outcome_of_the_release_notes_step(outcome: str, expected: str | None) -> None:
    assert expected == release_notes.evaluate(make_inputs(release_notes_outcome=outcome))


def test_remediation_with_default_skip_labels() -> None:
    assert [
        "- **Release Notes** — add a heading matching `## [Rr]elease [Nn]otes` followed directly by a bullet list, "
        "e.g. `- Added retry logic`.",
        "  - If the change needs no release notes, add a label: `no RN`.",
    ] == release_notes.remediation(make_inputs())


def test_explicitly_empty_skip_labels_drop_the_skip_tip() -> None:
    inputs = ActionInputs.from_environ({"INPUT_RELEASE_NOTES_SKIP_LABELS": "", "INPUT_RELEASE_NOTES_TAG": "## Notes"})

    assert [
        "- **Release Notes** — add a heading matching `## Notes` followed directly by a bullet list, "
        "e.g. `- Added retry logic`."
    ] == release_notes.remediation(inputs)

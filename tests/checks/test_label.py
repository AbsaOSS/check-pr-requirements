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

"""Tests for the label presence check."""

import pytest
from support import make_inputs

from check_pr_requirements.checks import label


@pytest.mark.parametrize(
    ("labels", "required"),
    [
        ("bug", ""),
        ("bug,enhancement", ""),
        ("bug,enhancement", "bug"),
        ("bug,enhancement,docs", "bug,docs"),
        ("don't merge,bug", "don't merge"),
        ('say "when",bug', 'say "when"'),
        (" bug , docs ", "bug,docs"),
        ("Bug", "bug"),
        ("bug", "BUG"),
        ("bug", " , "),
    ],
)
def test_present_labels_pass(labels: str, required: str) -> None:
    assert label.evaluate(make_inputs(labels=labels, required_labels=required)) is None


@pytest.mark.parametrize("labels", ["", " , ", ","])
def test_no_labels_fails(labels: str) -> None:
    assert "PR has no labels" == label.evaluate(make_inputs(labels=labels, required_labels="bug"))


@pytest.mark.parametrize(
    ("labels", "required", "expected"),
    [
        ("bug", "enhancement", "missing required labels: enhancement"),
        ("bug", "bug,enhancement", "missing required labels: enhancement"),
        ("Bug", "enhancement, needs review", "missing required labels: enhancement needs review"),
    ],
)
def test_missing_required_labels_are_listed(labels: str, required: str, expected: str) -> None:
    assert expected == label.evaluate(make_inputs(labels=labels, required_labels=required))


def test_remediation_names_required_labels() -> None:
    assert ["- **Label Presence** — add the required label(s): `bug,docs`."] == label.remediation(
        make_inputs(required_labels="bug,docs")
    )
    assert ["- **Label Presence** — add at least one label to the PR."] == label.remediation(make_inputs())

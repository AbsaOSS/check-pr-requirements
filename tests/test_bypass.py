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

"""Tests for skip-actors / skip-labels bypass detection."""

import pytest
from support import make_inputs

from check_pr_requirements.bypass import find_bypass
from check_pr_requirements.models import Bypass


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        (
            {"pr-author": "dependabot[bot]", "skip-actors": "dependabot[bot]"},
            Bypass("author", "dependabot[bot]", "skip-actors"),
        ),
        (
            {"pr-author": "Dependabot[bot]", "skip-actors": "dependabot[bot]"},
            Bypass("author", "Dependabot[bot]", "skip-actors"),
        ),
        (
            {"pr-author": "renovate[bot]", "skip-actors": "dependabot[bot], renovate[bot]"},
            Bypass("author", "renovate[bot]", "skip-actors"),
        ),
        (
            {"labels": "automated, skip-checks", "skip-labels": "skip-checks"},
            Bypass("label", "skip-checks", "skip-labels"),
        ),
        ({"labels": "Skip-Checks", "skip-labels": "skip-checks"}, Bypass("label", "skip-checks", "skip-labels")),
        ({"labels": "b,a", "skip-labels": "A,B"}, Bypass("label", "A", "skip-labels")),
        (
            {"pr-author": "bot", "skip-actors": "bot", "labels": "a", "skip-labels": "a"},
            Bypass("author", "bot", "skip-actors"),
        ),
    ],
)
def test_matching_author_or_label_bypasses(values: dict[str, str], expected: Bypass) -> None:
    assert expected == find_bypass(make_inputs(values))


@pytest.mark.parametrize(
    "values",
    [
        {"pr-author": "some-human", "skip-actors": "dependabot[bot]"},
        {"pr-author": "dependabot[bot]", "skip-actors": ""},
        {"pr-author": "", "skip-actors": " , "},
        {"labels": "bug,enhancement", "skip-labels": "skip-checks"},
        {"labels": "skip-checks", "skip-labels": ""},
        {"labels": "", "skip-labels": "skip-checks"},
        {},
    ],
)
def test_no_match_means_no_bypass(values: dict[str, str]) -> None:
    assert find_bypass(make_inputs(values)) is None

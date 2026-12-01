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

"""Tests for the PR size check."""

import pytest
from support import make_inputs

from check_pr_requirements.checks import pr_size
from check_pr_requirements.errors import ConfigError


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ({"files-changed": "5"}, None),
        ({"files-changed": "50"}, None),
        ({"files-changed": "10", "max-files-changed": "100"}, None),
        ({"files-changed": "0"}, None),
        ({"files-changed": "51"}, "PR changes 51 files (maximum 50)"),
        ({"files-changed": "11", "max-files-changed": "10"}, "PR changes 11 files (maximum 10)"),
        ({"files-changed": "999"}, "PR changes 999 files (maximum 50)"),
        ({"files-changed": "08", "max-files-changed": "010"}, None),
        (
            {"files-changed": "123456789012345678901234567890", "max-files-changed": "123456789012345678901234567889"},
            "PR changes 123456789012345678901234567890 files (maximum 123456789012345678901234567889)",
        ),
    ],
)
def test_file_limit_is_inclusive(values: dict[str, str], expected: str | None) -> None:
    assert expected == pr_size.evaluate(make_inputs(values))


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ({"files-changed": "3", "additions": "4000", "deletions": "1000"}, None),
        ({"files-changed": "3", "additions": "300", "deletions": "200", "max-lines-changed": "500"}, None),
        (
            {"files-changed": "3", "additions": "301", "deletions": "200", "max-lines-changed": "500"},
            "PR changes 501 lines (maximum 500)",
        ),
        (
            {"files-changed": "60", "additions": "600", "deletions": "0", "max-lines-changed": "500"},
            "PR changes 60 files (maximum 50); PR changes 600 lines (maximum 500)",
        ),
        (
            {"files-changed": "3", "max-lines-changed": "500"},
            "input 'additions' is empty (run on a pull_request event or pass it explicitly)",
        ),
        (
            {"files-changed": "99", "additions": "1", "max-lines-changed": "500"},
            "input 'deletions' is empty (run on a pull_request event or pass it explicitly)",
        ),
        (
            {"files-changed": "3", "additions": "a", "deletions": "1", "max-lines-changed": "5"},
            "invalid line counts (additions 'a', deletions '1')",
        ),
    ],
)
def test_line_limit(values: dict[str, str], expected: str | None) -> None:
    assert expected == pr_size.evaluate(make_inputs(values))


def test_missing_files_changed_names_the_input() -> None:
    expected = "input 'files-changed' is empty (run on a pull_request event or pass it explicitly)"

    assert expected == pr_size.evaluate(make_inputs(files_changed=""))


@pytest.mark.parametrize(
    ("values", "expected_error"),
    [
        (
            {"files-changed": "5", "max-files-changed": "ten"},
            "input 'max-files-changed' must be a whole number, got 'ten'",
        ),
        ({"files-changed": "many"}, "input 'files-changed' must be a whole number, got 'many'"),
        ({"files-changed": " 5"}, "input 'files-changed' must be a whole number, got ' 5'"),
        (
            {"files-changed": "5", "max-files-changed": "-1"},
            "input 'max-files-changed' must be a whole number, got '-1'",
        ),
        (
            {"files-changed": "3", "additions": "1", "deletions": "1", "max-lines-changed": "lots"},
            "input 'max-lines-changed' must be a whole number, got 'lots'",
        ),
        (
            {"files-changed": "99", "additions": "1", "deletions": "1", "max-lines-changed": "lots"},
            "input 'max-lines-changed' must be a whole number, got 'lots'",
        ),
    ],
)
def test_configuration_errors(values: dict[str, str], expected_error: str) -> None:
    with pytest.raises(ConfigError) as error:
        pr_size.evaluate(make_inputs(values))

    assert expected_error == str(error.value)


def test_remediation_mentions_both_limits() -> None:
    assert [
        "- **PR Size** — keep changed files at or below `20`; split larger changes into smaller PRs.",
        "  - Keep changed lines (additions + deletions) at or below `400`.",
    ] == pr_size.remediation(make_inputs(max_files_changed="20", max_lines_changed="400"))

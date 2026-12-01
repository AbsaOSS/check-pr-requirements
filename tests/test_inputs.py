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

"""Tests for reading and parsing the action inputs."""

import pytest

from check_pr_requirements.errors import ConfigError
from check_pr_requirements.inputs import ActionInputs, parse_boolean, parse_whole_number, split_csv


def test_unset_input_uses_the_default() -> None:
    assert "conventional" == ActionInputs.from_environ({}).text("title-formats")


def test_empty_input_uses_the_default() -> None:
    assert "50" == ActionInputs.from_environ({"INPUT_MAX_FILES_CHANGED": ""}).text("max-files-changed")


def test_set_input_overrides_the_default() -> None:
    assert "7" == ActionInputs.from_environ({"INPUT_MAX_FILES_CHANGED": "7"}).text("max-files-changed")


def test_release_notes_skip_labels_unset_uses_the_default() -> None:
    assert "no RN" == ActionInputs.from_environ({}).text("release-notes-skip-labels")


def test_release_notes_skip_labels_explicitly_empty_stays_empty() -> None:
    inputs = ActionInputs.from_environ({"INPUT_RELEASE_NOTES_SKIP_LABELS": ""})

    assert "" == inputs.text("release-notes-skip-labels")


def test_repository_comes_from_github_repository() -> None:
    assert "org/repo" == ActionInputs.from_environ({"GITHUB_REPOSITORY": "org/repo"}).text("repository")


def test_unknown_input_name_is_a_programming_error() -> None:
    with pytest.raises(KeyError):
        ActionInputs.from_environ({}).text("no-such-input")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("a,b", ["a", "b"]),
        (" a , b ", ["a", "b"]),
        ("a,,b,", ["a", "b"]),
        (" , ", []),
        ("", []),
        ("\ta\r,b\x0b", ["a", "b"]),
        ('say "when",don\'t', ['say "when"', "don't"]),
        ("a,b\nc,d", ["a", "b"]),
    ],
)
def test_split_csv(value: str, expected: list[str]) -> None:
    assert expected == split_csv(value)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("true", True), ("TRUE", True), ("True", True), ("false", False), ("FaLsE", False), ("true\n", True)],
)
def test_parse_boolean(value: str, expected: bool) -> None:
    assert expected == parse_boolean("check-title", value)


@pytest.mark.parametrize("value", ["yes", "1", "", " true", "tru"])
def test_parse_boolean_rejects_other_values(value: str) -> None:
    with pytest.raises(ConfigError) as error:
        parse_boolean("check-title", value)

    assert f"input 'check-title' must be true or false, got '{value}'" == str(error.value)


@pytest.mark.parametrize(("value", "expected"), [("0", 0), ("42", 42), ("007", 7), ("9" * 30, int("9" * 30))])
def test_parse_whole_number(value: str, expected: int) -> None:
    assert expected == parse_whole_number("max-files-changed", value)


@pytest.mark.parametrize("value", ["", "-1", "+1", "1.0", " 1", "1 ", "1\n", "١٢", "²", "ten"])
def test_parse_whole_number_accepts_ascii_digits_only(value: str) -> None:
    with pytest.raises(ConfigError) as error:
        parse_whole_number("max-files-changed", value)

    assert f"input 'max-files-changed' must be a whole number, got '{value}'" == str(error.value)


def test_inputs_accessors() -> None:
    inputs = ActionInputs.from_environ(
        {
            "INPUT_LABELS": "a, b",
            "INPUT_CHECK_LABEL": "TRUE",
            "INPUT_MAX_LINES_CHANGED": "12",
            "INPUT_ANNOTATIONS": "False",
        }
    )

    assert ["a", "b"] == inputs.csv("labels")
    assert inputs.boolean("check-label")
    assert 12 == inputs.whole_number("max-lines-changed")
    assert inputs.is_exactly("annotations", "false")

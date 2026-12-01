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

"""Tests for compiling user-supplied regular expressions."""

import pytest

from check_pr_requirements.errors import ConfigError
from check_pr_requirements.regex import compile_user_pattern


@pytest.mark.parametrize(
    ("posix_class", "matching", "not_matching"),
    [
        ("alnum", "a5Z", "_-"),
        ("alpha", "aZ", "5_"),
        ("blank", " \t", "\na"),
        ("cntrl", "\x00\x1f\x7f", "a "),
        ("digit", "059", "a"),
        ("graph", "!~a", " "),
        ("lower", "az", "AZ"),
        ("print", " ~a", "\t"),
        ("punct", "!/:@[`{~\\]", "a0 "),
        ("space", " \t\n\r\f\v", "a"),
        ("upper", "AZ", "az"),
        ("xdigit", "09afAF", "gG"),
    ],
)
def test_posix_bracket_classes_keep_working(posix_class: str, matching: str, not_matching: str) -> None:
    pattern = compile_user_pattern("branch-pattern", f"^[[:{posix_class}:]]$")

    assert all(pattern.search(character) for character in matching)
    assert not any(pattern.search(character) for character in not_matching)


@pytest.mark.parametrize(
    ("pattern", "text", "matches"),
    [
        ("^[[:alpha:]_-]+$", "a_b-c", True),
        ("^[[:alpha:]_-]+$", "a.b", False),
        ("^[^[:digit:]]+$", "abc", True),
        ("^[^[:digit:]]+$", "a1", False),
        ("^[][:digit:]]+$", "]1]", True),
        ("^[[:upper:][:digit:]]+-", "AB12-x", True),
        (r"^\[[[:upper:]]+\]", "[ABC] title", True),
        (r"\[:digit:\]", "[:digit:]", True),
        ("^feature/[0-9]+-", "feature/12-x", True),
        (r"^[\][:digit:]]+$", "]7", True),
        (r"^[\][:digit:]]+$", "a", False),
    ],
)
def test_posix_classes_inside_larger_bracket_expressions(pattern: str, text: str, matches: bool) -> None:
    assert matches == bool(compile_user_pattern("title-pattern", pattern).search(text))


def test_pattern_is_searched_unanchored() -> None:
    assert compile_user_pattern("title-pattern", "JIRA-[0-9]+").search("fix JIRA-42 now")


@pytest.mark.parametrize("pattern", ["([", "(", "[[:nope:]]", "a{2,1}", "*a"])
def test_invalid_pattern_is_a_config_error_naming_the_input(pattern: str) -> None:
    with pytest.raises(ConfigError) as error:
        compile_user_pattern("branch-pattern", pattern)

    assert f"input 'branch-pattern' is not a valid regular expression: '{pattern}'" == str(error.value)

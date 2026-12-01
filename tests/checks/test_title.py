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

"""Tests for the PR title check."""

import re

import pytest
from support import make_inputs

from check_pr_requirements.checks import title
from check_pr_requirements.errors import ConfigError


@pytest.mark.parametrize(
    "pr_title",
    [
        "feat: add login page",
        "fix(auth): resolve token expiry",
        "feat!: breaking change",
        "feat(api)!: breaking with scope",
        "docs: update README",
        "chore: bump dependencies",
        "refactor(core): simplify parser",
        "build: update Dockerfile",
        "ci: add workflow",
        "perf: optimize query",
        "test: add unit tests",
        "revert: undo last commit",
        "style: format code",
        "feat: add login page 🚀",
        "feat: add `foo` helper",
        "feat: first line\nsecond line",
    ],
)
def test_conventional_title_with_default_types_passes(pr_title: str) -> None:
    assert title.evaluate(make_inputs(pr_title=pr_title)) is None


@pytest.mark.parametrize(
    ("pr_title", "reason"),
    [
        ("Add login page", "expected 'type(scope): description'"),
        ("feat:", "expected 'type(scope): description'"),
        ("feat:missing space", "expected 'type(scope): description'"),
        ("feature: add thing", "type 'feature' is not allowed"),
        ("   ", "expected 'type(scope): description'"),
        ("Feat: something", "type 'Feat' is not allowed"),
        ("something feat: desc", "expected 'type(scope): description'"),
        ("feat(): something", "expected 'type(scope): description'"),
    ],
)
def test_invalid_conventional_title_fails_with_reason(pr_title: str, reason: str) -> None:
    message = title.evaluate(make_inputs(pr_title=pr_title))

    assert message is not None
    assert reason in message


def test_empty_title_names_the_missing_input() -> None:
    expected = "input 'pr-title' is empty (run on a pull_request event or pass it explicitly)"

    assert expected == title.evaluate(make_inputs(pr_title=""))


def test_failure_message_names_title_formats_and_reason() -> None:
    expected = (
        "title 'Feat: add login' does not match any allowed format: conventional "
        "(conventional: type 'Feat' is not allowed "
        "(allowed: feat,fix,docs,style,refactor,perf,test,build,ci,chore,revert))"
    )

    assert expected == title.evaluate(make_inputs(pr_title="Feat: add login"))


@pytest.mark.parametrize(
    ("pr_title", "types", "passes"),
    [
        ("feat: something", "fix,docs", False),
        ("fix: something", "fix,docs", True),
        ("docs: something", "fix,docs", True),
        ("fix: something", "fix, docs", True),
        ("feat: something", "fe.t", False),
        ("feat: something", "feat.*", False),
        ("feat: something", "feat", True),
        ("feat: something", "", True),
    ],
)
def test_custom_types_are_compared_as_plain_strings(pr_title: str, types: str, passes: bool) -> None:
    result = title.evaluate(make_inputs(pr_title=pr_title, title_types=types))

    assert passes == (result is None)


@pytest.mark.parametrize(
    ("pr_title", "scopes", "passes"),
    [
        ("feat(api): something", "api,web", True),
        ("feat(db): something", "api,web", False),
        ("feat: something", "api,web", True),
        ("feat(web): something", "api, web", True),
        ("feat(a.*): something", "a.*", True),
        ("feat(ab): something", "a.*", False),
    ],
)
def test_scopes_restrict_only_titles_with_a_scope(pr_title: str, scopes: str, passes: bool) -> None:
    result = title.evaluate(make_inputs(pr_title=pr_title, title_scopes=scopes))

    assert passes == (result is None)


def test_disallowed_scope_is_explained() -> None:
    message = title.evaluate(make_inputs(pr_title="feat(web): add login", title_scopes="api,ui"))

    assert message is not None
    assert "scope 'web' is not allowed (allowed: api,ui)" in message


@pytest.mark.parametrize(
    ("formats", "pr_title", "passes"),
    [
        ("issue-number", "#123: Fix login error", True),
        ("issue-number", "123 - Fix login error", True),
        ("issue-number", "feat: add login", False),
        ("issue-number", "#123:no space", False),
        ("conventional,issue-number", "#123: Fix login", True),
        ("conventional,issue-number", "feat: add login", True),
        ("conventional,issue-number", "random title", False),
        ("", "feat: add login", True),
    ],
)
def test_title_passes_when_any_format_matches(formats: str, pr_title: str, passes: bool) -> None:
    result = title.evaluate(make_inputs(pr_title=pr_title, title_formats=formats))

    assert passes == (result is None)


def test_issue_number_failure_has_no_conventional_reason() -> None:
    expected = "title 'random' does not match any allowed format: issue-number"

    assert expected == title.evaluate(make_inputs(pr_title="random", title_formats="issue-number"))


def test_multi_format_failure_lists_formats_and_conventional_reason() -> None:
    message = title.evaluate(make_inputs(pr_title="random title", title_formats="issue-number, conventional"))

    assert (
        "title 'random title' does not match any allowed format: issue-number conventional "
        "(conventional: expected 'type(scope): description')"
    ) == message


@pytest.mark.parametrize(
    ("pattern", "pr_title", "passes"),
    [
        ("^JIRA-[0-9]+ .+", "JIRA-42 fix the thing", True),
        ("^JIRA-[0-9]+ .+", "fix the thing", False),
        (r"^\[[A-Z]+-[0-9]+\] .+", "[PROJ-123] Title", True),
        ("JIRA", "fix JIRA-1", True),
        ("^[[:upper:]]+-[[:digit:]]+ ", "ABC-12 x", True),
        ("^[[:upper:]]+-[[:digit:]]+ ", "abc-12 x", False),
    ],
)
def test_custom_pattern_is_searched_in_the_title(pattern: str, pr_title: str, passes: bool) -> None:
    result = title.evaluate(make_inputs(pr_title=pr_title, title_formats="custom", title_pattern=pattern))

    assert passes == (result is None)


@pytest.mark.parametrize(
    ("values", "expected_error"),
    [
        (
            {"title-formats": "custom", "title-pattern": ""},
            "title format 'custom' requires input 'title-pattern' to be set",
        ),
        (
            {"title-formats": "conventional,custom", "title-pattern": ""},
            "title format 'custom' requires input 'title-pattern' to be set",
        ),
        (
            {"title-formats": "bogus"},
            "unknown title format 'bogus' in input 'title-formats' (allowed: conventional, issue-number, custom)",
        ),
        (
            {"title-formats": "conventional,semantic"},
            "unknown title format 'semantic' in input 'title-formats' (allowed: conventional, issue-number, custom)",
        ),
        ({"title-formats": " , "}, "input 'title-formats' is empty"),
        (
            {"title-formats": "custom", "title-pattern": "(["},
            "input 'title-pattern' is not a valid regular expression: '(['",
        ),
        ({"title-max-length": "x"}, "input 'title-max-length' must be a whole number, got 'x'"),
        ({"title-formats": "bogus", "title-max-length": "0"}, "unknown title format 'bogus'"),
        ({"title-require-scope": "yes"}, "input 'title-require-scope' must be true or false, got 'yes'"),
    ],
)
def test_configuration_error_is_not_masked_by_a_matching_title(values: dict[str, str], expected_error: str) -> None:
    inputs = make_inputs({"pr-title": "feat: a title that matches the conventional format", **values})

    with pytest.raises(ConfigError, match="^" + re.escape(expected_error)):
        title.evaluate(inputs)


def test_require_scope_explains_missing_scope() -> None:
    message = title.evaluate(make_inputs(pr_title="feat: add login", title_require_scope="true"))

    assert message is not None
    assert "a scope is required, e.g. 'feat(api): ...'" in message


@pytest.mark.parametrize(
    ("pr_title", "require_scope", "passes"),
    [
        ("feat(auth): add login", "true", True),
        ("feat(auth)!: add login", "TRUE", True),
        ("feat!: add login", "true", False),
        ("feat: add login", "false", True),
        ("feat: add login", "FALSE", True),
    ],
)
def test_require_scope(pr_title: str, require_scope: str, passes: bool) -> None:
    result = title.evaluate(make_inputs(pr_title=pr_title, title_require_scope=require_scope))

    assert passes == (result is None)


@pytest.mark.parametrize(
    ("pr_title", "max_length", "expected"),
    [
        ("feat: add a very long login flow description", "20", "title is 44 characters (maximum 20)"),
        ("feat: add login", "15", None),
        ("feat: add login!", "15", "title is 16 characters (maximum 15)"),
        ("feat: žluťoučký kůň", "19", None),
        ("feat: žluťoučký kůň", "18", "title is 19 characters (maximum 18)"),
    ],
)
def test_max_length_counts_characters_and_is_inclusive(pr_title: str, max_length: str, expected: str | None) -> None:
    assert expected == title.evaluate(make_inputs(pr_title=pr_title, title_max_length=max_length))


def test_remediation_reflects_configured_types_and_rules() -> None:
    inputs = make_inputs(title_types="wibble,wobble", title_require_scope="true", title_max_length="72")

    assert [
        "- **PR Title** — the title must match one of these formats: `conventional`.",
        "  - Allowed conventional types: `wibble,wobble`.",
        "  - A scope is required, e.g. `feat(api): add retry logic`.",
        "  - ✅ `feat: add retry logic`",
        "  - ❌ `added retry logic`",
        "  - Keep the title at or below `72` characters.",
    ] == title.remediation(inputs)


def test_remediation_for_non_conventional_formats_omits_type_hints() -> None:
    inputs = make_inputs(title_formats="issue-number")

    assert ["- **PR Title** — the title must match one of these formats: `issue-number`."] == title.remediation(inputs)


def test_remediation_strips_backticks_from_configured_values() -> None:
    lines = title.remediation(make_inputs(title_types="a`b\nc"))

    assert "  - Allowed conventional types: `ab c`." in lines

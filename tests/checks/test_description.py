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

"""Tests for the PR description check."""

import pytest
from support import make_inputs

from check_pr_requirements.checks import description
from check_pr_requirements.errors import ConfigError

TEMPLATE = "## Overview\n<!-- Describe your change here please -->\n\n## Release Notes\n<!-- - Added X -->\n"
LARGE_FILLER = "x" * 130_000


@pytest.mark.parametrize(
    ("body", "min_length"),
    [
        ("This is a valid PR description with enough content.", ""),
        ("Short but enough text here", "10"),
        ("-" * 100, ""),
        ("\n\n\nActual content here that is long enough\n\n", ""),
        ("This has pipes | in | it and that is fine for description", ""),
        ("x", "1"),
        ("-n", "1"),
        ("\n\n", "0"),
        ("žluťoučký kůň úpěl ďábelské ódy", "31"),
    ],
)
def test_long_enough_description_passes(body: str, min_length: str) -> None:
    assert description.evaluate(make_inputs(pr_body=body, description_min_length=min_length)) is None


@pytest.mark.parametrize(
    ("body", "min_length", "expected"),
    [
        ("", "", "PR description is empty"),
        ("Too short", "", "PR description too short (9 chars, minimum 20)"),
        ("abc", "10", "PR description too short (3 chars, minimum 10)"),
        ("   ", "", "PR description too short (0 chars, minimum 20)"),
        ("\n\n\n\n", "", "PR description too short (0 chars, minimum 20)"),
        ("\n\n\nshort\n\n", "6", "PR description too short (5 chars, minimum 6)"),
        ("žluťoučký kůň úpěl ďábelské ódy", "32", "PR description too short (31 chars, minimum 32)"),
    ],
)
def test_empty_or_short_description_fails(body: str, min_length: str, expected: str) -> None:
    assert expected == description.evaluate(make_inputs(pr_body=body, description_min_length=min_length))


def test_inner_whitespace_counts_toward_length() -> None:
    assert description.evaluate(make_inputs(pr_body="  a   b  ", description_min_length="5")) is None


FULLWIDTH_DIGIT_FIVE = "\uff15"


@pytest.mark.parametrize("min_length", ["abc", "-1", "1.5", " 5", FULLWIDTH_DIGIT_FIVE])
def test_invalid_min_length_is_a_config_error(min_length: str) -> None:
    inputs = make_inputs(pr_body="A valid description body here", description_min_length=min_length)

    with pytest.raises(
        ConfigError, match=f"^input 'description-min-length' must be a whole number, got '{min_length}'$"
    ):
        description.evaluate(inputs)


def test_all_required_sections_present_passes() -> None:
    inputs = make_inputs(
        pr_body="## Overview\nSome change description here\n## Release Notes\n- Fixed a thing",
        description_required_sections="## Overview,## Release Notes",
    )

    assert description.evaluate(inputs) is None


def test_missing_sections_are_listed() -> None:
    inputs = make_inputs(
        pr_body="Some change description, without any section at all",
        description_required_sections="## Overview, ## Release Notes",
    )

    assert "PR description missing required sections: ## Overview ## Release Notes" == description.evaluate(inputs)


def test_untouched_template_passes_by_default() -> None:
    inputs = make_inputs(pr_body=TEMPLATE, description_required_sections="## Overview,## Release Notes")

    assert description.evaluate(inputs) is None


def test_template_comments_count_toward_length_by_default() -> None:
    assert description.evaluate(make_inputs(pr_body=TEMPLATE, description_min_length="40")) is None


def test_ignored_comments_do_not_count_toward_length() -> None:
    inputs = make_inputs(pr_body=TEMPLATE, description_min_length="40", description_ignore_comments="true")

    assert "PR description too short (30 chars, minimum 40)" == description.evaluate(inputs)


@pytest.mark.parametrize("body", ["<!-- only a comment -->\n\n", "<!-- a -->\n<!-- b -->"])
def test_comment_only_body_is_empty_when_comments_are_ignored(body: str) -> None:
    inputs = make_inputs(pr_body=body, description_ignore_comments="TRUE", description_min_length="0")

    assert "PR description is empty" == description.evaluate(inputs)


def test_unclosed_comment_hides_only_what_follows_it() -> None:
    inputs = make_inputs(
        pr_body="Real text before <!-- unclosed comment hides the rest",
        description_ignore_comments="true",
        description_min_length="10",
    )

    assert description.evaluate(inputs) is None


def test_unclosed_comment_hides_the_rest_of_the_body() -> None:
    inputs = make_inputs(
        pr_body="Short <!-- the rest is hidden from the length check", description_ignore_comments="true"
    )

    assert "PR description too short (5 chars, minimum 20)" == description.evaluate(inputs)


def test_heading_inside_a_comment_counts_as_present_by_default() -> None:
    inputs = make_inputs(
        pr_body="<!-- ## Overview -->\nlong enough body text", description_required_sections="## Overview"
    )

    assert description.evaluate(inputs) is None


def test_heading_inside_a_comment_is_missing_when_comments_are_ignored() -> None:
    inputs = make_inputs(
        pr_body="<!-- ## Overview -->\nlong enough body text",
        description_required_sections="## Overview",
        description_ignore_comments="true",
    )

    assert "PR description missing required sections: ## Overview" == description.evaluate(inputs)


def test_empty_template_sections_are_reported() -> None:
    inputs = make_inputs(
        pr_body=TEMPLATE,
        description_required_sections="## Overview,## Release Notes",
        description_require_section_content="true",
    )

    assert "PR description sections without content: ## Overview ## Release Notes" == description.evaluate(inputs)


@pytest.mark.parametrize(
    ("body", "sections"),
    [
        ("## Overview\nAdds the login flow.\n\n## Release Notes\n### Added\n- Login\n", "## Overview,## Release Notes"),
        ("## Overview\r\nAdds the login flow for users.\r\n", "## Overview"),
        ("## Overview, see below\n  ## OVERVIEW  \nAdds the login flow for users.", "## Overview"),
        ("Overview\nsome text under it, long enough", "Overview"),
    ],
)
def test_filled_sections_pass_the_content_rule(body: str, sections: str) -> None:
    inputs = make_inputs(
        pr_body=body,
        description_required_sections=sections,
        description_require_section_content="true",
        description_min_length="1",
    )

    assert description.evaluate(inputs) is None


@pytest.mark.parametrize(
    ("body", "sections", "expected_empty"),
    [
        ("See ## Release Notes below\n## Release Notes\n", "## Release Notes", "## Release Notes"),
        ("### Release Notes\nSome text that is long enough\n", "## Release Notes", "## Release Notes"),
        ("Overview\n# Next\ntext long enough here", "Overview", "Overview"),
        ("## A\n<!-- hint -->\n## B\nmore text long enough", "## A,## B", "## A"),
        ("## A\n\n   \n## B\nmore text long enough", "## A,## B", "## A"),
        ("## A\n\n## A\ncontent under the second heading", "## A", "## A"),
        ("# A\n## Sub\n# B\nmore text long enough", "# B,## Sub", "## Sub"),
    ],
)
def test_sections_without_content_are_reported(body: str, sections: str, expected_empty: str) -> None:
    inputs = make_inputs(
        pr_body=body,
        description_required_sections=sections,
        description_require_section_content="true",
        description_min_length="1",
    )

    assert f"PR description sections without content: {expected_empty}" == description.evaluate(inputs)


def test_section_presence_stays_case_sensitive() -> None:
    inputs = make_inputs(
        pr_body="## overview\r\nAdds the login flow for users.\r\n",
        description_required_sections="## Overview",
        description_require_section_content="true",
    )

    assert "PR description missing required sections: ## Overview" == description.evaluate(inputs)


def test_missing_sections_are_reported_before_empty_ones() -> None:
    inputs = make_inputs(
        pr_body="## A\n## B is not here, but this is long enough",
        description_required_sections="## A,## C",
        description_require_section_content="true",
    )

    assert "PR description missing required sections: ## C" == description.evaluate(inputs)


def test_deeper_sub_heading_counts_as_content() -> None:
    inputs = make_inputs(
        pr_body="## Release Notes\n### Added\n## Next",
        description_required_sections="## Release Notes",
        description_require_section_content="true",
        description_min_length="1",
    )

    assert description.evaluate(inputs) is None


def test_large_body_with_required_section_near_the_top_passes() -> None:
    inputs = make_inputs(pr_body="## Overview\n" + LARGE_FILLER, description_required_sections="## Overview")

    assert description.evaluate(inputs) is None


@pytest.mark.parametrize(
    "values",
    [
        {"description-ignore-comments": "maybe"},
        {"description-require-section-content": "maybe"},
        {"description-require-section-content": "maybe", "description-required-sections": "## Missing"},
    ],
)
def test_invalid_boolean_is_a_config_error_even_when_the_check_would_pass(values: dict[str, str]) -> None:
    inputs = make_inputs({"pr-body": "## Missing is not a heading, but long enough", **values})

    with pytest.raises(ConfigError, match="must be true or false, got 'maybe'"):
        description.evaluate(inputs)


def test_remediation_reflects_configuration() -> None:
    inputs = make_inputs(
        description_min_length="40",
        description_required_sections="## Overview",
        description_ignore_comments="true",
        description_require_section_content="TRUE",
    )

    assert [
        "- **PR Description** — write a description of at least `40` characters.",
        "  - Required sections: `## Overview`.",
        "  - Template comments (`<!-- ... -->`) do not count; replace them with your own text.",
        "  - Write some text under each required section heading.",
    ] == description.remediation(inputs)


def test_default_remediation() -> None:
    expected = ["- **PR Description** — write a description of at least `20` characters."]

    assert expected == description.remediation(make_inputs())

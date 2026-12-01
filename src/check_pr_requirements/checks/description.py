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

"""PR description check: presence, minimum length, required sections and their content."""

import re
from dataclasses import dataclass

from check_pr_requirements.checks.base import Check, code_span
from check_pr_requirements.constants import POSIX_WHITESPACE
from check_pr_requirements.inputs import ActionInputs, normalize_boolean

_HEADING = re.compile(r"(#{1,6})[ \t\n\r\f\v]")


@dataclass(frozen=True)
class DescriptionRules:
    """Validated description configuration."""

    min_length: int
    required_sections: tuple[str, ...]
    ignore_comments: bool
    require_section_content: bool


def load_rules(inputs: ActionInputs) -> DescriptionRules:
    """Validate the description configuration; raises ConfigError when an input is invalid."""
    return DescriptionRules(
        min_length=inputs.whole_number("description-min-length"),
        required_sections=tuple(inputs.csv("description-required-sections")),
        ignore_comments=inputs.boolean("description-ignore-comments"),
        require_section_content=inputs.boolean("description-require-section-content"),
    )


def strip_html_comments(text: str) -> str:
    """Remove <!-- ... --> comments; an unclosed comment hides the rest, as it does when rendered."""
    kept: list[str] = []
    remaining = text
    while "<!--" in remaining:
        before, _, remaining = remaining.partition("<!--")
        kept.append(before)
        _, closed, after = remaining.partition("-->")
        remaining = after if closed else ""
    kept.append(remaining)
    return "".join(kept)


def _heading_level(line: str) -> int:
    heading = _HEADING.match(line)
    return len(heading.group(1)) if heading else 0


def section_has_content(body: str, heading: str) -> bool:
    """Whether a line equal to the heading (ignoring case and surrounding whitespace) has text under it.

    The section ends at the next heading of the same or a higher level; a deeper sub-heading counts as
    content. When the heading itself is not a markdown heading, any heading ends the section.
    """
    wanted = heading.strip(POSIX_WHITESPACE).lower()
    section_level = _heading_level(wanted)
    in_section = False
    for raw_line in strip_html_comments(body).split("\n"):
        line = raw_line.removesuffix("\r")
        if not in_section:
            in_section = line.strip(POSIX_WHITESPACE).lower() == wanted
            continue
        line_level = _heading_level(line)
        if line_level and (not section_level or line_level <= section_level):
            return False
        if line.strip(POSIX_WHITESPACE):
            return True
    return False


def _sections_failure(body: str, rules: DescriptionRules) -> str | None:
    missing = [section for section in rules.required_sections if section not in body]
    if missing:
        return f"PR description missing required sections: {' '.join(missing)}"
    if not rules.require_section_content:
        return None
    empty = [section for section in rules.required_sections if not section_has_content(body, section)]
    if empty:
        return f"PR description sections without content: {' '.join(empty)}"
    return None


def evaluate(inputs: ActionInputs) -> str | None:
    """Fail when the description is empty, too short or lacks a required section."""
    rules = load_rules(inputs)
    body = inputs.text("pr-body")
    if rules.ignore_comments:
        # Trailing newlines left behind by removed comments do not count as content.
        body = strip_html_comments(body).rstrip("\n")
    if not body:
        return "PR description is empty"
    length = len(body.strip(POSIX_WHITESPACE))
    if length < rules.min_length:
        return f"PR description too short ({length} chars, minimum {rules.min_length})"
    return _sections_failure(body, rules)


def remediation(inputs: ActionInputs) -> list[str]:
    """How to fix a failed description check."""
    min_length = code_span(inputs.text("description-min-length"), "20")
    tips = [f"- **PR Description** — write a description of at least {min_length} characters."]
    sections = inputs.text("description-required-sections")
    if sections:
        tips.append(f"  - Required sections: {code_span(sections, '-')}.")
    if normalize_boolean(inputs.text("description-ignore-comments")) == "true":
        tips.append("  - Template comments (`<!-- ... -->`) do not count; replace them with your own text.")
    if normalize_boolean(inputs.text("description-require-section-content")) == "true":
        tips.append("  - Write some text under each required section heading.")
    return tips


CHECK = Check(check_id="description", name="PR Description", evaluate=evaluate, remediation=remediation)

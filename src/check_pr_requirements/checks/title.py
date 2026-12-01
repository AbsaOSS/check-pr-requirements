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

"""PR title check: conventional commits, issue-number prefix or a custom pattern."""

import re
from dataclasses import dataclass

from check_pr_requirements.checks.base import Check, code_span, missing_pr_data
from check_pr_requirements.errors import ConfigError
from check_pr_requirements.inputs import ActionInputs, normalize_boolean, split_csv
from check_pr_requirements.regex import compile_user_pattern

KNOWN_FORMATS = ("conventional", "issue-number", "custom")

# Fixed shape; the captured type and scope are compared as plain strings, so user input never
# becomes part of a regular expression.
_CONVENTIONAL_SHAPE = re.compile(r"([^()!: \t\n\r\f\v]+)(?:\(([^)]+)\))?!?: .+", re.DOTALL)
_ISSUE_NUMBER_SHAPES = (
    re.compile(r"#[0-9]+: .+", re.DOTALL),
    re.compile(r"[0-9]+ - .+", re.DOTALL),
)


@dataclass(frozen=True)
class TitleRules:
    """Validated title configuration."""

    formats: tuple[str, ...]
    types: str
    scopes: str
    custom_pattern: re.Pattern[str] | None
    require_scope: bool
    max_length: int | None


def load_rules(inputs: ActionInputs) -> TitleRules:
    """Validate the whole title configuration, so a format that matches early cannot mask a broken one.

    Raises:
        ConfigError: Any title input is invalid.
    """
    formats = tuple(inputs.csv("title-formats"))
    if not formats:
        raise ConfigError("input 'title-formats' is empty")
    max_length = inputs.whole_number("title-max-length") if inputs.text("title-max-length") else None
    custom_pattern = None
    for title_format in formats:
        if title_format not in KNOWN_FORMATS:
            raise ConfigError(
                f"unknown title format '{title_format}' in input 'title-formats' "
                "(allowed: conventional, issue-number, custom)"
            )
        if title_format == "custom":
            custom_pattern = _custom_pattern(inputs)
    return TitleRules(
        formats=formats,
        types=inputs.text("title-types"),
        scopes=inputs.text("title-scopes"),
        custom_pattern=custom_pattern,
        require_scope=inputs.boolean("title-require-scope"),
        max_length=max_length,
    )


def _custom_pattern(inputs: ActionInputs) -> re.Pattern[str]:
    pattern = inputs.text("title-pattern")
    if not pattern:
        raise ConfigError("title format 'custom' requires input 'title-pattern' to be set")
    return compile_user_pattern("title-pattern", pattern)


def conventional_mismatch(title: str, rules: TitleRules) -> str | None:
    """Why the title is not an allowed conventional commit title, or None when it is."""
    shape = _CONVENTIONAL_SHAPE.match(title)
    if not shape:
        return "expected 'type(scope): description'"
    title_type, title_scope = shape.group(1), shape.group(2) or ""
    if title_type not in split_csv(rules.types):
        return f"type '{title_type}' is not allowed (allowed: {rules.types})"
    if not title_scope and rules.require_scope:
        return f"a scope is required, e.g. '{title_type}(api): ...'"
    allowed_scopes = split_csv(rules.scopes)
    if rules.scopes and title_scope and title_scope not in allowed_scopes:
        return f"scope '{title_scope}' is not allowed (allowed: {rules.scopes})"
    return None


def _matches_pattern_format(title_format: str, title: str, rules: TitleRules) -> bool:
    if title_format == "issue-number":
        return any(shape.match(title) for shape in _ISSUE_NUMBER_SHAPES)
    return bool(rules.custom_pattern and rules.custom_pattern.search(title))


def evaluate(inputs: ActionInputs) -> str | None:
    """Fail unless the title matches at least one allowed format."""
    title = inputs.text("pr-title")
    if not title:
        return missing_pr_data("pr-title")
    rules = load_rules(inputs)
    if rules.max_length is not None and len(title) > rules.max_length:
        return f"title is {len(title)} characters (maximum {rules.max_length})"

    conventional_reason = None
    for title_format in rules.formats:
        if title_format == "conventional":
            conventional_reason = conventional_mismatch(title, rules)
            if conventional_reason is None:
                return None
        elif _matches_pattern_format(title_format, title, rules):
            return None

    message = f"title '{title}' does not match any allowed format: {' '.join(rules.formats)}"
    if conventional_reason:
        message += f" (conventional: {conventional_reason})"
    return message


def remediation(inputs: ActionInputs) -> list[str]:
    """How to fix a failed title check."""
    formats = inputs.text("title-formats")
    tips = [f"- **PR Title** — the title must match one of these formats: {code_span(formats, 'conventional')}."]
    if ",conventional," in f",{formats},":
        tips.append(f"  - Allowed conventional types: {code_span(inputs.text('title-types'), 'feat, fix, ...')}.")
        if normalize_boolean(inputs.text("title-require-scope")) == "true":
            tips.append("  - A scope is required, e.g. `feat(api): add retry logic`.")
        tips.append("  - ✅ `feat: add retry logic`")
        tips.append("  - ❌ `added retry logic`")
    max_length = inputs.text("title-max-length")
    if max_length:
        tips.append(f"  - Keep the title at or below {code_span(max_length, '-')} characters.")
    return tips


CHECK = Check(check_id="title", name="PR Title", evaluate=evaluate, remediation=remediation)

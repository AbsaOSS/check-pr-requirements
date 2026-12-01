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

"""Action inputs: the declarative input table and the immutable, typed view the checks read."""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from check_pr_requirements import constants
from check_pr_requirements.errors import ConfigError

_WHOLE_NUMBER = re.compile(r"[0-9]+")


@dataclass(frozen=True)
class InputSpec:
    """One input the action reads from the environment."""

    name: str
    default: str = ""
    env_var: str = ""
    keep_explicit_empty: bool = False

    @property
    def environment_variable(self) -> str:
        """Environment variable carrying the input, e.g. INPUT_PR_TITLE for pr-title."""
        return self.env_var or "INPUT_" + self.name.upper().replace("-", "_")


INPUT_SPECS: tuple[InputSpec, ...] = (
    InputSpec("pr-title"),
    InputSpec("pr-body"),
    InputSpec("pr-branch"),
    InputSpec("pr-number"),
    InputSpec("target-branch"),
    InputSpec("files-changed"),
    InputSpec("additions"),
    InputSpec("deletions"),
    InputSpec("labels"),
    InputSpec("pr-author"),
    InputSpec("check-title", "true"),
    InputSpec("check-description", "true"),
    InputSpec("check-issue-reference", "true"),
    InputSpec("check-release-notes", "false"),
    InputSpec("check-branch-name", "false"),
    InputSpec("check-pr-size", "false"),
    InputSpec("check-label", "false"),
    InputSpec("check-target-branch", "false"),
    InputSpec("title-formats", constants.DEFAULT_TITLE_FORMATS),
    InputSpec("title-types", constants.DEFAULT_TITLE_TYPES),
    InputSpec("title-scopes"),
    InputSpec("title-pattern"),
    InputSpec("title-require-scope", "false"),
    InputSpec("title-max-length"),
    InputSpec("description-min-length", constants.DEFAULT_DESCRIPTION_MIN_LENGTH),
    InputSpec("description-required-sections"),
    InputSpec("description-ignore-comments", "false"),
    InputSpec("description-require-section-content", "false"),
    InputSpec("issue-reference-require-keyword", "false"),
    InputSpec("branch-pattern", constants.DEFAULT_BRANCH_PATTERN),
    InputSpec("branch-require-ticket", "false"),
    InputSpec("branch-ticket-pattern", constants.DEFAULT_BRANCH_TICKET_PATTERN),
    InputSpec("max-files-changed", constants.DEFAULT_MAX_FILES_CHANGED),
    InputSpec("max-lines-changed"),
    InputSpec("required-labels"),
    InputSpec("allowed-target-branches"),
    InputSpec("allow-stacked-prs", constants.DEFAULT_ALLOW_STACKED_PRS),
    InputSpec("annotations", constants.DEFAULT_ANNOTATIONS),
    InputSpec("comment-on-failure", constants.DEFAULT_COMMENT_ON_FAILURE),
    InputSpec("skip-actors"),
    InputSpec("skip-labels"),
    InputSpec("warn-checks"),
    InputSpec("release-notes-tag", constants.DEFAULT_RELEASE_NOTES_TAG),
    # An explicitly empty value means "no skip labels" for the remediation tip.
    InputSpec("release-notes-skip-labels", constants.DEFAULT_RELEASE_NOTES_SKIP_LABELS, keep_explicit_empty=True),
)

# Values the composite step passes in addition to the action inputs.
CONTEXT_SPECS: tuple[InputSpec, ...] = (
    InputSpec("repo-default-branch"),
    InputSpec("release-notes-outcome"),
    InputSpec("repository", env_var="GITHUB_REPOSITORY"),
)


def split_csv(value: str) -> list[str]:
    """Split a comma-separated input into trimmed, non-empty entries.

    Only the first line is read, matching how the action has always parsed list inputs.
    """
    first_line = value.split("\n", 1)[0]
    entries = (entry.strip(constants.POSIX_WHITESPACE) for entry in first_line.split(","))
    return [entry for entry in entries if entry]


def normalize_boolean(value: str) -> str:
    """Lower-case a boolean input; trailing newlines (e.g. from a YAML block scalar) are ignored."""
    return value.rstrip("\n").lower()


def parse_boolean(name: str, value: str) -> bool:
    """Parse a true/false input in any letter case.

    Raises:
        ConfigError: The value is neither true nor false.
    """
    normalized = normalize_boolean(value)
    if normalized == "true":
        return True
    if normalized == "false":
        return False
    raise ConfigError(f"input '{name}' must be true or false, got '{value}'")


def is_whole_number(value: str) -> bool:
    """Whether the value consists of ASCII digits only."""
    return _WHOLE_NUMBER.fullmatch(value) is not None


def parse_whole_number(name: str, value: str) -> int:
    """Parse a non-negative decimal integer input.

    Raises:
        ConfigError: The value is not made of ASCII digits only.
    """
    if not is_whole_number(value):
        raise ConfigError(f"input '{name}' must be a whole number, got '{value}'")
    return int(value)


def _resolve(spec: InputSpec, environ: Mapping[str, str]) -> str:
    value = environ.get(spec.environment_variable)
    if value is None:
        return spec.default
    if value == "" and not spec.keep_explicit_empty:
        return spec.default
    return value


@dataclass(frozen=True)
class ActionInputs:
    """Immutable view of every input, with defaults applied."""

    values: Mapping[str, str]

    @classmethod
    def from_environ(cls, environ: Mapping[str, str]) -> "ActionInputs":
        """Read every known input from the environment; unset or empty means the default."""
        specs = INPUT_SPECS + CONTEXT_SPECS
        return cls(MappingProxyType({spec.name: _resolve(spec, environ) for spec in specs}))

    def text(self, name: str) -> str:
        """The input value with its default applied."""
        return self.values[name]

    def csv(self, name: str) -> list[str]:
        """The input as a list of comma-separated entries."""
        return split_csv(self.text(name))

    def boolean(self, name: str) -> bool:
        """The input as a boolean; raises ConfigError when invalid."""
        return parse_boolean(name, self.text(name))

    def whole_number(self, name: str) -> int:
        """The input as a whole number; raises ConfigError when invalid."""
        return parse_whole_number(name, self.text(name))

    def is_exactly(self, name: str, expected: str) -> bool:
        """Whether a boolean-like input equals the expected value in any letter case."""
        return normalize_boolean(self.text(name)) == expected

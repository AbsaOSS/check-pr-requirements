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

"""The Check abstraction and helpers shared by the check modules."""

from collections.abc import Callable
from dataclasses import dataclass

from check_pr_requirements.inputs import ActionInputs

Evaluator = Callable[[ActionInputs], str | None]
Remediation = Callable[[ActionInputs], list[str]]


@dataclass(frozen=True)
class Check:
    """A PR check.

    `evaluate` returns None when the PR passes and the failure message otherwise; it raises
    ConfigError when the check's configuration is invalid. `remediation` returns the "How to fix"
    lines for a failed run.
    """

    check_id: str
    name: str
    evaluate: Evaluator
    remediation: Remediation

    @property
    def toggle_input(self) -> str:
        """The input that enables the check, e.g. check-pr-size."""
        return f"check-{self.check_id}"


def missing_pr_data(input_name: str) -> str:
    """Failure message for PR data that is empty, e.g. outside a pull_request event."""
    return f"input '{input_name}' is empty (run on a pull_request event or pass it explicitly)"


def code_span(value: str, fallback: str) -> str:
    """Render a configuration value as an inert inline code span, or the fallback when it is empty."""
    inert = value.replace("\n", " ").replace("`", "")
    return f"`{inert or fallback}`"

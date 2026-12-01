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

"""Result models: per-row outcomes, the run report and the bypass decision."""

from dataclasses import dataclass
from enum import StrEnum


class Outcome(StrEnum):
    """Outcome of one summary row."""

    PASS = "pass"
    FAIL = "fail"
    WARN = "warn"
    ERROR = "error"
    CONFIG_ERROR = "config-error"


@dataclass(frozen=True)
class CheckResult:
    """One row of the summary table.

    `check_id` is empty for action-level configuration rows. `remediation` holds the "How to fix"
    lines rendered when the row blocks the PR.
    """

    name: str
    outcome: Outcome
    message: str = ""
    check_id: str = ""
    remediation: tuple[str, ...] = ()

    @property
    def is_blocking(self) -> bool:
        """Whether this row fails the job."""
        return self.outcome in (Outcome.FAIL, Outcome.ERROR, Outcome.CONFIG_ERROR)


@dataclass(frozen=True)
class RunReport:
    """All rows of a run, in display order, with the derived counts."""

    results: tuple[CheckResult, ...]

    def _count(self, *outcomes: Outcome) -> int:
        return sum(1 for result in self.results if result.outcome in outcomes)

    @property
    def pass_count(self) -> int:
        """Checks that passed."""
        return self._count(Outcome.PASS)

    @property
    def warn_count(self) -> int:
        """Failed checks downgraded to warnings."""
        return self._count(Outcome.WARN)

    @property
    def fail_count(self) -> int:
        """Checks that failed or were misconfigured."""
        return self._count(Outcome.FAIL, Outcome.ERROR)

    @property
    def config_error_count(self) -> int:
        """Action-level configuration errors (not counted as checks)."""
        return self._count(Outcome.CONFIG_ERROR)

    @property
    def total_count(self) -> int:
        """Checks that ran."""
        return self.pass_count + self.fail_count + self.warn_count

    @property
    def blocking_count(self) -> int:
        """Rows that fail the job."""
        return self.fail_count + self.config_error_count

    @property
    def result(self) -> str:
        """Overall result: pass or fail."""
        return "fail" if self.blocking_count else "pass"

    @property
    def failed_check_ids(self) -> list[str]:
        """Ids of failed and misconfigured checks, in registry order."""
        return [r.check_id for r in self.results if r.outcome in (Outcome.FAIL, Outcome.ERROR) and r.check_id]


@dataclass(frozen=True)
class Bypass:
    """Why all checks are skipped: e.g. subject `author`, value `dependabot[bot]`, input `skip-actors`."""

    subject: str
    value: str
    input_name: str

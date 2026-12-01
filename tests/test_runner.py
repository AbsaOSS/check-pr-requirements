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

"""Tests for running the registry of checks."""

import pytest
from pytest_mock import MockerFixture
from support import ALL_CHECKS_DISABLED, make_inputs

from check_pr_requirements.checks import REGISTRY
from check_pr_requirements.checks.base import Check
from check_pr_requirements.inputs import ActionInputs
from check_pr_requirements.models import Outcome
from check_pr_requirements.runner import run_checks

ONLY_TITLE = {**ALL_CHECKS_DISABLED, "check-title": "true"}


def test_default_checks_run_in_registry_order() -> None:
    report = run_checks(make_inputs(pr_title="feat: add login #1", pr_body="A long enough description for #42"))

    assert ["PR Title", "PR Description", "Issue Reference"] == [result.name for result in report.results]
    assert (3, 0, 0, 3) == (report.pass_count, report.fail_count, report.warn_count, report.total_count)
    assert "pass" == report.result


def test_all_checks_enabled_appear_in_registry_order() -> None:
    enabled = {name: "true" for name in ALL_CHECKS_DISABLED}

    report = run_checks(make_inputs(enabled))

    assert [check.check_id for check in REGISTRY] == [result.check_id for result in report.results]


def test_all_checks_disabled_passes_with_no_rows() -> None:
    report = run_checks(make_inputs(ALL_CHECKS_DISABLED))

    assert () == report.results
    assert "pass" == report.result


def test_failures_are_counted_and_listed() -> None:
    report = run_checks(make_inputs(pr_title="bad title", pr_body=""))

    assert [Outcome.FAIL, Outcome.FAIL, Outcome.FAIL] == [result.outcome for result in report.results]
    assert (0, 3, 3) == (report.pass_count, report.fail_count, report.total_count)
    assert ["title", "description", "issue-reference"] == report.failed_check_ids
    assert "fail" == report.result


def test_failed_row_carries_its_remediation() -> None:
    report = run_checks(make_inputs({**ONLY_TITLE, "pr-title": "bad"}))

    assert report.results[0].remediation[0].startswith("- **PR Title** —")


@pytest.mark.parametrize("warn_checks", ["title", "TITLE", " title ,pr-size"])
def test_failure_listed_in_warn_checks_becomes_a_warning(warn_checks: str) -> None:
    report = run_checks(make_inputs({**ONLY_TITLE, "pr-title": "bad title", "warn-checks": warn_checks}))

    assert Outcome.WARN == report.results[0].outcome
    assert (0, 0, 1, 1) == (report.pass_count, report.fail_count, report.warn_count, report.total_count)
    assert [] == report.failed_check_ids
    assert "pass" == report.result


def test_warn_checks_does_not_affect_other_checks() -> None:
    report = run_checks(make_inputs({**ONLY_TITLE, "pr-title": "bad title", "warn-checks": "description"}))

    assert Outcome.FAIL == report.results[0].outcome


def test_config_error_in_a_warned_check_is_never_downgraded() -> None:
    report = run_checks(
        make_inputs({**ONLY_TITLE, "pr-title": "feat: ok", "warn-checks": "title", "title-formats": "custom"})
    )

    assert Outcome.ERROR == report.results[0].outcome
    assert "config error: title format 'custom' requires input 'title-pattern' to be set" == report.results[0].message
    assert ["title"] == report.failed_check_ids
    assert "fail" == report.result


@pytest.mark.parametrize("unknown", ["unknown-check", "*", "Title-Format"])
def test_unknown_warn_check_id_is_an_uncounted_config_error(unknown: str) -> None:
    report = run_checks(make_inputs({**ONLY_TITLE, "pr-title": "feat: valid #1", "warn-checks": unknown}))

    warn_row = report.results[0]
    assert ("Warn Checks", Outcome.CONFIG_ERROR) == (warn_row.name, warn_row.outcome)
    assert f"config error: unknown check '{unknown.lower()}' in input 'warn-checks'" == warn_row.message
    assert (1, 0, 1, 1) == (report.pass_count, report.fail_count, report.total_count, report.config_error_count)
    assert "fail" == report.result


def test_warn_checks_tip_lists_the_known_ids() -> None:
    report = run_checks(make_inputs({**ALL_CHECKS_DISABLED, "warn-checks": "nope"}))

    assert (
        "- **Warn Checks** — list only known check ids in `warn-checks`: "
        "title description issue-reference branch-name pr-size label target-branch release-notes."
    ) == report.results[0].remediation[0]


def test_action_level_errors_come_first_in_order() -> None:
    report = run_checks(
        make_inputs(
            {
                **ONLY_TITLE,
                "pr-title": "feat: ok",
                "warn-checks": "a,b",
                "annotations": "nah",
                "comment-on-failure": "treu",
            }
        )
    )

    assert ["Warn Checks", "Warn Checks", "Annotations", "Comment On Failure", "PR Title"] == [
        result.name for result in report.results
    ]
    assert "config error: input 'annotations' must be true or false, got 'nah'" == report.results[2].message
    assert "config error: input 'comment-on-failure' must be true or false, got 'treu'" == report.results[3].message
    assert ("- **Comment On Failure** — set `comment-on-failure` to `true` or `false`.",) == report.results[
        3
    ].remediation


@pytest.mark.parametrize("toggle", ["True", "TRUE", "true"])
def test_toggle_accepts_any_letter_case(toggle: str) -> None:
    report = run_checks(make_inputs({**ALL_CHECKS_DISABLED, "check-title": toggle, "pr-title": "bad title"}))

    assert Outcome.FAIL == report.results[0].outcome


def test_invalid_toggle_is_an_error_row_for_that_check() -> None:
    report = run_checks(make_inputs({**ALL_CHECKS_DISABLED, "check-title": "yes", "check-label": "1"}))

    assert [("title", Outcome.ERROR), ("label", Outcome.ERROR)] == [(r.check_id, r.outcome) for r in report.results]
    assert "config error: input 'check-title' must be true or false, got 'yes'" == report.results[0].message
    assert ["title", "label"] == report.failed_check_ids


def test_unexpected_exception_in_a_check_becomes_an_error_row(mocker: MockerFixture) -> None:
    def broken(inputs: ActionInputs) -> str | None:
        raise ZeroDivisionError(f"PR text {inputs.text('pr-title')}")

    broken_title = Check(check_id="title", name="PR Title", evaluate=broken, remediation=lambda inputs: [])
    mocker.patch("check_pr_requirements.runner.REGISTRY", (broken_title, *REGISTRY[1:]))

    report = run_checks(make_inputs(pr_title="secret", pr_body="A long enough description for #42"))

    assert Outcome.ERROR == report.results[0].outcome
    assert "internal error: the check raised ZeroDivisionError" == report.results[0].message
    assert [Outcome.PASS, Outcome.PASS] == [result.outcome for result in report.results[1:]]

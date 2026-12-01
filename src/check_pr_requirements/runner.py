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

"""Runs the enabled checks and records action-level configuration errors."""

import logging

from check_pr_requirements.checks import KNOWN_CHECK_IDS, REGISTRY
from check_pr_requirements.checks.base import Check
from check_pr_requirements.constants import LOGGING_PREFIX
from check_pr_requirements.errors import RECOVERABLE_ERRORS, ConfigError
from check_pr_requirements.inputs import ActionInputs
from check_pr_requirements.models import CheckResult, Outcome, RunReport

logger = logging.getLogger(__name__)

CONFIG_ERROR_PREFIX = "config error: "

_WARN_CHECKS_TIP = f"- **Warn Checks** — list only known check ids in `warn-checks`: {' '.join(KNOWN_CHECK_IDS)}."
_BOOLEAN_SETTINGS = (
    ("annotations", "Annotations"),
    ("comment-on-failure", "Comment On Failure"),
)


def run_checks(inputs: ActionInputs) -> RunReport:
    """Action-level configuration errors first, then one row per enabled check in registry order."""
    warn_ids = [check_id.lower() for check_id in inputs.csv("warn-checks")]
    results = _action_config_errors(inputs, warn_ids)
    for check in REGISTRY:
        result = _run_if_enabled(check, inputs, warn_ids)
        if result:
            results.append(result)
    return RunReport(tuple(results))


def _action_config_errors(inputs: ActionInputs, warn_ids: list[str]) -> list[CheckResult]:
    errors = [
        CheckResult(
            name="Warn Checks",
            outcome=Outcome.CONFIG_ERROR,
            message=f"{CONFIG_ERROR_PREFIX}unknown check '{warn_id}' in input 'warn-checks'",
            remediation=(_WARN_CHECKS_TIP,),
        )
        for warn_id in warn_ids
        if warn_id not in KNOWN_CHECK_IDS
    ]
    for input_name, display_name in _BOOLEAN_SETTINGS:
        try:
            inputs.boolean(input_name)
        except ConfigError as error:
            tip = f"- **{display_name}** — set `{input_name}` to `true` or `false`."
            errors.append(
                CheckResult(
                    name=display_name,
                    outcome=Outcome.CONFIG_ERROR,
                    message=f"{CONFIG_ERROR_PREFIX}{error}",
                    remediation=(tip,),
                )
            )
    return errors


def _run_if_enabled(check: Check, inputs: ActionInputs, warn_ids: list[str]) -> CheckResult | None:
    try:
        enabled = inputs.boolean(check.toggle_input)
    except ConfigError as error:
        return _error(check, f"{CONFIG_ERROR_PREFIX}{error}")
    if not enabled:
        return None
    return _evaluate(check, inputs, warn_ids)


def _evaluate(check: Check, inputs: ActionInputs, warn_ids: list[str]) -> CheckResult:
    logger.debug("%srunning check %s", LOGGING_PREFIX, check.check_id)
    try:
        failure = check.evaluate(inputs)
    except ConfigError as error:
        return _error(check, f"{CONFIG_ERROR_PREFIX}{error}")
    except RECOVERABLE_ERRORS as error:
        # Only the exception type is reported: its message may carry PR-controlled text.
        logger.error("%scheck %s raised %s", LOGGING_PREFIX, check.check_id, type(error).__name__)
        return _error(check, f"internal error: the check raised {type(error).__name__}")
    if failure is None:
        return CheckResult(name=check.name, outcome=Outcome.PASS, check_id=check.check_id)
    outcome = Outcome.WARN if check.check_id in warn_ids else Outcome.FAIL
    return CheckResult(
        name=check.name,
        outcome=outcome,
        message=failure,
        check_id=check.check_id,
        remediation=tuple(check.remediation(inputs)),
    )


def _error(check: Check, message: str) -> CheckResult:
    return CheckResult(name=check.name, outcome=Outcome.ERROR, message=message, check_id=check.check_id)

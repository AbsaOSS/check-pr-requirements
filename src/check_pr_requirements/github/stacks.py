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

"""Stacked PR lookup through the GitHub stacks API."""

import json
import logging
from collections.abc import Iterator
from typing import Any

from check_pr_requirements.constants import LOGGING_PREFIX, STACKS_API_VERSION
from check_pr_requirements.github.client import run_gh
from check_pr_requirements.inputs import is_whole_number

logger = logging.getLogger(__name__)


def targets_open_pr_in_stack(*, repository: str, pr_number: str, target_branch: str) -> bool:
    """Whether another open PR in this PR's stack has the target branch as its head.

    Any lookup problem (missing data, gh unavailable, API error, unexpected response) means "not stacked".
    """
    if not repository or not is_whole_number(pr_number):
        logger.debug("%sstack lookup skipped: repository or PR number unavailable", LOGGING_PREFIX)
        return False
    response = run_gh(
        [
            "api",
            "-X",
            "GET",
            f"repos/{repository}/stacks",
            "-f",
            f"pull_request={pr_number}",
            "-H",
            f"X-GitHub-Api-Version: {STACKS_API_VERSION}",
        ]
    )
    if response.returncode != 0:
        logger.debug("%sstack lookup failed with exit code %s", LOGGING_PREFIX, response.returncode)
        return False
    try:
        stacks = json.loads(response.stdout)
    except ValueError:
        logger.debug("%sstack lookup returned invalid JSON", LOGGING_PREFIX)
        return False
    own_number = int(pr_number)
    return any(
        pull_request.get("number") != own_number
        and pull_request.get("state") == "open"
        and _head_ref(pull_request) == target_branch
        for pull_request in _stacked_pull_requests(stacks)
    )


def _members(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        return list(value.values())
    return []


def _stacked_pull_requests(stacks: Any) -> Iterator[dict[str, Any]]:
    for stack in _members(stacks):
        if not isinstance(stack, dict):
            continue
        for pull_request in _members(stack.get("pull_requests")):
            if isinstance(pull_request, dict):
                yield pull_request


def _head_ref(pull_request: dict[str, Any]) -> Any:
    head = pull_request.get("head")
    return head.get("ref") if isinstance(head, dict) else None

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

"""The single failure comment: kept up to date while checks fail, deleted once they pass."""

import json
import logging
import subprocess

from check_pr_requirements.constants import COMMENT_MARKER, LOGGING_PREFIX
from check_pr_requirements.github.client import run_gh
from check_pr_requirements.inputs import is_whole_number
from check_pr_requirements.reporting.workflow_commands import escape_data

logger = logging.getLogger(__name__)

_MARKER_COMMENT_IDS_JQ = f'.[] | select(.body | startswith("{COMMENT_MARKER}")) | .id'


def sync_failure_comment(*, repository: str, pr_number: str, result: str, summary: str) -> None:
    """Create, update or delete the action's PR comment; problems are logged and never raised.

    On a passing run every marker comment is deleted. On a failing run the oldest one is updated (or
    one is created) and any others are deleted, so concurrent runs converge on a single comment.
    """
    if not repository or not is_whole_number(pr_number):
        logger.warning("%sPR comment skipped: the repository or PR number is not available", LOGGING_PREFIX)
        return
    comment_ids = _marker_comment_ids(repository, pr_number)
    if comment_ids is None:
        return
    if result == "pass":
        _delete_comments(repository, comment_ids)
        return

    body = f"{COMMENT_MARKER}\n{summary}"
    if comment_ids:
        if _write_comment(["-X", "PATCH", f"repos/{repository}/issues/comments/{comment_ids[0]}"], body):
            _delete_comments(repository, comment_ids[1:])
        return
    if not _write_comment(["-X", "POST", f"repos/{repository}/issues/{pr_number}/comments"], body):
        return
    comment_ids = _marker_comment_ids(repository, pr_number)
    if comment_ids:
        _delete_comments(repository, comment_ids[1:])


def _warn(action: str, response: subprocess.CompletedProcess[str]) -> None:
    logger.warning(
        "%scould not %s (gh exit code %s): %s",
        LOGGING_PREFIX,
        action,
        response.returncode,
        escape_data(response.stderr.strip()),
    )


def _marker_comment_ids(repository: str, pr_number: str) -> list[str] | None:
    """Ids of the action's comments, oldest first, or None when the lookup failed."""
    response = run_gh(
        ["api", "--paginate", f"repos/{repository}/issues/{pr_number}/comments", "--jq", _MARKER_COMMENT_IDS_JQ]
    )
    if response.returncode != 0:
        _warn("list the PR comments", response)
        return None
    return [line.strip() for line in response.stdout.splitlines() if is_whole_number(line.strip())]


def _write_comment(request: list[str], body: str) -> bool:
    # The body goes on stdin: no command-line length limit and no argument parsing of PR text.
    response = run_gh(["api", *request, "--input", "-"], input_text=json.dumps({"body": body}))
    if response.returncode != 0:
        _warn("write the PR comment", response)
        return False
    return True


def _delete_comments(repository: str, comment_ids: list[str]) -> None:
    # A concurrent run may have deleted the comment already, so a failed delete is only logged.
    for comment_id in comment_ids:
        response = run_gh(["api", "-X", "DELETE", f"repos/{repository}/issues/comments/{comment_id}"])
        if response.returncode != 0:
            logger.debug("%scould not delete PR comment %s", LOGGING_PREFIX, comment_id)

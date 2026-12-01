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

"""Subprocess boundary for external commands, chiefly the gh CLI."""

import logging
import subprocess

from check_pr_requirements.constants import GH_TIMEOUT_SECONDS, LOGGING_PREFIX

logger = logging.getLogger(__name__)

COMMAND_NOT_FOUND = 127
COMMAND_NOT_EXECUTABLE = 126
COMMAND_TIMED_OUT = 124


def run_cmd(
    cmd: list[str],
    *,
    capture_output: bool = True,
    input_text: str | None = None,
    timeout: float = GH_TIMEOUT_SECONDS,
) -> subprocess.CompletedProcess[str]:
    """Run a command without raising; a missing binary or a timeout becomes a non-zero return code."""
    try:
        return subprocess.run(
            cmd,
            check=False,
            capture_output=capture_output,
            input=input_text,
            text=True,
            encoding="utf-8",
            timeout=timeout,
        )
    except FileNotFoundError:
        logger.debug("%scommand not found: %s", LOGGING_PREFIX, cmd[0])
        return subprocess.CompletedProcess(cmd, COMMAND_NOT_FOUND, "", f"command not found: {cmd[0]}")
    except subprocess.TimeoutExpired:
        logger.debug("%scommand timed out after %ss: %s", LOGGING_PREFIX, timeout, cmd[0])
        return subprocess.CompletedProcess(cmd, COMMAND_TIMED_OUT, "", f"timed out after {timeout}s")
    except OSError as error:
        logger.debug("%scommand could not start: %s (%s)", LOGGING_PREFIX, cmd[0], type(error).__name__)
        return subprocess.CompletedProcess(cmd, COMMAND_NOT_EXECUTABLE, "", f"could not start {cmd[0]}")


def run_gh(args: list[str], *, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    """Run `gh` with the given arguments; callers inspect `returncode`."""
    return run_cmd(["gh", *args], input_text=input_text)

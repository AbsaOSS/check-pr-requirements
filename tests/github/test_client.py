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

"""Tests for the subprocess boundary."""

import subprocess

import pytest
from pytest_mock import MockerFixture

from check_pr_requirements.github.client import run_cmd, run_gh


def test_run_gh_prefixes_gh_and_passes_stdin(mocker: MockerFixture) -> None:
    run = mocker.patch(
        "check_pr_requirements.github.client.subprocess.run",
        return_value=subprocess.CompletedProcess(["gh"], 0, "ok", ""),
    )

    result = run_gh(["api", "x"], input_text='{"body": "b"}')

    assert "ok" == result.stdout
    assert ["gh", "api", "x"] == run.call_args.args[0]
    assert {
        "check": False,
        "capture_output": True,
        "input": '{"body": "b"}',
        "text": True,
        "encoding": "utf-8",
        "timeout": 60,
    } == run.call_args.kwargs


@pytest.mark.parametrize(
    ("error", "returncode"),
    [
        (FileNotFoundError("gh"), 127),
        (subprocess.TimeoutExpired(["gh"], 60), 124),
        (PermissionError("denied"), 126),
    ],
)
def test_failures_to_run_become_return_codes(mocker: MockerFixture, error: Exception, returncode: int) -> None:
    mocker.patch("check_pr_requirements.github.client.subprocess.run", side_effect=error)

    result = run_cmd(["gh", "api"])

    assert returncode == result.returncode
    assert "" == result.stdout

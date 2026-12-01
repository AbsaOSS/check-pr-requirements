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

"""Tests for the failure comment lifecycle."""

import json
import subprocess
from collections.abc import Callable

import pytest
from pytest_mock import MockerFixture
from support import completed

from check_pr_requirements.github.comments import sync_failure_comment

MARKER = "<!-- check-pr-requirements -->"
LIST_CALL = [
    "api",
    "--paginate",
    "repos/org/repo/issues/7/comments",
    "--jq",
    f'.[] | select(.body | startswith("{MARKER}")) | .id',
]


class FakeGh:
    """Answers comment lookups from a queue of id lists and records every call."""

    def __init__(self, *listings: list[int], fail_on: str = "") -> None:
        self._listings = list(listings)
        self._fail_on = fail_on
        self.calls: list[list[str]] = []
        self.inputs: list[str | None] = []

    def __call__(self, args: list[str], *, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
        self.calls.append(args)
        self.inputs.append(input_text)
        if self._fail_on and self._fail_on in args:
            return completed("", returncode=1, stderr="HTTP 403: Resource not accessible\n::error::x")
        if "--paginate" in args:
            ids = self._listings.pop(0) if self._listings else []
            return completed("".join(f"{comment_id}\n" for comment_id in ids))
        return completed("{}")

    @property
    def writes(self) -> list[list[str]]:
        """Calls other than the comment lookup."""
        return [call for call in self.calls if "--paginate" not in call]


@pytest.fixture
def fake_gh(mocker: MockerFixture) -> Callable[..., FakeGh]:
    def install(*listings: list[int], fail_on: str = "") -> FakeGh:
        gh = FakeGh(*listings, fail_on=fail_on)
        mocker.patch("check_pr_requirements.github.comments.run_gh", side_effect=gh)
        return gh

    return install


def sync(result: str, summary: str = "## PR Requirements Check") -> None:
    sync_failure_comment(repository="org/repo", pr_number="7", result=result, summary=summary)


def test_failure_without_comment_creates_one_with_the_body_on_stdin(fake_gh: Callable[..., FakeGh]) -> None:
    gh = fake_gh([], [42])

    sync("fail", "## PR Requirements Check\n| `x` |")

    assert [LIST_CALL, ["api", "-X", "POST", "repos/org/repo/issues/7/comments", "--input", "-"], LIST_CALL] == gh.calls
    assert {"body": f"{MARKER}\n## PR Requirements Check\n| `x` |"} == json.loads(gh.inputs[1] or "")


def test_failure_with_comment_updates_it(fake_gh: Callable[..., FakeGh]) -> None:
    gh = fake_gh([42])

    sync("fail")

    assert [["api", "-X", "PATCH", "repos/org/repo/issues/comments/42", "--input", "-"]] == gh.writes


def test_failure_with_duplicates_updates_the_oldest_and_deletes_the_rest(fake_gh: Callable[..., FakeGh]) -> None:
    gh = fake_gh([42, 43, 44])

    sync("fail")

    assert [
        ["api", "-X", "PATCH", "repos/org/repo/issues/comments/42", "--input", "-"],
        ["api", "-X", "DELETE", "repos/org/repo/issues/comments/43"],
        ["api", "-X", "DELETE", "repos/org/repo/issues/comments/44"],
    ] == gh.writes


def test_concurrent_create_converges_on_the_oldest_comment(fake_gh: Callable[..., FakeGh]) -> None:
    gh = fake_gh([], [41, 42])

    sync("fail")

    assert ["api", "-X", "DELETE", "repos/org/repo/issues/comments/42"] == gh.writes[-1]
    assert 2 == len(gh.writes)


def test_pass_deletes_every_marker_comment(fake_gh: Callable[..., FakeGh]) -> None:
    gh = fake_gh([42, 43])

    sync("pass")

    assert [
        ["api", "-X", "DELETE", "repos/org/repo/issues/comments/42"],
        ["api", "-X", "DELETE", "repos/org/repo/issues/comments/43"],
    ] == gh.writes


def test_pass_without_comment_only_looks_it_up(fake_gh: Callable[..., FakeGh]) -> None:
    gh = fake_gh([])

    sync("pass")

    assert [LIST_CALL] == gh.calls


def test_failed_delete_is_ignored(fake_gh: Callable[..., FakeGh]) -> None:
    gh = fake_gh([42, 43], fail_on="DELETE")

    sync("pass")

    assert 2 == len(gh.writes)


@pytest.mark.parametrize(("fail_on", "expected_writes"), [("--paginate", 0), ("PATCH", 1)])
def test_api_errors_stop_quietly_and_log_escaped_stderr(
    fake_gh: Callable[..., FakeGh], caplog: pytest.LogCaptureFixture, fail_on: str, expected_writes: int
) -> None:
    gh = fake_gh([42, 43], fail_on=fail_on)

    sync("fail")

    assert expected_writes == len(gh.writes)
    assert "HTTP 403: Resource not accessible%0A::error::x" in caplog.text
    assert "\n::error::x" not in caplog.text


def test_failed_create_does_not_look_up_again(fake_gh: Callable[..., FakeGh]) -> None:
    gh = fake_gh([], fail_on="POST")

    sync("fail")

    assert [LIST_CALL, ["api", "-X", "POST", "repos/org/repo/issues/7/comments", "--input", "-"]] == gh.calls


@pytest.mark.parametrize(("repository", "pr_number"), [("", "7"), ("org/repo", ""), ("org/repo", "7/../8")])
def test_missing_repository_or_pr_number_skips_commenting(
    fake_gh: Callable[..., FakeGh], caplog: pytest.LogCaptureFixture, repository: str, pr_number: str
) -> None:
    gh = fake_gh([42])

    sync_failure_comment(repository=repository, pr_number=pr_number, result="fail", summary="x")

    assert [] == gh.calls
    assert "PR comment skipped" in caplog.text


def test_lookup_output_that_is_not_an_id_is_ignored(mocker: MockerFixture) -> None:
    run_gh = mocker.patch(
        "check_pr_requirements.github.comments.run_gh", side_effect=[completed("42\nnull\n\n"), completed("{}")]
    )

    sync("pass")

    assert ["api", "-X", "DELETE", "repos/org/repo/issues/comments/42"] == run_gh.call_args.args[0]

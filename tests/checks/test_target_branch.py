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

"""Tests for the target branch check."""

import json

import pytest
from pytest_mock import MockerFixture
from support import completed, make_inputs

from check_pr_requirements.checks import target_branch
from check_pr_requirements.errors import ConfigError

STACK_WITH_LAYER_BELOW = [
    {
        "pull_requests": [
            {"number": 10, "state": "open", "head": {"ref": "feature/layer-1"}},
            {"number": 11, "state": "open", "head": {"ref": "feature/layer-2"}},
        ]
    }
]
STACKED_PR = {"target-branch": "feature/layer-1", "pr-number": "11", "repository": "org/repo"}


@pytest.mark.parametrize(
    ("values", "passes"),
    [
        ({"target-branch": "main"}, True),
        ({"target-branch": "master"}, True),
        ({"target-branch": "develop", "allowed-target-branches": "main,develop"}, True),
        ({"target-branch": "develop", "allowed-target-branches": " main , develop "}, True),
        ({"target-branch": "develop", "repo-default-branch": "develop"}, True),
        ({"target-branch": "develop", "allowed-target-branches": "main", "repo-default-branch": "develop"}, False),
        ({"target-branch": "main", "repo-default-branch": "develop"}, False),
        ({"target-branch": "develop"}, False),
        ({"target-branch": "feature/something"}, False),
        ({"target-branch": "main", "allowed-target-branches": "develop,staging"}, False),
        ({"target-branch": "support/1.0.4", "allowed-target-branches": "main,support/*"}, True),
        ({"target-branch": "release/v2.0", "allowed-target-branches": "main,release/*"}, True),
        ({"target-branch": "develop", "allowed-target-branches": "main,support/*"}, False),
        ({"target-branch": "support", "allowed-target-branches": "support/*"}, False),
        ({"target-branch": "a/b/c", "allowed-target-branches": "a*c"}, True),
        ({"target-branch": "Main", "allowed-target-branches": "main"}, False),
        ({"target-branch": "anything/at/all", "allowed-target-branches": "*"}, True),
    ],
)
def test_allowed_target_branches(values: dict[str, str], passes: bool) -> None:
    assert passes == (target_branch.evaluate(make_inputs({"allow-stacked-prs": "false", **values})) is None)


def test_failure_lists_the_resolved_allowed_branches() -> None:
    expected = "target branch 'develop' not in allowed list: main"

    assert expected == target_branch.evaluate(make_inputs(target_branch="develop", allowed_target_branches="main\n"))


def test_empty_target_names_the_missing_input() -> None:
    expected = "input 'target-branch' is empty (run on a pull_request event or pass it explicitly)"

    assert expected == target_branch.evaluate(make_inputs(target_branch=""))


@pytest.mark.parametrize("target", ["main", "develop"])
def test_invalid_allow_stacked_prs_is_a_config_error(target: str) -> None:
    inputs = make_inputs(target_branch=target, allowed_target_branches="main", allow_stacked_prs="maybe")

    with pytest.raises(ConfigError, match=r"^input 'allow-stacked-prs' must be true or false, got 'maybe'$"):
        target_branch.evaluate(inputs)


def test_pr_targeting_the_head_of_the_open_pr_below_it_passes(mocker: MockerFixture) -> None:
    run_gh = mocker.patch(
        "check_pr_requirements.github.stacks.run_gh", return_value=completed(json.dumps(STACK_WITH_LAYER_BELOW))
    )

    assert target_branch.evaluate(make_inputs(STACKED_PR)) is None
    assert [
        "api",
        "-X",
        "GET",
        "repos/org/repo/stacks",
        "-f",
        "pull_request=11",
        "-H",
        "X-GitHub-Api-Version: 2026-03-10",
    ] == run_gh.call_args.args[0]


@pytest.mark.parametrize(
    "stacks_response",
    [
        "[]",
        json.dumps([{"pull_requests": [{"number": 10, "state": "closed", "head": {"ref": "feature/layer-1"}}]}]),
        json.dumps([{"pull_requests": [{"number": 11, "state": "open", "head": {"ref": "feature/layer-1"}}]}]),
        json.dumps([{"pull_requests": [{"number": 10, "state": "open", "head": {"ref": "feature/other"}}]}]),
        "not json",
        json.dumps({"message": "Not Found"}),
        json.dumps([{"pull_requests": "unexpected"}, 5, {"pull_requests": [7, {"head": "x"}]}]),
        json.dumps(None),
    ],
)
def test_stack_without_a_matching_open_pr_below_is_rejected(mocker: MockerFixture, stacks_response: str) -> None:
    mocker.patch("check_pr_requirements.github.stacks.run_gh", return_value=completed(stacks_response))

    assert target_branch.evaluate(make_inputs(STACKED_PR)) is not None


@pytest.mark.parametrize(
    "response",
    [completed("", returncode=1), completed("", returncode=127), completed("", returncode=124)],
)
def test_failed_stack_lookup_is_rejected(mocker: MockerFixture, response: object) -> None:
    mocker.patch("check_pr_requirements.github.stacks.run_gh", return_value=response)

    assert target_branch.evaluate(make_inputs(STACKED_PR)) is not None


@pytest.mark.parametrize(
    "missing",
    [{"pr-number": ""}, {"repository": ""}, {"pr-number": "11a"}],
)
def test_stack_lookup_needs_repository_and_numeric_pr_number(mocker: MockerFixture, missing: dict[str, str]) -> None:
    run_gh = mocker.patch("check_pr_requirements.github.stacks.run_gh")

    assert target_branch.evaluate(make_inputs({**STACKED_PR, **missing})) is not None
    run_gh.assert_not_called()


def test_stacked_prs_disabled_skips_the_lookup(mocker: MockerFixture) -> None:
    run_gh = mocker.patch("check_pr_requirements.github.stacks.run_gh")

    assert target_branch.evaluate(make_inputs({**STACKED_PR, "allow-stacked-prs": "FALSE"})) is not None
    run_gh.assert_not_called()


def test_no_lookup_when_the_allowed_list_matches(mocker: MockerFixture) -> None:
    run_gh = mocker.patch("check_pr_requirements.github.stacks.run_gh")

    assert target_branch.evaluate(make_inputs({**STACKED_PR, "allowed-target-branches": "feature/*"})) is None
    run_gh.assert_not_called()


def test_stack_given_as_an_object_is_understood(mocker: MockerFixture) -> None:
    response = {"stack": {"pull_requests": {"a": {"number": 10, "state": "open", "head": {"ref": "feature/layer-1"}}}}}
    mocker.patch("check_pr_requirements.github.stacks.run_gh", return_value=completed(json.dumps(response)))

    assert target_branch.evaluate(make_inputs(STACKED_PR)) is None


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ({}, "`main,master`"),
        ({"repo-default-branch": "develop"}, "`develop`"),
        ({"allowed-target-branches": "main,support/*", "repo-default-branch": "develop"}, "`main,support/*`"),
    ],
)
def test_remediation_lists_the_resolved_allowed_branches(values: dict[str, str], expected: str) -> None:
    assert [f"- **Target Branch** — retarget the PR to an allowed branch: {expected}."] == target_branch.remediation(
        make_inputs(values)
    )

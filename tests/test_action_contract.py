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

"""Contract between action.yml and the Python implementation."""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from pytest_mock import MockerFixture
from support import ActionRun

from check_pr_requirements.application import input_specs
from check_pr_requirements.checks.registry import REGISTRY

ROOT = Path(__file__).resolve().parent.parent
ACTION = yaml.safe_load((ROOT / "action.yml").read_text(encoding="utf-8"))
STEPS: list[dict[str, Any]] = ACTION["runs"]["steps"]
RUN_STEP = next(step for step in STEPS if step.get("id") == "checks")
PYTHON_STEPS = [step for step in STEPS if "check_pr_requirements" in step.get("run", "")]
ACTION_INPUT_SPECS = [spec for spec in input_specs() if spec.action_input]
# Consumed outside the Python run step: the token by gh (as GH_TOKEN), the placeholders by the
# external release notes action.
NOT_READ_BY_PYTHON = {"github-token", "release-notes-skip-placeholders"}
FULL_SHA = re.compile(r"^[^@]+@[0-9a-f]{40}$")
ACTION_REFERENCE = re.compile(r"^\s*(?:-\s*)?uses:\s*(\S+)", re.MULTILINE)
LOCAL_ACTION = "./"
FILES_REFERENCING_ACTIONS = [
    ROOT / "action.yml",
    ROOT / "README.md",
    *sorted((ROOT / ".github" / "workflows").glob("*.yml")),
    *sorted((ROOT / "examples").glob("*.yml")),
]
ISOLATED_COMMAND = re.compile(
    r"^env -u VIRTUAL_ENV -u CONDA_PREFIX uv run --no-project --no-config --no-env-file --managed-python "
    r"--python 3\.14 python -P -m check_pr_requirements( detect-bypass)?$"
)


def expected_python_default(action_default: str) -> str:
    """Expression defaults reach Python already evaluated, so Python itself defaults to empty."""
    return "" if action_default.startswith("${{") else action_default


@pytest.mark.unit
class TestInputsAndOutputs:
    """Inputs, their defaults and the outputs match the implementation."""

    def test_python_defaults_match_action_yml(self) -> None:
        python_defaults = {spec.name: spec.default for spec in ACTION_INPUT_SPECS}
        action_defaults = {
            name: expected_python_default(str(definition.get("default", "")))
            for name, definition in ACTION["inputs"].items()
            if name not in NOT_READ_BY_PYTHON
        }

        assert action_defaults == python_defaults

    def test_every_input_is_mapped_into_the_run_step(self) -> None:
        env = RUN_STEP["env"]

        assert {spec.environment_variable: f"${{{{ inputs.{spec.name} }}}}" for spec in ACTION_INPUT_SPECS} == {
            spec.environment_variable: env[spec.environment_variable] for spec in ACTION_INPUT_SPECS
        }

    def test_token_reaches_gh_as_gh_token(self) -> None:
        assert "${{ inputs.github-token }}" == RUN_STEP["env"]["GH_TOKEN"]

    def test_every_input_variable_of_the_run_step_is_known(self) -> None:
        known = {spec.environment_variable for spec in input_specs()}

        assert {name for name in RUN_STEP["env"] if name.startswith("INPUT_")} <= known

    def test_every_check_has_a_toggle_input(self) -> None:
        assert {definition.toggle.name for definition in REGISTRY} <= set(ACTION["inputs"])

    def test_outputs_come_from_the_run_step(self) -> None:
        for name, definition in ACTION["outputs"].items():
            assert f"${{{{ steps.checks.outputs.{name} }}}}" == definition["value"]

    @pytest.mark.parametrize(
        "values",
        [
            {"pr-title": "feat: add login #1", "pr-body": "A long enough description that mentions #42"},
            {"pr-author": "bot", "skip-actors": "bot"},
        ],
    )
    def test_every_declared_output_is_written(
        self, action_run: ActionRun, mocker: MockerFixture, values: dict[str, str]
    ) -> None:
        mocker.patch("check_pr_requirements.application.sync_failure_comment")

        action_run(values)

        assert set(ACTION["outputs"]) == set(action_run.outputs)


@pytest.mark.unit
class TestRuntimeIsolation:
    """The Python steps cannot pick up code or interpreters from the consumer's checkout."""

    def test_both_python_steps_are_found(self) -> None:
        assert ["bypass", "checks"] == [step.get("id") for step in PYTHON_STEPS]

    @pytest.mark.parametrize("step", PYTHON_STEPS, ids=lambda step: step["id"])
    def test_python_step_uses_the_isolated_command(self, step: dict[str, Any]) -> None:
        assert ISOLATED_COMMAND.match(step["run"])

    @pytest.mark.parametrize("step", PYTHON_STEPS, ids=lambda step: step["id"])
    def test_python_step_runs_from_the_action_directory(self, step: dict[str, Any]) -> None:
        assert "${{ github.action_path }}" == step.get("working-directory")

    @pytest.mark.parametrize("step", PYTHON_STEPS, ids=lambda step: step["id"])
    def test_python_step_imports_only_the_action_sources(self, step: dict[str, Any]) -> None:
        assert "${{ github.action_path }}/src" == step["env"]["PYTHONPATH"]

    @pytest.mark.parametrize("step", PYTHON_STEPS, ids=lambda step: step["id"])
    def test_python_step_does_not_set_an_environment_interpreter(self, step: dict[str, Any]) -> None:
        assert set() == {"VIRTUAL_ENV", "CONDA_PREFIX", "UV_PYTHON"} & set(step["env"])

    def test_uv_version_is_pinned(self) -> None:
        setup_uv = next(step for step in STEPS if step.get("uses", "").startswith("astral-sh/setup-uv@"))

        assert re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", setup_uv["with"]["version"])


@pytest.mark.unit
class TestSupplyChain:
    """No shell scripts, pinned actions, and the external release notes action."""

    def test_no_step_runs_a_shell_script(self) -> None:
        for step in STEPS:
            assert ".sh" not in step.get("run", "")

    def test_run_steps_are_single_commands(self) -> None:
        for step in STEPS:
            if "run" in step:
                assert 1 == len(step["run"].strip().splitlines())

    @pytest.mark.parametrize("path", FILES_REFERENCING_ACTIONS, ids=lambda path: path.name)
    def test_actions_are_pinned_to_a_full_sha(self, path: Path) -> None:
        references = ACTION_REFERENCE.findall(path.read_text(encoding="utf-8"))

        unpinned = [
            reference for reference in references if reference != LOCAL_ACTION and not FULL_SHA.match(reference)
        ]

        assert [] == unpinned

    def test_release_notes_step_still_uses_the_external_action(self) -> None:
        uses = [step.get("uses", "") for step in STEPS]

        assert "AbsaOSS/release-notes-presence-check@8e586b26a5e27f899ee8590a5d988fd4780a3dbf" in uses

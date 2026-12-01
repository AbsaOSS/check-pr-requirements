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

"""Test helpers: input factories, a GITHUB_OUTPUT parser and a main() runner."""

import re
import subprocess
from pathlib import Path

import pytest

from check_pr_requirements.inputs import CONTEXT_SPECS, INPUT_SPECS, ActionInputs
from check_pr_requirements.main import main

ALL_CHECKS_DISABLED = {
    "check-title": "false",
    "check-description": "false",
    "check-issue-reference": "false",
    "check-branch-name": "false",
    "check-pr-size": "false",
    "check-label": "false",
    "check-target-branch": "false",
    "check-release-notes": "false",
}


def env_var_for(name: str) -> str:
    """Environment variable of a known input or context value."""
    for spec in INPUT_SPECS + CONTEXT_SPECS:
        if spec.name == name:
            return spec.environment_variable
    raise KeyError(name)


def make_inputs(values: dict[str, str] | None = None, **kwargs: str) -> ActionInputs:
    """Inputs as the action would read them, from input names, e.g. make_inputs({"pr-title": "feat: x"})."""
    merged = {**(values or {}), **{name.replace("_", "-"): value for name, value in kwargs.items()}}
    return ActionInputs.from_environ({env_var_for(name): value for name, value in merged.items()})


def parse_outputs(text: str) -> dict[str, str]:
    """Parse GITHUB_OUTPUT `name<<DELIMITER` entries."""
    outputs = {}
    lines = text.split("\n")
    index = 0
    while index < len(lines):
        entry = re.fullmatch(r"([a-z-]+)<<(\S+)", lines[index])
        if not entry:
            index += 1
            continue
        name, delimiter = entry.groups()
        end = lines.index(delimiter, index + 1)
        outputs[name] = "\n".join(lines[index + 1 : end])
        index = end + 1
    return outputs


class ActionRun:
    """Sets inputs as environment variables, runs main() and reads back the runner files."""

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
        self.output_file = tmp_path / "github_output"
        self.summary_file = tmp_path / "step_summary"
        self.output_file.touch()
        self.summary_file.touch()
        self._monkeypatch = monkeypatch
        self._capsys = capsys
        monkeypatch.setenv("GITHUB_OUTPUT", str(self.output_file))
        monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(self.summary_file))

    def __call__(self, values: dict[str, str] | None = None, *, argv: list[str] | None = None, **kwargs: str) -> int:
        merged = {**(values or {}), **{name.replace("_", "-"): value for name, value in kwargs.items()}}
        for name, value in merged.items():
            self._monkeypatch.setenv(env_var_for(name), value)
        return main(argv or [])

    @property
    def outputs(self) -> dict[str, str]:
        """Parsed GITHUB_OUTPUT."""
        return parse_outputs(self.output_file.read_text(encoding="utf-8"))

    @property
    def summary(self) -> str:
        """Contents of GITHUB_STEP_SUMMARY."""
        return self.summary_file.read_text(encoding="utf-8")

    def stdout(self) -> str:
        """Everything printed so far."""
        return self._capsys.readouterr().out


def completed(stdout: str = "", returncode: int = 0, stderr: str = "") -> subprocess.CompletedProcess[str]:
    """A finished gh call."""
    return subprocess.CompletedProcess(["gh"], returncode, stdout, stderr)

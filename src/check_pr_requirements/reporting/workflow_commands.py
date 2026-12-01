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

"""Runner protocol: workflow command escaping, annotations, GITHUB_OUTPUT and GITHUB_STEP_SUMMARY."""

import uuid
from collections.abc import Mapping
from dataclasses import dataclass

from check_pr_requirements.constants import OUTPUT_DELIMITER_PREFIX
from check_pr_requirements.models import Outcome, RunReport


@dataclass(frozen=True)
class WorkflowFiles:
    """Paths of the runner's file commands; empty when the variable is unset."""

    output_path: str = ""
    summary_path: str = ""

    @classmethod
    def from_environ(cls, environ: Mapping[str, str]) -> "WorkflowFiles":
        """Read GITHUB_OUTPUT and GITHUB_STEP_SUMMARY."""
        return cls(environ.get("GITHUB_OUTPUT", ""), environ.get("GITHUB_STEP_SUMMARY", ""))


def escape_data(value: str) -> str:
    """Escape a workflow command message so it cannot end the command or start a new one."""
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def escape_property(value: str) -> str:
    """Escape a workflow command property value."""
    return escape_data(value).replace(":", "%3A").replace(",", "%2C")


def annotation_lines(report: RunReport) -> list[str]:
    """An ::error per blocking row and a ::warning per warned row."""
    lines = []
    for result in report.results:
        if result.is_blocking:
            command = "error"
        elif result.outcome is Outcome.WARN:
            command = "warning"
        else:
            continue
        lines.append(f"::{command} title={escape_property(result.name)}::{escape_data(result.message)}")
    return lines


def _delimiter_for(value: str) -> str:
    delimiter = f"{OUTPUT_DELIMITER_PREFIX}{uuid.uuid4()}"
    while delimiter in value:
        delimiter = f"{OUTPUT_DELIMITER_PREFIX}{uuid.uuid4()}"
    return delimiter


def format_outputs(outputs: Mapping[str, str]) -> str:
    """Multiline-safe `name<<DELIMITER` entries, one per output."""
    entries = []
    for name, value in outputs.items():
        delimiter = _delimiter_for(value)
        entries.append(f"{name}<<{delimiter}\n{value}\n{delimiter}\n")
    return "".join(entries)


def _append(path: str, text: str) -> None:
    if not path:
        return
    with open(path, "a", encoding="utf-8", newline="") as file:
        file.write(text)


def write_outputs(files: WorkflowFiles, outputs: Mapping[str, str]) -> None:
    """Append step outputs to GITHUB_OUTPUT (skipped when it is unset)."""
    _append(files.output_path, format_outputs(outputs))


def append_step_summary(files: WorkflowFiles, markdown: str) -> None:
    """Append markdown to the job summary (skipped when GITHUB_STEP_SUMMARY is unset)."""
    _append(files.summary_path, f"{markdown}\n")

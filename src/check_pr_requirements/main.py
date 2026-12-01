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

"""Command line entry point: runs the checks and reports them to the GitHub Actions runner."""

import argparse
import io
import logging
import os
import sys

from check_pr_requirements.bypass import find_bypass
from check_pr_requirements.constants import LOG_DATE_FORMAT, LOG_FORMAT, LOGGING_PREFIX
from check_pr_requirements.errors import RECOVERABLE_ERRORS
from check_pr_requirements.github.comments import sync_failure_comment
from check_pr_requirements.inputs import ActionInputs
from check_pr_requirements.models import Bypass, RunReport
from check_pr_requirements.reporting import console, summary
from check_pr_requirements.reporting.workflow_commands import (
    WorkflowFiles,
    annotation_lines,
    append_step_summary,
    write_outputs,
)
from check_pr_requirements.runner import run_checks

logger = logging.getLogger(__name__)


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="check_pr_requirements", description=__doc__)
    parser.add_argument("--verbose", action="store_true", help="enable debug logging")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("run", help="run the checks and report them (default)")
    commands.add_parser("detect-bypass", help="only write bypassed=true|false to GITHUB_OUTPUT")
    return parser.parse_args(argv)


def _use_utf8_streams() -> None:
    # Windows runners default to a legacy code page, which cannot encode the status emoji, and to CRLF
    # line endings; plain LF keeps the log identical on every runner.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", newline="\n")


def _configure_logging(*, verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format=LOG_FORMAT,
        datefmt=LOG_DATE_FORMAT,
        handlers=[logging.StreamHandler(sys.stdout)],
    )


def _update_comment(inputs: ActionInputs, *, result: str, summary_markdown: str) -> None:
    if not inputs.is_exactly("comment-on-failure", "true"):
        return
    try:
        sync_failure_comment(
            repository=inputs.text("repository"),
            pr_number=inputs.text("pr-number"),
            result=result,
            summary=summary_markdown,
        )
    except RECOVERABLE_ERRORS as error:
        logger.warning("%sPR comment not updated: unexpected %s", LOGGING_PREFIX, type(error).__name__)


def _publish_bypass(inputs: ActionInputs, files: WorkflowFiles, bypass: Bypass) -> None:
    markdown = summary.render_bypass_summary(bypass)
    reason = summary.skip_reason(bypass)
    append_step_summary(files, markdown)
    write_outputs(
        files,
        {
            "summary": markdown,
            "failed-checks": "",
            "result": "pass",
            "pass-count": "0",
            "fail-count": "0",
            "warn-count": "0",
            "total-count": "0",
            "skipped": "true",
            "skip-reason": reason,
        },
    )
    print(console.render_bypass(reason))
    _update_comment(inputs, result="pass", summary_markdown=markdown)


def _publish_report(inputs: ActionInputs, files: WorkflowFiles, report: RunReport) -> None:
    markdown = summary.render_summary(report)
    append_step_summary(files, markdown)
    write_outputs(
        files,
        {
            "result": report.result,
            "pass-count": str(report.pass_count),
            "fail-count": str(report.fail_count),
            "warn-count": str(report.warn_count),
            "total-count": str(report.total_count),
            "skipped": "false",
            "skip-reason": "",
            "failed-checks": ",".join(report.failed_check_ids),
            "summary": markdown,
        },
    )
    # Only an explicit false silences annotations; an invalid value is reported and still annotates.
    if not inputs.is_exactly("annotations", "false"):
        for line in annotation_lines(report):
            print(line)
    print(console.render_report(report))
    _update_comment(inputs, result=report.result, summary_markdown=markdown)


def run(inputs: ActionInputs, files: WorkflowFiles) -> int:
    """Run the checks (unless bypassed) and report them; returns the process exit code."""
    bypass = find_bypass(inputs)
    if bypass:
        _publish_bypass(inputs, files, bypass)
        return 0
    report = run_checks(inputs)
    _publish_report(inputs, files, report)
    return 1 if report.blocking_count else 0


def detect_bypass(inputs: ActionInputs, files: WorkflowFiles) -> int:
    """Write only bypassed=true|false, so the action can skip steps that run before the checks."""
    write_outputs(files, {"bypassed": "true" if find_bypass(inputs) else "false"})
    return 0


def _record_internal_failure(files: WorkflowFiles) -> None:
    try:
        write_outputs(files, {"result": "fail"})
    except OSError as error:
        logger.error("%scould not write the result output: %s", LOGGING_PREFIX, type(error).__name__)


def main(argv: list[str] | None = None) -> int:
    """Parse arguments, run the requested command and return the exit code."""
    args = _parse_args(argv)
    _use_utf8_streams()
    _configure_logging(verbose=args.verbose or os.environ.get("RUNNER_DEBUG") == "1")
    files = WorkflowFiles.from_environ(os.environ)
    try:
        inputs = ActionInputs.from_environ(os.environ)
        if args.command == "detect-bypass":
            return detect_bypass(inputs, files)
        return run(inputs, files)
    except RECOVERABLE_ERRORS as error:
        # Only the exception type is logged: its message may carry PR-controlled text.
        logger.error("%sunexpected %s; reporting the run as failed", LOGGING_PREFIX, type(error).__name__)
        _record_internal_failure(files)
        return 1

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

"""Issue reference check: GitHub issues (#123, owner/repo#123, issue URLs) and Azure Boards items (AB#123)."""

import re

from check_pr_requirements.checks.base import Check
from check_pr_requirements.inputs import ActionInputs, normalize_boolean

# Every construct stays on one line: `^`/`$` are line anchors and no class may match a newline.
_REFERENCE = r"(?:AB#|[\w.-]+/[\w.-]+#|#)[0-9]+"
_ISSUE_URL = r"https?://github\.com/[^/\n]+/[^/\n]+/issues/[0-9]+"
_REFERENCE_END = r"(?:\W|$)"
_FLAGS = re.IGNORECASE | re.MULTILINE

_KEYWORD_REFERENCE = re.compile(
    rf"(?:^|\W)(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)[^\S\n]+(?:{_REFERENCE}|{_ISSUE_URL}){_REFERENCE_END}",
    _FLAGS,
)
# Not preceded by a word character or . / # & - so URL fragments, C#10, &#123; and the like do not count.
_BARE_REFERENCE = re.compile(rf"(?:^|[^\w./#&-]){_REFERENCE}{_REFERENCE_END}", _FLAGS)
_BARE_ISSUE_URL = re.compile(_ISSUE_URL, _FLAGS)


def evaluate(inputs: ActionInputs) -> str | None:
    """Fail unless the PR references an issue (only keyword references in the body when required)."""
    require_keyword = inputs.boolean("issue-reference-require-keyword")
    body = inputs.text("pr-body")
    if _KEYWORD_REFERENCE.search(body):
        return None
    if require_keyword:
        return "no keyword issue reference found in the description (expected e.g. 'Fixes #123', 'Closes AB#12345')"
    title_and_body = f"{inputs.text('pr-title')}\n{body}"
    if _BARE_REFERENCE.search(title_and_body) or _BARE_ISSUE_URL.search(title_and_body):
        return None
    return "no issue reference found (expected #123, AB#12345, Fixes #123, or GitHub issue URL)"


def remediation(inputs: ActionInputs) -> list[str]:
    """How to fix a failed issue reference check."""
    if normalize_boolean(inputs.text("issue-reference-require-keyword")) == "true":
        return ["- **Issue Reference** — reference an issue with a keyword, e.g. `Closes #123` or `Fixes AB#123`."]
    return ["- **Issue Reference** — reference an issue in the description, e.g. `#123`."]


CHECK = Check(check_id="issue-reference", name="Issue Reference", evaluate=evaluate, remediation=remediation)

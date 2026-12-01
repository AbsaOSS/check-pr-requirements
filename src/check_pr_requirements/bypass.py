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

"""Bypass detection: skip-actors and skip-labels skip every check."""

from check_pr_requirements.inputs import ActionInputs
from check_pr_requirements.models import Bypass


def find_bypass(inputs: ActionInputs) -> Bypass | None:
    """The matching bypass, author first, then the first configured skip label the PR carries."""
    author = inputs.text("pr-author")
    if author and author.lower() in {actor.lower() for actor in inputs.csv("skip-actors")}:
        return Bypass(subject="author", value=author, input_name="skip-actors")

    pr_labels = {label.lower() for label in inputs.csv("labels")}
    for skip_label in inputs.csv("skip-labels"):
        if skip_label.lower() in pr_labels:
            return Bypass(subject="label", value=skip_label, input_name="skip-labels")
    return None

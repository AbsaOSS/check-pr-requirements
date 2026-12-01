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

"""Compilation of user-supplied regular expressions (title-pattern, branch-pattern, branch-ticket-pattern)."""

import re

from check_pr_requirements.errors import ConfigError

# ASCII equivalents of the POSIX bracket classes, which Python's re does not understand. They keep
# patterns written for the earlier POSIX-regex implementation working.
_POSIX_CLASS_MEMBERS = {
    "alnum": "a-zA-Z0-9",
    "alpha": "a-zA-Z",
    "blank": r" \t",
    "cntrl": r"\x00-\x1f\x7f",
    "digit": "0-9",
    "graph": r"\x21-\x7e",
    "lower": "a-z",
    "print": r"\x20-\x7e",
    "punct": r"!-/:-@\[-`{-~",
    "space": r" \t\n\r\f\v",
    "upper": "A-Z",
    "xdigit": "0-9A-Fa-f",
}
_POSIX_CLASS = re.compile(r"\[:([a-z]*):\]")


def compile_user_pattern(input_name: str, pattern: str) -> re.Pattern[str]:
    """Compile a pattern from a workflow input.

    Raises:
        ConfigError: The pattern is not a valid regular expression.
    """
    try:
        return re.compile(_translate_posix_classes(pattern))
    except re.error as error:
        raise ConfigError(f"input '{input_name}' is not a valid regular expression: '{pattern}'") from error


def _translate_posix_classes(pattern: str) -> str:
    translated: list[str] = []
    position = 0
    while position < len(pattern):
        character = pattern[position]
        if character == "\\":
            translated.append(pattern[position : position + 2])
            position += 2
        elif character == "[":
            bracket, position = _translate_bracket(pattern, position)
            translated.append(bracket)
        else:
            translated.append(character)
            position += 1
    return "".join(translated)


def _translate_bracket(pattern: str, start: int) -> tuple[str, int]:
    """Translate the bracket expression opening at `start`; returns it and the position after it."""
    translated = ["["]
    position = start + 1
    for leading in ("^", "]"):
        if pattern.startswith(leading, position):
            translated.append(leading)
            position += 1
    while position < len(pattern):
        character = pattern[position]
        posix_class = _POSIX_CLASS.match(pattern, position)
        if posix_class:
            translated.append(_posix_class_members(posix_class.group(1)))
            position = posix_class.end()
        elif character == "\\":
            translated.append(pattern[position : position + 2])
            position += 2
        else:
            translated.append(character)
            position += 1
            if character == "]":
                break
    return "".join(translated), position


def _posix_class_members(name: str) -> str:
    if name not in _POSIX_CLASS_MEMBERS:
        raise re.error(f"unknown character class [:{name}:]")
    return _POSIX_CLASS_MEMBERS[name]

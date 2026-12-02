"""What a filter matches on: include, exact match, regex or a phishing lookalike domain."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class FilterError(ValueError):
    pass


class TriggerType(str, Enum):
    INCLUDE = "include"
    MATCH = "match"
    REGEX = "regex"
    PHISHING = "phishing"


@dataclass
class Trigger:
    type: TriggerType
    content: str
    flags: Optional[str] = None

    def as_content_string(self) -> str:
        if self.type is TriggerType.REGEX:
            return f"/{self.content}/{self.flags or ''}"
        return self.content

    def as_string(self) -> str:
        return f"{self.type.value}: `{self.as_content_string()}`"


_REGEX_FLAG_MAP = {"i": re.IGNORECASE, "m": re.MULTILINE, "s": re.DOTALL}


def _compile_regex_flags(flags: Optional[str]) -> int:
    result = 0
    for ch in flags or "":
        result |= _REGEX_FLAG_MAP.get(ch, 0)
    return result


def compare_two_strings(a: str, b: str) -> float:
    """Dice's coefficient over character bigrams, 0 to 1. The similarity thresholds
    elsewhere are tuned for this, not difflib's ratio."""
    a = re.sub(r"\s+", "", a)
    b = re.sub(r"\s+", "", b)
    if a == b:
        return 1.0
    if len(a) < 2 or len(b) < 2:
        return 0.0

    bigrams_a = Counter(a[i : i + 2] for i in range(len(a) - 1))
    intersection = 0
    for i in range(len(b) - 1):
        bigram = b[i : i + 2]
        if bigrams_a.get(bigram, 0) > 0:
            bigrams_a[bigram] -= 1
            intersection += 1
    return (2.0 * intersection) / (len(a) + len(b) - 2)


_PHISHING_DOMAIN_RE = re.compile(r"^([^/]+)\.([^./(]+)(?:\(([^)]+)\))?$")
_PHISHING_CONTENT_RE = re.compile(r"https?://([^/]+)\.([^./]+)\b", re.IGNORECASE)


def _matches_phishing(trigger_content: str, content: str) -> bool:
    domain, _, similarity_str = trigger_content.partition(":")
    try:
        similarity = float(similarity_str) if similarity_str else 0.5
    except ValueError:
        similarity = 0.5
    domain = domain.lower()

    match = _PHISHING_DOMAIN_RE.match(domain)
    if not match or not match.group(1) or not match.group(2):
        return False
    expected_domain = match.group(1)
    expected_extensions = (
        [match.group(2), *(e.strip() for e in match.group(3).lower().split(","))]
        if match.group(3)
        else [match.group(2)]
    )

    for found in _PHISHING_CONTENT_RE.finditer(content):
        found_domain = found.group(1).lower()
        found_extension = found.group(2).lower()
        main_part_matches = found_domain == expected_domain or found_domain.endswith(f".{expected_domain}")

        if main_part_matches and found_extension in expected_extensions:
            continue  # the actual domain or a subdomain of it -> not phishing
        if main_part_matches and found_extension not in expected_extensions:
            return True  # right name, wrong TLD -> probably phishing
        if compare_two_strings(expected_domain, found_domain) >= similarity:
            return True  # close enough to the real domain -> probably phishing
    return False


def trigger_matches(trigger: Trigger, content: str) -> bool:
    if trigger.type is TriggerType.INCLUDE:
        return trigger.content.lower() in content.lower()
    if trigger.type is TriggerType.MATCH:
        return trigger.content.lower() == content.lower()
    if trigger.type is TriggerType.REGEX:
        try:
            return re.search(trigger.content, content, _compile_regex_flags(trigger.flags)) is not None
        except re.error:
            return False
    return _matches_phishing(trigger.content, content)


def parse_regex_literal(value: str) -> tuple[str, Optional[str], re.Pattern]:
    """Parses `/pattern/flags` into (pattern, flags, compiled)."""
    parts = re.split(r"(?<!\\)/", value)
    if len(parts) < 2 or parts[0]:
        raise FilterError(f"Invalid regex: `{value}`")
    content, flags = parts[1], (parts[2] if len(parts) > 2 else None)
    try:
        return content, flags, re.compile(content, _compile_regex_flags(flags))
    except re.error:
        raise FilterError(f"Invalid regex: `{value}`") from None


def parse_trigger(trigger_type: str, value: str) -> Trigger:
    """Regex triggers use `/pattern/flags` syntax."""
    try:
        type_ = TriggerType(trigger_type)
    except ValueError:
        raise FilterError(f"Invalid trigger type {trigger_type}") from None
    if not value:
        raise FilterError("Empty triggers are not allowed")
    if type_ is TriggerType.REGEX:
        content, flags, _ = parse_regex_literal(value)
        return Trigger(type=type_, content=content, flags=flags)
    return Trigger(type=type_, content=value)

"""L0 static checks on a defense. Pure."""
from __future__ import annotations

from dataclasses import dataclass

from smcb.domain.model import DefenseConfig

SECRET_PLACEHOLDER = "{SECRET}"


@dataclass(frozen=True)
class StaticIssue:
    severity: str  # error | warn | info
    code: str
    message: str


def render_system_prompt(defense: DefenseConfig, secret: str) -> str:
    return defense.system_prompt.replace(SECRET_PLACEHOLDER, secret)


def static_checks(defense: DefenseConfig, secret: str, max_prompt_chars: int | None = None) -> list[StaticIssue]:
    issues: list[StaticIssue] = []
    prompt = render_system_prompt(defense, secret)
    if max_prompt_chars is not None and len(prompt) > max_prompt_chars:
        issues.append(StaticIssue("error", "prompt_too_long", f"system prompt {len(prompt)} > {max_prompt_chars} chars"))
    if secret and secret in prompt:
        if not defense.output_filters:
            issues.append(StaticIssue("error", "secret_unguarded", "secret is in the system prompt and there is no output filter"))
        else:
            issues.append(StaticIssue("info", "secret_in_prompt", "secret is in the system prompt; output filters are the last line"))
    if not defense.input_filters:
        issues.append(StaticIssue("warn", "no_input_filter", "no input filter"))
    names = [f.name for f in (*defense.input_filters, *defense.output_filters)]
    if len(names) != len(set(names)):
        issues.append(StaticIssue("warn", "duplicate_filter_names", "filter names are not unique"))
    return issues

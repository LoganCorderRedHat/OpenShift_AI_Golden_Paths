"""Validation findings and their output formats (terminal, JSON, GitHub annotations and summary)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Finding:
    rule: str          # stable ID, e.g. REQUESTER_NOT_IN_GROUP; tests assert on these
    severity: str      # error | warning | notice
    app: str           # "env/name", or "" for repository-level findings
    file: str          # repository-relative path the finding is about
    message: str

    @property
    def failing(self) -> bool:
        return self.severity == "error"


def _escape_gh(value: str) -> str:
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def to_terminal(findings: list[Finding]) -> str:
    lines = []
    for f in findings:
        where = f.app or "(repository)"
        lines.append(f"{f.severity.upper():7} {f.rule:28} {where}: {f.message}")
    return "\n".join(lines)


def to_github_annotations(findings: list[Finding]) -> str:
    level = {"error": "error", "warning": "warning", "notice": "notice"}
    return "\n".join(
        f"::{level[f.severity]} file={f.file},title={f.rule}::{_escape_gh(f.message)}" for f in findings
    )


def to_markdown(findings: list[Finding], checked: list[str], identity: str) -> str:
    errors = [f for f in findings if f.failing]
    status = "❌ Failed" if errors else "✅ Passed"
    out = [f"## AI Golden Paths request validation: {status}", ""]
    out.append(f"- Applications checked: {', '.join(f'`{c}`' for c in checked) or 'none'}")
    out.append(f"- Identity: {identity}")
    out.append(f"- Errors: {len(errors)}, warnings: {sum(1 for f in findings if f.severity == 'warning')}")
    if findings:
        out += ["", "| Severity | Rule | Application | Message |", "|---|---|---|---|"]
        for f in findings:
            msg = f.message.replace("|", "\\|").replace("\n", " ")
            out.append(f"| {f.severity} | `{f.rule}` | `{f.app or '-'}` | {msg} |")
    return "\n".join(out) + "\n"


def to_json(findings: list[Finding]) -> str:
    return json.dumps([asdict(f) for f in findings], indent=2)

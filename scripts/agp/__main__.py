"""Command line: python3 -m agp (with scripts/ on PYTHONPATH). See `python3 -m agp --help`."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import findings as fmt
from .checks import Options, validate
from .config import ConfigError, load


def cmd_deployments(args: argparse.Namespace) -> int:
    repo = Path(args.repo).resolve()
    site = Path(args.site) if args.site else repo / "platform-config" / "site.yaml"
    teams = Path(args.teams) if args.teams else repo / "platform-config" / "teams.yaml"
    try:
        cfg = load(site, teams if teams.exists() else None)
    except ConfigError as e:
        print(f"CONFIG ERROR: {e}", file=sys.stderr)
        return 2
    if args.platform_overlay:
        # Test-only: extra catalog entries (for example an unpatched upstream chart) without
        # touching config/platform.yaml. Never used by the deployments repository's CI.
        import yaml
        overlay = yaml.safe_load(Path(args.platform_overlay).read_text())
        cfg.platform["quickstarts"].update(overlay.get("quickstarts", {}))
    opts = Options(
        repo=repo,
        base=args.base,
        pr_author=args.pr_author or None,
        all_apps=args.all,
        render_dir=Path(args.render_dir).resolve() if args.render_dir else None,
        kubeconform=None if args.no_kubeconform else args.kubeconform,
    )
    result = validate(cfg, opts)

    if args.format == "json":
        print(fmt.to_json(result.findings))
    else:
        print(f"Checked: {', '.join(result.checked) or 'nothing'}")
        print(f"Identity: {result.identity}")
        if result.findings:
            print(fmt.to_terminal(result.findings))
        print("RESULT: " + ("PASS" if result.ok else "FAIL"))
    if os.environ.get("GITHUB_ACTIONS") == "true":
        print(fmt.to_github_annotations(result.findings))
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as f:
                f.write(fmt.to_markdown(result.findings, result.checked, result.identity))
    return 0 if result.ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agp", description="AI Golden Paths validation tooling")
    sub = parser.add_subparsers(dest="command", required=True)
    d = sub.add_parser("deployments", help="validate a deployments repository (CI)")
    d.add_argument("--repo", default=".", help="deployments repository checkout (default: .)")
    d.add_argument("--site", help="site file (default: <repo>/platform-config/site.yaml)")
    d.add_argument("--teams", help="teams file (default: <repo>/platform-config/teams.yaml)")
    d.add_argument("--base", help="target branch revision; only applications changed since it are checked")
    d.add_argument("--pr-author", help="GitHub login of the pull request author")
    d.add_argument("--all", action="store_true", help="check every application, not only changed ones")
    d.add_argument("--render-dir", help="write rendered manifests here (enables kubeconform)")
    d.add_argument("--kubeconform", default=os.environ.get("KUBECONFORM", "kubeconform"))
    d.add_argument("--no-kubeconform", action="store_true")
    d.add_argument("--platform-overlay", help=argparse.SUPPRESS)
    d.add_argument("--format", choices=["text", "json"], default="text")
    d.set_defaults(func=cmd_deployments)
    t = sub.add_parser("render-templates", help="fill in Developer Hub templates from a site file")
    t.add_argument("--site", required=True)
    t.add_argument("--out", required=True)
    t.add_argument("--src", help="directory to render (default: templates/)")
    t.set_defaults(func=lambda a: (print("\n".join(str(p) for p in __import__("agp.templates", fromlist=["render"]).render(
        Path(a.site), Path(a.out), Path(a.src) if a.src else None))), 0)[1])
    s = sub.add_parser("schemas", help="validate config, JSON schemas, and catalog entities offline")
    s.set_defaults(func=lambda _a: __import__("agp.schemas", fromlist=["run"]).run())
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

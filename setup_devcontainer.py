#!/usr/bin/env python3
# Modified by Claude Code
"""Generate a sandboxed dev container for a Python repo using uv and Claude Code.

Standard library only (requires Python 3.11+ for tomllib).

Usage
-----
    python setup_devcontainer.py init                 # write devcontainer_config.toml
    python setup_devcontainer.py generate             # render files into the repo
    python setup_devcontainer.py generate --force     # overwrite existing files
    python setup_devcontainer.py generate --dry-run   # print what would change

Generated layout
----------------
    .devcontainer/devcontainer.json
    .devcontainer/Dockerfile
    .devcontainer/setup.sh
    pyproject.toml            (only if absent, or with --force)
    CLAUDE.md                 (only if absent, or with --force)

Re-running `generate --force` after editing the config is the supported
workflow; the generated files are disposable, the config is the source of
truth.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if sys.version_info < (3, 11):  # tomllib landed in 3.11
    sys.exit(
        "This script needs Python 3.11 or newer (it uses tomllib).\n"
        f"You are running {sys.version.split()[0]}."
    )

import tomllib  # noqa: E402

CONFIG_NAME = "devcontainer_config.toml"

# Feature ordering matters: the Claude Code feature's fallback Node install
# fails on Debian trixie (apt ships nodejs without npm), so node:1 is declared
# ahead of it explicitly.
NODE_FEATURE = "ghcr.io/devcontainers/features/node:1"
CLAUDE_FEATURE = "ghcr.io/anthropics/devcontainer-features/claude-code:1.0"
GIT_FEATURE = "ghcr.io/devcontainers/features/git:1"

DEFAULT_CONFIG = '''\
# ---------------------------------------------------------------------------
# devcontainer_config.toml
#
# Edit this file, then re-run:
#     python setup_devcontainer.py generate --force
# and use "Dev Containers: Rebuild Container" in VS Code.
# ---------------------------------------------------------------------------

[project]
# Container name shown in VS Code. Defaults to the repo directory name.
name = "{name}"

# Python version. Selects mcr.microsoft.com/devcontainers/python:<version>
# and sets requires-python in pyproject.toml.
python_version = "3.13"

# Force an architecture, e.g. "linux/amd64" for an x86_64-only toolchain.
# Leave empty to build natively -- much faster on Apple Silicon. When set,
# the platform is pinned on both the build and the run, which is required:
# runArgs alone does not reach the feature-layer build.
platform = ""

[python]
# Runtime dependencies, written to [project.dependencies] in pyproject.toml.
# The geopandas stack ships manylinux wheels with GEOS, PROJ and GDAL bundled,
# so no system packages are needed for it.
packages = [
  "geopandas>=1.0",
  "pyogrio",
  "pyarrow",
  "shapely",
  "pyproj",
  "pandas",
  "matplotlib",
]

# Written to [dependency-groups].dev -- installed by `uv sync`, not by
# consumers of the package. ipykernel is here so the venv at venv_path shows
# up as a Jupyter kernel automatically -- see the README section on notebooks.
dev_packages = ["ipykernel", "pytest", "ruff"]

# Where uv builds the environment. Kept off the bind-mounted workspace so it
# survives rebuilds in a named volume and never collides with a .venv built
# on the host (which would be the wrong platform).
venv_path = "/opt/venv"

# uv version pulled from ghcr.io/astral-sh/uv. Pin it ("0.9.3") for a fully
# reproducible image; "latest" tracks releases.
uv_version = "latest"

[system]
# Debian packages installed into the image. Empty by default. Add entries
# like "gdal-bin" or "libpq-dev" only if wheels are not enough.
apt_packages = []

[claude]
# Install the Claude Code CLI and the VS Code extension.
enabled = true

# Persist the login and settings in a named volume across rebuilds.
persist_config = true

# Project rules written to CLAUDE.md as a bullet list. Only used the first
# time CLAUDE.md is generated (or with --force) -- after that it's yours to
# edit directly and `generate` will not touch it.
rules = [
  "Always include a comment indicating that the file was generated or modified by Claude Code at the top or relevant section of any file you modify or create.",
]

# ---------------------------------------------------------------------------
# Read-only data mounts. Repeat the [[mounts]] block for each directory.
# "source" is a path on your machine; a leading "~/" becomes ${{localEnv:HOME}}/
# so the config stays portable across machines.
# ---------------------------------------------------------------------------
# [[mounts]]
# source = "~/Documents/project-data"
# target = "/data"
# readonly = true

[container]
# Shell commands appended to .devcontainer/setup.sh (run once, after create).
post_create = []

# Extensions installed inside the container. The Claude Code extension is
# added by its feature, so it does not need to be listed here. The Jupyter
# extension is included by default so .ipynb files work out of the box.
vscode_extensions = ["ms-python.python", "charliermarsh.ruff", "ms-toolsai.jupyter"]

# Extra dev container features: "feature-id" = {{ option = value }}.
# node, git and claude-code are added automatically.
[container.features]
# "ghcr.io/devcontainers/features/rust:1" = {{}}
'''


# --------------------------------------------------------------------------
# config handling
# --------------------------------------------------------------------------


class ConfigError(Exception):
    """Raised when the config file is missing required values or malformed."""


def slugify(name: str) -> str:
    cleaned = "".join(c if c.isalnum() else "-" for c in name.lower())
    return "-".join(part for part in cleaned.split("-") if part) or "project"


def load_config(path: Path) -> dict:
    if not path.exists():
        raise ConfigError(
            f"{path} not found. Run `python {Path(__file__).name} init` first."
        )
    with path.open("rb") as handle:
        try:
            config = tomllib.load(handle)
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(f"{path} is not valid TOML: {exc}") from exc
    validate(config)
    return config


def validate(config: dict) -> None:
    project = config.get("project", {})
    version = str(project.get("python_version", "3.13"))
    parts = version.split(".")
    if len(parts) < 2 or not all(part.isdigit() for part in parts):
        raise ConfigError(
            f'project.python_version must look like "3.13", got "{version}"'
        )

    platform = project.get("platform", "")
    if platform and "/" not in platform:
        raise ConfigError(
            f'project.platform must look like "linux/amd64", got "{platform}"'
        )

    for index, mount in enumerate(config.get("mounts", []), start=1):
        for key in ("source", "target"):
            if not mount.get(key):
                raise ConfigError(f"mounts[{index}] is missing `{key}`")
        if not str(mount["target"]).startswith("/"):
            raise ConfigError(
                f"mounts[{index}].target must be an absolute container path, "
                f'got "{mount["target"]}"'
            )

    venv = config.get("python", {}).get("venv_path", "/opt/venv")
    if not str(venv).startswith("/"):
        raise ConfigError(f'python.venv_path must be absolute, got "{venv}"')


def host_path(source: str) -> str:
    """Translate a host path into a portable devcontainer.json source."""
    source = source.strip()
    if source.startswith("~/"):
        return "${localEnv:HOME}/" + source[2:]
    if source == "~":
        return "${localEnv:HOME}"
    return source


# --------------------------------------------------------------------------
# renderers
# --------------------------------------------------------------------------


def render_dockerfile(config: dict) -> str:
    project = config.get("project", {})
    python = config.get("python", {})
    system = config.get("system", {})

    version = project.get("python_version", "3.13")
    platform = project.get("platform", "")
    venv = python.get("venv_path", "/opt/venv")
    uv_version = python.get("uv_version", "latest")
    apt = [str(p) for p in system.get("apt_packages", [])]

    from_prefix = f"--platform={platform} " if platform else ""
    lines = [
        "# syntax=docker/dockerfile:1",
        "# Generated by setup_devcontainer.py -- edit devcontainer_config.toml.",
        f"FROM {from_prefix}mcr.microsoft.com/devcontainers/python:{version}",
        "",
        "# uv, copied from the official distroless image (no curl | sh).",
        f"COPY --from=ghcr.io/astral-sh/uv:{uv_version} /uv /uvx /usr/local/bin/",
        "",
    ]

    if apt:
        joined = " \\\n        ".join(sorted(apt))
        lines += [
            "RUN apt-get update \\",
            "    && apt-get install -y --no-install-recommends \\",
            f"        {joined} \\",
            "    && apt-get clean \\",
            "    && rm -rf /var/lib/apt/lists/*",
            "",
        ]

    lines += [
        "# Build the environment outside the bind-mounted workspace.",
        f"ENV UV_PROJECT_ENVIRONMENT={venv} \\",
        "    UV_LINK_MODE=copy \\",
        "    UV_COMPILE_BYTECODE=1",
        "",
        "# Pre-create the volume mount points owned by the non-root user. A",
        "# named volume inherits ownership from the image path, so without this",
        "# it lands root-owned and both uv and Claude Code fail to write.",
        f"RUN mkdir -p {venv} /home/vscode/.claude \\",
        f"    && chown -R vscode:vscode {venv} /home/vscode/.claude",
        "",
        f"ENV PATH={venv}/bin:$PATH",
        "ENV DEVCONTAINER=true",
        "",
        "USER vscode",
        "",
    ]
    return "\n".join(lines)


def render_setup_sh(config: dict) -> str:
    python = config.get("python", {})
    container = config.get("container", {})
    venv = python.get("venv_path", "/opt/venv")
    extra = [str(c) for c in container.get("post_create", [])]

    lines = [
        "#!/usr/bin/env bash",
        "# Generated by setup_devcontainer.py -- edit devcontainer_config.toml.",
        "set -euo pipefail",
        "",
        'echo "==> Fixing volume ownership"',
        "# Volumes that already existed, or that predate a UID remap by the Dev",
        "# Containers extension, can come back owned by another user.",
        f'for dir in "{venv}" "${{CLAUDE_CONFIG_DIR:-$HOME/.claude}}"; do',
        '    if [ -d "$dir" ] && [ ! -w "$dir" ]; then',
        '        sudo chown -R "$(id -u):$(id -g)" "$dir"',
        "    fi",
        "done",
        "",
        'echo "==> Syncing the environment with uv"',
        "if [ -f uv.lock ]; then",
        "    uv sync --locked",
        "else",
        "    uv sync",
        "fi",
        "",
        'echo "==> Environment ready:"',
        "uv run python -c \"import sys; print(sys.version)\"",
        "",
    ]

    if extra:
        lines += ['echo "==> Project setup"'] + extra + [""]

    lines += ['echo "==> Done. Run \'claude\' to sign in."', ""]
    return "\n".join(lines)


def render_devcontainer_json(config: dict) -> str:
    project = config.get("project", {})
    python = config.get("python", {})
    claude = config.get("claude", {})
    container = config.get("container", {})

    name = project.get("name") or "devcontainer"
    platform = project.get("platform", "")
    venv = python.get("venv_path", "/opt/venv")
    claude_on = bool(claude.get("enabled", True))
    persist = bool(claude.get("persist_config", True))

    features: dict[str, dict] = {}
    if claude_on:
        features[NODE_FEATURE] = {}
        features[CLAUDE_FEATURE] = {}
    features[GIT_FEATURE] = {}
    for feature_id, options in container.get("features", {}).items():
        features[feature_id] = options if isinstance(options, dict) else {}

    build: dict[str, object] = {"dockerfile": "Dockerfile"}
    if platform:
        # build.options pins the feature-layer build; runArgs alone does not
        # reach it, which produces "pull access denied" on a mismatched host.
        build["options"] = [f"--platform={platform}"]

    mounts = [f"source=uv-venv-${{devcontainerId}},target={venv},type=volume"]
    if claude_on and persist:
        mounts.append(
            "source=claude-code-config-${devcontainerId},"
            "target=/home/vscode/.claude,type=volume"
        )
    for mount in config.get("mounts", []):
        parts = [
            f"source={host_path(str(mount['source']))}",
            f"target={mount['target']}",
            "type=bind",
            "consistency=cached",
        ]
        if mount.get("readonly", True):
            parts.append("readonly")
        mounts.append(",".join(parts))

    container_env = {"UV_PROJECT_ENVIRONMENT": venv, "UV_LINK_MODE": "copy"}
    if claude_on and persist:
        container_env["CLAUDE_CONFIG_DIR"] = "/home/vscode/.claude"

    payload: dict[str, object] = {
        "name": name,
        "build": build,
        "features": features,
        "remoteUser": "vscode",
        "mounts": mounts,
        "containerEnv": container_env,
        "postCreateCommand": "bash .devcontainer/setup.sh",
        "customizations": {
            "vscode": {
                "extensions": list(container.get("vscode_extensions", [])),
                "settings": {
                    "python.defaultInterpreterPath": f"{venv}/bin/python",
                    "python.terminal.activateEnvironment": False,
                },
            }
        },
    }
    if platform:
        payload["runArgs"] = [f"--platform={platform}"]

    header = (
        "// Generated by setup_devcontainer.py -- do not edit by hand.\n"
        f"// Edit {CONFIG_NAME} and re-run: "
        "python setup_devcontainer.py generate --force\n"
    )
    return header + json.dumps(payload, indent=2) + "\n"


def render_pyproject(config: dict) -> str:
    project = config.get("project", {})
    python = config.get("python", {})

    name = slugify(project.get("name") or "project")
    version = project.get("python_version", "3.13")
    packages = [str(p) for p in python.get("packages", [])]
    dev = [str(p) for p in python.get("dev_packages", [])]

    def toml_list(items: list[str]) -> str:
        if not items:
            return "[]"
        body = "".join(f'\n    "{item}",' for item in items)
        return f"[{body}\n]"

    return f"""\
[project]
name = "{name}"
version = "0.1.0"
requires-python = ">={version}"
dependencies = {toml_list(packages)}

[dependency-groups]
dev = {toml_list(dev)}

[tool.uv]
# Treat the repo as a plain workspace, not an installable package. Remove this
# (and add a [build-system]) if you want `import {name.replace("-", "_")}` to
# resolve from an installed distribution.
package = false
"""


def render_claude_md(config: dict) -> str:
    project = config.get("project", {})
    claude = config.get("claude", {})
    name = project.get("name") or "this project"
    rules = [str(r) for r in claude.get("rules", [])]

    lines = [
        f"# {name}",
        "",
        "Global rules for Claude Code in this project. Edit freely -- this file is",
        "yours; re-running `generate` will not overwrite it unless you pass --force.",
    ]
    if rules:
        lines.append("")
        lines += [f"- {rule}" for rule in rules]
    lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# file writing
# --------------------------------------------------------------------------


def write(
    path: Path,
    content: str,
    *,
    force: bool,
    dry_run: bool,
    executable: bool = False,
    skip_if_exists: bool = False,
) -> str:
    exists = path.exists()
    if exists:
        current = path.read_text()
        if current == content:
            return "unchanged"
        if skip_if_exists and not force:
            return "kept (exists; --force to replace)"
        if not force:
            return "SKIPPED (exists; --force to overwrite)"
    if dry_run:
        return "would write" if exists else "would create"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    if executable:
        path.chmod(0o755)
    return "updated" if exists else "created"


def cmd_init(args: argparse.Namespace) -> int:
    repo = Path(args.repo).resolve()
    target = repo / CONFIG_NAME
    if target.exists() and not args.force:
        print(f"{target} already exists. Use --force to reset it to defaults.")
        return 1
    content = DEFAULT_CONFIG.format(name=repo.name)
    if args.dry_run:
        print(f"would create {target}")
        return 0
    target.write_text(content)
    print(f"created {target}")
    print("\nEdit it, then run:  python setup_devcontainer.py generate")
    return 0


def cmd_generate(args: argparse.Namespace) -> int:
    repo = Path(args.repo).resolve()
    config_path = Path(args.config) if args.config else repo / CONFIG_NAME
    config = load_config(config_path)

    dc = repo / ".devcontainer"
    results = [
        (
            dc / "devcontainer.json",
            write(
                dc / "devcontainer.json",
                render_devcontainer_json(config),
                force=args.force,
                dry_run=args.dry_run,
            ),
        ),
        (
            dc / "Dockerfile",
            write(
                dc / "Dockerfile",
                render_dockerfile(config),
                force=args.force,
                dry_run=args.dry_run,
            ),
        ),
        (
            dc / "setup.sh",
            write(
                dc / "setup.sh",
                render_setup_sh(config),
                force=args.force,
                dry_run=args.dry_run,
                executable=True,
            ),
        ),
        (
            repo / "pyproject.toml",
            write(
                repo / "pyproject.toml",
                render_pyproject(config),
                force=args.force,
                dry_run=args.dry_run,
                skip_if_exists=True,
            ),
        ),
        (
            repo / "CLAUDE.md",
            write(
                repo / "CLAUDE.md",
                render_claude_md(config),
                force=args.force,
                dry_run=args.dry_run,
                skip_if_exists=True,
            ),
        ),
    ]

    width = max(len(str(path.relative_to(repo))) for path, _ in results)
    for path, status in results:
        print(f"  {str(path.relative_to(repo)):<{width}}  {status}")

    for mount in config.get("mounts", []):
        source = str(mount["source"])
        expanded = Path(source).expanduser()
        if not expanded.exists():
            print(f"\n  warning: mount source does not exist yet: {expanded}")

    if any("SKIPPED" in status for _, status in results):
        print("\nSome files already existed. Re-run with --force to overwrite.")

    if not args.dry_run:
        print(
            "\nNext: open the repo in VS Code and run\n"
            '  "Dev Containers: Reopen in Container"\n'
            "Then, in the container terminal, run `claude` to sign in."
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="setup_devcontainer.py",
        description=(
            "Generate a sandboxed uv + Claude Code dev container from "
            f"{CONFIG_NAME}."
        ),
    )
    parser.add_argument(
        "--repo",
        default=".",
        help="Repository root (default: current directory).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init", help=f"Write a default {CONFIG_NAME}.")
    init.add_argument("--force", action="store_true", help="Reset to defaults.")
    init.add_argument("--dry-run", action="store_true")
    init.set_defaults(func=cmd_init)

    gen = sub.add_parser("generate", help="Render the dev container files.")
    gen.add_argument("--config", help=f"Path to {CONFIG_NAME}.")
    gen.add_argument("--force", action="store_true", help="Overwrite existing files.")
    gen.add_argument("--dry-run", action="store_true")
    gen.set_defaults(func=cmd_generate)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

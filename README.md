# Sandboxed dev container for Python + uv + Claude Code

`setup_devcontainer.py` generates a VS Code dev container for this repository:
a pinned Python image, a [uv](https://docs.astral.sh/uv/)-managed environment,
and the Claude Code CLI, all running in a container rather than on your
machine. You describe what you want in `devcontainer_config.toml`; the script
renders the files that the Dev Containers extension actually reads.

The config is the source of truth. Everything under `.devcontainer/` is
generated and safe to delete and re-create.

---

## Requirements

On your own machine, not in the container:

- **Docker** — Docker Desktop on macOS/Windows, Docker Engine on Linux
- **VS Code** with the **Dev Containers** extension (`ms-vscode-remote.remote-containers`)
- **Python 3.11 or newer** to run the generator (it uses `tomllib`)

Nothing else. Python, `uv`, Node, and the `claude` CLI are all installed
inside the container.

---

## Quick start

```bash
python setup_devcontainer.py init        # writes devcontainer_config.toml
$EDITOR devcontainer_config.toml         # adjust to taste
python setup_devcontainer.py generate    # renders the dev container
```

Then in VS Code: open this folder, and when prompted click **Reopen in
Container** (or run **Dev Containers: Reopen in Container** from the Command
Palette). The first build takes a few minutes.

Once it finishes, open a terminal with ``Ctrl+` `` and run:

```bash
claude
```

Follow the browser sign-in. If the browser completes but the terminal never
returns, copy the code shown in the browser and paste it at the prompt.

---

## Commands

| Command | What it does |
| --- | --- |
| `init` | Write a default `devcontainer_config.toml`. Won't overwrite an existing one without `--force`. |
| `generate` | Render `.devcontainer/`, `pyproject.toml`, and `CLAUDE.md` from the config. |
| `generate --force` | Overwrite generated files. Use this after every config change. |
| `generate --dry-run` | Report what differs without writing anything. Combine with `--force` to see exactly which files would be rewritten. |
| `--repo PATH` | Operate on a different repository root (default: current directory). |
| `--config PATH` | Read the config from somewhere other than the repo root. |

`generate` is idempotent — re-running it with no config changes reports
`unchanged` and touches nothing.

---

## What gets generated

```
.devcontainer/
  devcontainer.json   # image build, features, mounts, environment
  Dockerfile          # base image, uv, apt packages, volume ownership
  setup.sh            # postCreateCommand: ownership fixes, uv sync, your hooks
pyproject.toml         # only if absent (or with --force)
CLAUDE.md              # only if absent (or with --force) -- global rules for Claude Code
```

Commit all of these. They are what makes the environment reproducible for
anyone else who clones the repo, and `uv.lock` (created on the first
`uv sync`) should be committed too.

---

## Configuring it

Everything below lives in `devcontainer_config.toml`. After any change, run
`python setup_devcontainer.py generate --force` and then **Dev Containers:
Rebuild Container**.

### `[project]`

| Key | Meaning |
| --- | --- |
| `name` | Container name shown in VS Code. |
| `python_version` | Selects `mcr.microsoft.com/devcontainers/python:<version>` and sets `requires-python`. |
| `platform` | Force an architecture, e.g. `"linux/amd64"`. Leave empty to build natively. |

Set `platform` only if the toolchain genuinely requires it — a conda lock file
pinned to `linux-64`, or a dependency with no `aarch64` wheels. On Apple
Silicon it means every build and every process runs under emulation, which is
substantially slower. If you do set it, turn on **Use Rosetta for x86/amd64
emulation** in Docker Desktop's settings.

### `[python]`

| Key | Meaning |
| --- | --- |
| `packages` | Runtime dependencies → `[project.dependencies]` in `pyproject.toml`. |
| `dev_packages` | Tooling → `[dependency-groups].dev`. Installed by `uv sync`, not by consumers. |
| `venv_path` | Where uv builds the environment. Default `/opt/venv`. |
| `uv_version` | Tag from `ghcr.io/astral-sh/uv`. Pin it (e.g. `"0.9.3"`) for a fully reproducible image. |

The default package list is the geopandas stack. Those wheels bundle GEOS,
PROJ and GDAL, so no system packages are needed for them.

**Once `pyproject.toml` exists, it wins.** `generate` will not overwrite it,
so from that point on edit dependencies in `pyproject.toml` (or with
`uv add`), not in this config. The `packages` list only seeds the initial
file.

### `[system]`

`apt_packages` is a list of Debian packages installed into the image. Empty by
default. Add entries here when a wheel isn't enough — `gdal-bin` for
`ogr2ogr` and friends, `libpq-dev` to build `psycopg` from source, and so on.

### `[claude]`

| Key | Meaning |
| --- | --- |
| `enabled` | Install the Claude Code CLI and its VS Code extension. |
| `persist_config` | Keep the login and settings in a named volume across rebuilds. |
| `rules` | Bullet list written to `CLAUDE.md` -- global rules for Claude Code in this project. |

With `persist_config = false` you will re-authenticate after every rebuild.
See below for what `rules` does and how `CLAUDE.md` is kept in sync with it.

### `[claude]` rules and `CLAUDE.md`

`CLAUDE.md`, generated once at the repo root, is what Claude Code reads
automatically at the start of every session — project-wide instructions that
apply no matter what you type. Use it for anything you'd otherwise have to
repeat in every prompt: coding conventions, things to avoid, steps required
after finishing a task, and so on.

To add a rule for a brand-new project, list it in `devcontainer_config.toml`
before the first `generate`:

```toml
[claude]
rules = [
  "Always include a comment indicating that the file was generated or modified by Claude Code at the top or relevant section of any file you modify or create.",
  "Run `ruff check` before considering a Python change done.",
]
```

Each entry becomes a bullet in `CLAUDE.md`. Same rule as `pyproject.toml`:
**once `CLAUDE.md` exists, it wins.** `generate` will not touch it again
without `--force` (and `--force` would discard any edits you've made), so
`rules` only seeds the initial file — after that, edit `CLAUDE.md` directly.
It's plain markdown; headings, code fences, and more bullets are all fine.

### `[[mounts]]`

Repeat the block for each host directory you want visible in the container:

```toml
[[mounts]]
source = "~/Documents/project-data"
target = "/data"
readonly = true
```

`source` is a path on your machine; a leading `~/` is translated to
`${localEnv:HOME}/` so the config stays portable across machines. `target` is
an absolute path in the container. `readonly` defaults to `true` — leave it
that way for reference data, since Claude Code can write to anything mounted
read-write.

`generate` warns if a source path doesn't exist yet. That's a warning, not an
error; the mount will fail at container start if it's still missing.

### `[container]`

| Key | Meaning |
| --- | --- |
| `post_create` | Shell commands appended to `setup.sh`, run once after the container is created. |
| `vscode_extensions` | Extensions installed inside the container. |
| `features` | Extra dev container features as `"feature-id" = { options }`. |

`node`, `git`, and `claude-code` features are added automatically — don't list
them again.

---

## Updating an existing container

Two different things change over the life of a project, and they take
different paths.

### Dependencies: no rebuild

Once `pyproject.toml` exists it is the source of truth for packages, and uv
manages it directly. Inside the container:

```bash
uv add geoalchemy2                # adds to pyproject.toml, updates uv.lock, installs
uv add --dev pytest-cov           # dev dependency group
uv remove matplotlib
uv sync                           # after editing pyproject.toml by hand
uv lock --upgrade                 # refresh pinned versions within your constraints
```

These take effect immediately in the running container. Nothing needs
regenerating and nothing needs rebuilding. Commit both `pyproject.toml` and
`uv.lock`.

Restart the Python language server (**Python: Restart Language Server**) if
VS Code doesn't pick up new imports right away.

### Rules: no rebuild

Once `CLAUDE.md` exists it is the source of truth for rules, the same way
`pyproject.toml` is for packages. Edit it directly:

```bash
$EDITOR CLAUDE.md    # add, remove, or reword a bullet
```

Rules take effect the next time you start a `claude` session — no
`generate`, no rebuild. `CLAUDE.md` is a plain file read from the repo, not
something baked into the container image. `devcontainer_config.toml`'s
`claude.rules` only matters before `CLAUDE.md` exists (or after `--force`);
after that, editing it has no effect until you regenerate with `--force`,
which would also discard any manual edits.

### Everything else: edit, regenerate, rebuild

Anything that shapes the container itself lives in
`devcontainer_config.toml`. The cycle is always the same three steps:

```bash
$EDITOR devcontainer_config.toml
python setup_devcontainer.py generate --force
```

then **Dev Containers: Rebuild Container** from the Command Palette.

Skipping the regenerate step is the usual mistake — the extension reads
`.devcontainer/`, never the TOML file, so an un-regenerated config change has
no effect at all. And editing `.devcontainer/` directly works until the next
`generate --force` silently discards it.

Before rebuilding, it's worth seeing what actually changed:

```bash
python setup_devcontainer.py generate --dry-run   # what would change
python setup_devcontainer.py generate --force
git diff .devcontainer/                           # review, then rebuild
```

### What each kind of change needs

| Change | How to apply |
| --- | --- |
| Add or remove a package | `uv add` / `uv remove` in the container |
| New `[[mounts]]` entry, or changing a mount's path or `readonly` | regenerate → rebuild |
| `system.apt_packages` | regenerate → rebuild |
| `project.python_version` | regenerate → **also edit `requires-python` in `pyproject.toml`** → rebuild |
| `project.platform` | regenerate → **Rebuild Without Cache** |
| `container.features`, `vscode_extensions` | regenerate → rebuild |
| `container.post_create` | regenerate → rebuild, or run `bash .devcontainer/setup.sh` to apply now |
| `python.venv_path`, `claude.persist_config` | regenerate → rebuild (creates a new volume; see below) |
| `python.packages` / `dev_packages` | no effect once `pyproject.toml` exists — use `uv add` instead |
| `claude.rules` | no effect once `CLAUDE.md` exists — edit `CLAUDE.md` directly, no rebuild needed |

`post_create` deserves a note: `setup.sh` runs on container *create*, not on
every start. Running it by hand is equivalent and much faster than a rebuild
while you're iterating on it.

### Adding a data mount

A worked example, since this is the most common config change:

```toml
[[mounts]]
source = "~/Documents/parcels-2026"
target = "/data/parcels"
readonly = true
```

Then regenerate and rebuild. Verify inside the container:

```bash
ls /data/parcels
touch /data/parcels/probe    # should fail with "Read-only file system"
```

If the container fails to start with `bind source path does not exist`, the
host path in the config is wrong or the directory hasn't been created yet.
The extension mounts with `--mount type=bind`, which errors on a missing
source rather than creating it, so this surfaces at container start rather
than as a silently empty directory. `generate` also warns at render time when
a source doesn't exist. Check the expanded path in
`.devcontainer/devcontainer.json` — `~/` becomes `${localEnv:HOME}/`, which
is resolved from the environment VS Code was launched with.

### Volumes left behind

Changing `venv_path`, or turning `persist_config` off and on, points the
container at a different volume. The old one keeps taking up disk and, if you
switch back, still holds stale contents. To see and clear them:

```bash
docker volume ls | grep -E 'uv-venv|claude-code-config'
docker volume rm <name>
```

Removing the venv volume is always safe — `uv sync` rebuilds it on the next
create. Removing the Claude config volume means signing in again.

Note that volume names are derived from `${devcontainerId}`, which is
computed from the dev container configuration. Some config changes therefore
produce a new ID and a fresh, empty volume — if you find yourself
re-authenticating with Claude after a rebuild, this is why, and it's expected
rather than a fault.

### When someone else changes the config

`.devcontainer/` is committed, so a teammate pulling your changes does not
need to run the generator at all — they just rebuild. Running
`generate --force` after a pull should be a no-op; if it reports `updated`,
someone edited `.devcontainer/` by hand or forgot to regenerate, and the diff
will show which.

---

## How the repository is mounted

The Dev Containers extension bind-mounts the folder you opened to
`/workspaces/<repo-name>`. This is a bind mount, not a copy: the `.git`
directory inside the container **is** the one on your machine. Edits appear
instantly in `git status` on the host, and commits made in either place are
visible from the other.

Two implications:

- Git operations run inside the container are real. A `git reset --hard` there
  rewrites your actual working copy. The container isolates the rest of your
  filesystem, not this repository — if you want Claude Code working somewhere
  disposable, create a branch.
- Credentials are forwarded, not mounted. VS Code shares your git credential
  helper and ssh-agent into the container, so `git push` works without copying
  `~/.ssh` in. Don't mount secrets as `[[mounts]]`.

The environment at `venv_path` and Claude's config at `~/.claude` live in
named Docker volumes with no host path, so neither can leak into `git status`.

---

## Accessing files outside the repository

Inside the container, use the integrated terminal — `code /opt/venv/pyvenv.cfg`
opens any container path in the current window, and **File → Add Folder to
Workspace** browses the container filesystem while you're connected.

Files on your own machine that aren't under this repository are genuinely
absent from the container until you add a `[[mounts]]` entry and rebuild.

---

## Troubleshooting

**`Failed to install Node.js and npm` during the build.**
Debian ships `nodejs` and `npm` as separate packages, so the Claude Code
feature's own fallback install can fail. The generated config already declares
the `node:1` feature ahead of it; if you see this, you're probably using a
hand-edited `devcontainer.json`. Regenerate.

**`pull access denied for vsc-...-features` when the container starts.**
The image was built for one architecture and run with `--platform` set to
another. `runArgs` alone doesn't reach the feature-layer build. Setting
`platform` in the config emits the pin in all three required places; if you
added `--platform` by hand, remove it and use the config key instead.

**`Failed to retrieve auth status after login`.**
Login succeeded but the credentials couldn't be written. Usually the
`~/.claude` volume is owned by the wrong user. Check inside the container:

```bash
ls -ld "$CLAUDE_CONFIG_DIR" && touch "$CLAUDE_CONFIG_DIR/.probe"
```

`setup.sh` repairs this automatically on create, so a rebuild normally clears
it. If the volume is stale from an earlier configuration, delete it:

```bash
docker volume ls | grep claude-code-config
docker volume rm <name>
```

Running `claude` in the terminal instead of the extension panel gives a more
specific error; `claude /status` shows whether a token was actually stored.

**`detected dubious ownership in repository`.**
A side effect of the extension remapping the container user's UID. Fix it once
per rebuild by adding this to `post_create`:

```toml
post_create = ['git config --global --add safe.directory "$(pwd)"']
```

`post_create` entries are shell, so use `$(pwd)` — `setup.sh` runs with the
workspace folder as its working directory. Dev container variables like
`${containerWorkspaceFolder}` are only substituted inside `devcontainer.json`
and expand to nothing here.

**Dependency changes aren't showing up.**
`uv sync` runs on container *create*, not on every start. After editing
`pyproject.toml`, run `uv sync` in the terminal — no rebuild needed.

**Mount or feature changes aren't taking effect.**
Those require **Dev Containers: Rebuild Container**, not just a window reload.
If a build seems to be replaying a stale layer, use **Rebuild Container
Without Cache**.

---

## A note on sandboxing

The container is a real boundary, but not an absolute one. Claude Code can
modify anything in the bind-mounted workspace — which is your actual working
copy — and reach anything the container's network allows. Mount data
read-only where you can, use repository-scoped tokens rather than long-lived
credentials, and keep an eye on what it does.


# Sandboxed dev container for Python + uv + Claude Code

This template sets up a **dev container**: an isolated, disposable Docker
environment that VS Code can open your project inside of, with a pinned
Python version, a [uv](https://docs.astral.sh/uv/)-managed environment, and
the Claude Code CLI already installed. You do your work inside that
container instead of directly on your machine, so a bad dependency or a
stray command can't touch anything outside the project.

You don't hand-write the container setup. You describe what you want in a
small config file (`devcontainer_config.toml`), and a script
(`setup_devcontainer.py`) turns that into the files VS Code actually reads.
The config is the source of truth — everything under `.devcontainer/` is
generated, and safe to delete and re-create at any time.

New to Docker or dev containers? You don't need to know how they work to
follow this README — just follow the steps in order. If you want the
background later, VS Code's own
[dev containers guide](https://code.visualstudio.com/docs/devcontainers/containers)
is a good primer.

---

## Requirements

Install these on your own machine, not inside the container:

- **Docker** — [Docker Desktop](https://www.docker.com/products/docker-desktop/)
  on macOS/Windows, Docker Engine on Linux. Install it, then open it once so
  it's running in the background (you'll see its icon in your system tray or
  menu bar).
- **VS Code** with the **Dev Containers** extension. Open the Extensions
  panel (`Ctrl+Shift+X` / `Cmd+Shift+X`), search for "Dev Containers", and
  install the one published by Microsoft (`ms-vscode-remote.remote-containers`).
- **Python 3.11 or newer**, just to run the setup script once on your own
  machine.

That's it. You do not need `uv`, Node, or the `claude` CLI installed
locally — all of that gets installed *inside* the container automatically.

---

## Quick start

This repository is a **template**, not something you work in directly.

You
copy **one file** out of it — `setup_devcontainer.py` — into the project you want to set up, then run it from there.

*All other files in this repository are examples to demonstrate the product of running this setup script. You don't need to copy them.*

1. **Copy `setup_devcontainer.py` into your project.** Copy and paste it using your file explorer, or copy it on the command line from your project's root folder:

   ```bash
   cp /path/to/ncsg-devcontainer-template/setup_devcontainer.py .
   ```

   (Substitute wherever you cloned or downloaded this template. The script
   is self-contained — it's the only file you need to copy.)

2. **Generate a config, then the container files**, still from your
   project's root:

   ```bash
   python setup_devcontainer.py init        # writes devcontainer_config.toml
   $EDITOR devcontainer_config.toml         # adjust to taste -- see "Configuring it" below
   python setup_devcontainer.py generate    # renders the dev container
   ```

   The defaults work as-is if you just want to try it out — you can always
   come back and change `devcontainer_config.toml` later.

3. **Open the project in VS Code.** A popup should appear in the
   bottom-right offering to **Reopen in Container** — click it. If it
   doesn't appear, open the Command Palette (`Ctrl+Shift+P` / `Cmd+Shift+P`)
   and run **Dev Containers: Reopen in Container**. The first build takes a
   few minutes; VS Code shows progress in a log panel.

4. **Sign in to Claude Code.** Once the build finishes, open a terminal
   inside VS Code (``Ctrl+` ``) and run:

   ```bash
   claude
   ```

   Follow the browser sign-in. If the browser completes but the terminal
   never returns, copy the code shown in the browser and paste it at the
   prompt.

5. **(Optional) Connect to Hold My Lid.** If you use the Hold My Lid app on
   your Mac to see when Claude Code is working, see [Hold My
   Lid](#hold-my-lid) below to wire up this container.

---

## Commands

Use `init` once at the beginning of your project, then `generate` whenever you change
the config. The rest are there for when you need them.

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

Running `generate` creates these files in your project:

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

Everything below lives in `devcontainer_config.toml`, in the root of your
own project (not this template repo). After any change, run
`python setup_devcontainer.py generate --force` and then **Dev Containers:
Rebuild Container**.

### `[project]`

| Key | Meaning |
| --- | --- |
| `name` | Container name shown in VS Code. |
| `python_version` | Selects `mcr.microsoft.com/devcontainers/python:<version>` and sets `requires-python`. |
| `platform` | Force an architecture, e.g. `"linux/amd64"`. Leave empty to build natively. |

Leave `platform` empty unless something specifically requires a particular
architecture (see [Advanced](#advanced) for why you might set it).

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

`apt_packages` is a list of Debian packages installed into the image. Empty
by default. Add entries here when a Python package's wheel isn't enough on
its own — `gdal-bin` for `ogr2ogr` and friends, `libpq-dev` to build
`psycopg` from source, and so on.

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

Use this if you have data on your own machine that you want visible inside
the container without copying it into the repo (a folder of reference
shapefiles, say). Repeat the block for each directory:

```toml
[[mounts]]
source = "~/Documents/project-data"
target = "/data"
readonly = true
```

`source` is a path on your machine; a leading `~/` is translated
automatically so the config stays portable across machines. `target` is
where it shows up inside the container. `readonly` defaults to `true` —
leave it that way for reference data, since Claude Code can write to
anything mounted read-write.

### `[container]`

| Key | Meaning |
| --- | --- |
| `post_create` | Shell commands appended to `setup.sh`, run once after the container is created. |
| `vscode_extensions` | Extensions installed inside the container. |
| `features` | Extra dev container features as `"feature-id" = { options }`. |

`node`, `git`, and `claude-code` features are added automatically — don't
list them again.

---

<!-- Section added by Claude Code -->
## Notebooks

Jupyter notebooks work out of the box — no extra setup. The default config
installs the **Jupyter** VS Code extension (`ms-toolsai.jupyter`) and adds
`ipykernel` to `dev_packages`, so the `uv`-managed environment at
`venv_path` is ready to use as a kernel as soon as the container builds.

Open or create a `.ipynb` file and click **Select Kernel** in the top
right. VS Code usually suggests the right one automatically, since it's the
same interpreter set as `python.defaultInterpreterPath`; if not, pick it
manually under **Python Environments** — it's the one at `venv_path`
(`/opt/venv/bin/python` by default).

Packages a notebook needs are managed the same way as anywhere else in the
project — `uv add` them (see
[Dependencies: no rebuild](#dependencies-no-rebuild)). There's no separate
kernel to install or update: the kernel *is* the project's environment, so
a fresh `import` works right after `uv sync` finishes, no restart needed
beyond VS Code's own **Restart Kernel** if the notebook process already had
the old package cached.

If `ipykernel` stops showing up as a kernel option, check that it's still
listed in `dev_packages` (it ships there by default and only disappears if
you remove it) and that you've run `uv sync` since the last change.

---

<!-- Section added by Claude Code -->
## Hold My Lid

Lets the Hold My Lid app on your Mac see when Claude Code is working
inside this container. Tested with Docker Desktop for Mac; other Docker
setups may not provide `host.docker.internal`.

**How it works:** Claude Code hooks run a small script in the container,
which posts to the app on your Mac. It sends the event, state, session ID,
folder and terminal name. It never sends prompts or tool output.

This is a one-time, per-container setup step, not something
`devcontainer_config.toml` / `generate` manages, since it only touches
`~/.claude/settings.json` and a `holdmylid` folder alongside it. If
`claude.persist_config` is `true`, that folder lives on the same volume as
your login and survives rebuilds; otherwise repeat the setup after each
rebuild, same as signing in again.

### Before you start

- On the Mac, turn on Claude Code in Hold My Lid, and keep the app running.
- The container needs `bash`, `curl` and `jq`. On Debian or Ubuntu:
  `sudo apt-get update && sudo apt-get install -y curl jq`
- Run everything in the container as the user who runs Claude Code.
- For the setup to survive rebuilds, that user's Claude folder (`~/.claude`,
  or `$CLAUDE_CONFIG_DIR` if set) must be on a volume -- i.e.
  `claude.persist_config = true` in `devcontainer_config.toml`. Otherwise,
  repeat the setup after each rebuild.

### 1. Install the hooks (in the container)

Paste this whole block into a bash terminal, or ask Claude Code in that
container to run it. It is safe to run again, and keeps your other
settings and hooks.

```bash
bash <<'INSTALL'
set -euo pipefail
for tool in curl jq; do
  command -v "$tool" >/dev/null || { echo "Install $tool first." >&2; exit 1; }
done
CONFIG="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
DIR="$CONFIG/holdmylid"
SETTINGS="$CONFIG/settings.json"
mkdir -p "$DIR"
chmod 700 "$DIR"

cat > "$DIR/cc-event-hook.sh" <<'HOOK'
#!/bin/bash
# Container version of Hold My Lid's cc-event-hook.sh: tells the app on the
# Mac whether Claude is working. Sends only event, state, session ID and
# folder; never prompts or tool output. Needs env.sh (the app's port and
# token), copied here by the owner.
EVENT="${1:-Unknown}"
ENV_FILE="$(dirname "$0")/env.sh"
INPUT=$(cat 2>/dev/null || true)
[ -f "$ENV_FILE" ] && . "$ENV_FILE"
if [ -z "${HOLDMYLID_HOOK_TEST:-}" ]; then
  [ -n "${HOLDMYLID_PORT:-}" ] && [ -n "${HOLDMYLID_TOKEN:-}" ] || exit 0
fi

case "$EVENT" in
  UserPromptSubmit|PreToolUse|PostToolUse|PostToolUseFailure|SubagentStart|SubagentStop) STATE="Working" ;;
  Notification) STATE="Waiting" ;;
  *) STATE="Idle" ;;
esac

# pid 0: a container process ID means nothing on the Mac.
PAYLOAD=$(printf '%s' "$INPUT" | jq -c --arg e "$EVENT" --arg s "$STATE" --arg t "${TERM_PROGRAM:-}" \
  '{agent:"claude-code", session_id:(.session_id // "container"), state:$s, event:$e, pid:0, cwd:(.cwd // ""), terminal:$t}' 2>/dev/null) || exit 0
[ -n "$PAYLOAD" ] || exit 0
[ -n "${HOLDMYLID_HOOK_TEST:-}" ] && { printf '%s' "$PAYLOAD"; exit 0; }

post() {
  # The token goes in through stdin so it doesn't show in the process list.
  printf 'header = "X-Holdmylid-Token: %s"\n' "$HOLDMYLID_TOKEN" |
    curl -sS --noproxy '*' --connect-timeout 0.25 --max-time 1 -o /dev/null -K - \
      -H "Content-Type: application/json" -H "Host: 127.0.0.1:$1" \
      -d "$PAYLOAD" "http://host.docker.internal:$1/event" >/dev/null 2>&1
}
post "$HOLDMYLID_PORT" || { [ "$HOLDMYLID_PORT" != 7824 ] && post 7824; }
exit 0
HOOK
chmod 700 "$DIR/cc-event-hook.sh"

[ -s "$SETTINGS" ] || echo '{}' > "$SETTINGS"
cp -p "$SETTINGS" "$DIR/settings.backup.$(date +%Y%m%d_%H%M%S).json"
NEW="$(mktemp "$DIR/new.XXXXXX")"
trap 'rm -f "$NEW"' EXIT
jq --arg script "$DIR/cc-event-hook.sh" '
  reduce ("Notification","PostToolUse","PostToolUseFailure","PreToolUse",
          "SessionEnd","SessionStart","Stop","SubagentStart","SubagentStop",
          "UserPromptSubmit") as $e (.;
    .hooks[$e] = (
      [(.hooks[$e] // [])[]
        | .hooks |= map(select((.command // "") | contains("holdmylid/") and contains("cc-event-hook.sh") | not))
        | select(.hooks | length > 0)]
      + [{hooks: [{type: "command", command: ("\"" + $script + "\" " + $e), timeout: 5}]}]))
' "$SETTINGS" > "$NEW"
cat "$NEW" > "$SETTINGS"

CODE="$(curl -sS --noproxy '*' --max-time 3 -o /dev/null -w '%{http_code}' \
  http://host.docker.internal:7824/ 2>/dev/null || true)"
case "$CODE" in
  ""|000) echo "Warning: no answer from Hold My Lid on port 7824 (its usual port)." ;;
  *) echo "Something on the Mac answers on port 7824." ;;
esac
echo "Installed. Now run this on your Mac:"
echo
echo "docker exec -i -u $(id -un) $(hostname) sh -c 'umask 077; cat > \"$DIR/env.sh\"' < ~/.config/holdmylid/env.sh"
INSTALL
```

### 2. Copy the app's token (on the Mac)

Run the `docker exec` command the installer printed, in Terminal on the
Mac. It copies the app's port and token (its password) without showing
them. If it says there is no such container, find the right name with
`docker ps` and put it in place of the ID.

The token is then readable by programs running as that user in the
container, including Claude. Don't commit it or paste it into a chat.

### 3. Test it

Quit Claude sessions on the Mac. Start a **new** Claude session in the
container and ask for something that takes a minute. Hold My Lid should
show Claude Code as working, then idle.

### If it doesn't work

| Problem | Try |
|---|---|
| Nothing shows up | Check that `env.sh` is in the `holdmylid` folder, then start a new Claude session. |
| The installer warns about port 7824 | Check that the app is running. If `env.sh` sets another port, the hook uses that one first. |
| It worked, then stopped | The app may have changed its token or port. Repeat step 2. |
| It stopped after a rebuild | If `holdmylid` is gone, repeat steps 1 and 2. |

### Remove it

Delete the entries containing `holdmylid/cc-event-hook.sh` from
`settings.json` in the Claude folder first, then delete the `holdmylid`
folder there.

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
`generate`, no rebuild. `devcontainer_config.toml`'s `claude.rules` only
matters before `CLAUDE.md` exists (or after `--force`).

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
no effect at all.

Before rebuilding, it's worth seeing what actually changed:

```bash
python setup_devcontainer.py generate --dry-run   # what would change
python setup_devcontainer.py generate --force
git diff .devcontainer/                           # review, then rebuild
```

The full reference for which changes need what is in
[Advanced](#advanced).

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
host path in the config is wrong or the directory hasn't been created yet —
`generate` also warns about this at render time.

---

## Troubleshooting

**`Failed to install Node.js and npm` during the build.**
Debian ships `nodejs` and `npm` as separate packages, so the Claude Code
feature's own fallback install can fail. The generated config already declares
the `node:1` feature ahead of it; if you see this, you're probably using a
hand-edited `devcontainer.json`. Regenerate.

**`pull access denied for vsc-...-features` when the container starts.**
The image was built for one architecture and run with `--platform` set to
another. Setting `platform` in the config emits the pin in all three
required places; if you added `--platform` by hand, remove it and use the
config key instead.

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

---

## Advanced

This section covers internals you don't need for day-to-day use: why the
container is set up the way it is, what to do about disk cruft it leaves
behind, and a full reference table for config changes. Skip it until you
need it.

### Full reference: what each kind of change needs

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
every start. Running it by hand (`bash .devcontainer/setup.sh`) is
equivalent and much faster than a rebuild while you're iterating on it.

### Why `platform` matters, and its cost

Set `platform` only if the toolchain genuinely requires it — a conda lock
file pinned to `linux-64`, or a dependency with no `aarch64` wheels. On
Apple Silicon it means every build and every process runs under emulation,
which is substantially slower. If you do set it, turn on **Use Rosetta for
x86/amd64 emulation** in Docker Desktop's settings. Note also that
`runArgs` alone doesn't reach the feature-layer build — `platform` in the
config emits the pin in all three places that actually need it.

### How the repository is mounted

The Dev Containers extension bind-mounts the folder you opened to
`/workspaces/<repo-name>`. This is a bind mount, not a copy: the `.git`
directory inside the container **is** the one on your machine. Edits appear
instantly in `git status` on the host, and commits made in either place are
visible from the other.

Two implications:

- Git operations run inside the container are real. A `git reset --hard`
  there rewrites your actual working copy. The container isolates the rest
  of your filesystem, not this repository — if you want Claude Code working
  somewhere disposable, create a branch.
- Credentials are forwarded, not mounted. VS Code shares your git credential
  helper and ssh-agent into the container, so `git push` works without
  copying `~/.ssh` in. Don't mount secrets as `[[mounts]]`.

The environment at `venv_path` and Claude's config at `~/.claude` live in
named Docker volumes with no host path, so neither can leak into
`git status`.

### Accessing files outside the repository

Inside the container, use the integrated terminal — `code /opt/venv/pyvenv.cfg`
opens any container path in the current window, and **File → Add Folder to
Workspace** browses the container filesystem while you're connected.

Files on your own machine that aren't under this repository are genuinely
absent from the container until you add a `[[mounts]]` entry and rebuild.

### Volumes left behind

Changing `venv_path`, or turning `persist_config` off and on, points the
container at a different volume. The old one keeps taking up disk and, if
you switch back, still holds stale contents. To see and clear them:

```bash
docker volume ls | grep -E 'uv-venv|claude-code-config'
docker volume rm <name>
```

Removing the venv volume is always safe — `uv sync` rebuilds it on the next
create. Removing the Claude config volume means signing in again.

Note that volume names are derived from `${devcontainerId}`, which is
computed from the dev container configuration. Some config changes
therefore produce a new ID and a fresh, empty volume — if you find yourself
re-authenticating with Claude after a rebuild, this is why, and it's
expected rather than a fault.

### When someone else changes the config

`.devcontainer/` is committed, so a teammate pulling your changes does not
need to run the generator at all — they just rebuild. Running
`generate --force` after a pull should be a no-op; if it reports `updated`,
someone edited `.devcontainer/` by hand or forgot to regenerate, and the
diff will show which.

<!-- Typos fixed and License section added by Claude Code -->
# AI Attribution

This repository was built substantially by Claude Code with high-level architecture, prompting, and selective line-level editing by Chester Harvey. The sandboxed environment this template facilitates was intended to pose minimal security risk to data in read-only mounted directories and local machines on which it is running. Code in this repository, however, has not been rigorously reviewed for security risks and should be used with reasonable caution.

# License

Released under the [MIT License](LICENSE).

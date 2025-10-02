# ssh-tui (k9s-like)

A minimal Python TUI for exploring a hierarchical inventory and launching SSH, inspired by k9s.

## Features

- Arbitrary multi-level hierarchy (folders → regions → hosts …)
- Filter-as-you-type
- Breadcrumb navigation with jump-back
- JSON or YAML config
- SSH command templating with sensible defaults
- Optional [ChromaTerm](https://github.com/hSaria/ChromaTerm) wrapping for colored logs/output

## Install

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Optional: Install ChromaTerm (binary `chroma`) and create a config per its docs.

## Run

```bash
python main.py --config sample.yaml
# or
python main.py --config sample.json
```

## Config schema

Top-level keys:

- `items`: list of nodes. Each node has:
  - `name`: display name
  - `children`: optional list of child nodes (same shape)
  - `host`: optional hostname or IP (leaf nodes)
  - `user`: optional ssh user (default: current user)
  - `port`: optional ssh port (default: 22)
  - `identity_file`: optional path to identity key
  - `ssh_command_template`: optional format string overriding the default command template
- `use_chromaterm` (bool): if true, wrap executed commands in `chroma` (no-op if `chroma` not installed)
- `chromaterm_config` (string): optional path to ChromaTerm config file

A template can appear at any level and will cascade to children unless overridden.

Default template:

```
ssh -p {port} {identity_part}{user}@{host}
```

Where `identity_part` expands to `-i <path> ` if `identity_file` is set, otherwise empty.

Special entries:
- A node named `local` with no `host` and no `children` opens your default shell (`$SHELL` or `/bin/bash`) in interactive mode. If `use_chromaterm` is true and `chroma` is on PATH, the shell is wrapped via `chroma`.

## Sample

See `sample.yaml` and `sample.json`.

## Keybindings

- Up/Down or j/k: move selection
- Enter/Right: drill into a folder or connect to a host
- Left/Backspace: go up
- g: go to top/root
- /: focus filter input; Esc to blur
- q: quit

## Notes

- External programs are launched by temporarily suspending the TUI; when you exit, you return to the UI.
- If `use_chromaterm` is enabled and `chroma` is available, commands are executed as `chroma [--config PATH] -- <command>`.

# PythonRoutines (Sindri; the dwarven brother at the Forge)

`sindri` is [Asgard](https://github.com/AstroKriel/Asgard)'s Python dev layer. It's the home of my Python packages (see [Project layout](#project-layout)), and provides a command line tool to help with development. You can install and manage it using the convenient scripts in [Setup](#setup), which make it available system-wide, independent of any project's virtual environment; pass `-h` for usage details.

`format_python_files.py` standardises the formatting of Python file content (indentation, spacing, line length, etc.) based on the rules defined in `.style.yapf`. It also optionally takes `targets` (files or directories); if none are given, then it recursively formats all Python files under the current working directory.

## Setup

Convenience shell scripts are provided under `tools/` for install, update, and removal, and should be run from the `sindri` root (`Asgard/sindri/`):

```bash
./tools/install.sh    # first-time install
./tools/update.sh     # update tools and integrate changes made
./tools/uninstall.sh  # remove tools
```

After installing, run
```bash
hash -r
```
if commands are not immediately found in your shell.

> Note: `sindri` depends on `huginn` (for logging and shell utilities), pinned to a git commit, and on `jormi` (for list utilities), installed as an editable path dependency. `jormi` changes apply straight away; after bumping the `huginn` pin, update the tools.

## Project layout

```text
sindri/
├── tools/
│   ├── install.sh  # installs the sindri CLI tools via uv
│   ├── update.sh  # reinstalls the sindri CLI tools
│   ├── uninstall.sh  # removes the sindri CLI tools
│   └── cli/  # source for the Python command line tool
├── submodules/
│   ├── aegir/  # exact 1D ideal-MHD Riemann solver (reference solutions)
│   ├── bifrost/  # data pipeline utilities
│   ├── huginn/  # terminal output and command running for command line tools
│   ├── jormi/  # utility library (logging, shell, numerics)
│   ├── vegtamr/  # visualisation utilities
│   ├── ww-arepo-sims/  # AREPO simulation interface
│   ├── ww-flash-sims/  # FLASH simulation interface
│   ├── ww-pencil-sims/  # Pencil Code simulation interface
│   └── ww-quokka-sims/  # QUOKKA simulation interface
├── pyproject.toml  # package definition and tooling config
└── uv.lock
```

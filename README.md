# PythonRoutines (Sindri; the dwarven brother at the Forge)

`sindri` is [Asgard](https://github.com/AstroKriel/Asgard)'s Python dev layer. It's the home of my Python packages (see [Project layout](#project-layout)), and provides two command line tools to help with development. You can install and manage these tools using the convenient scripts in [Setup](#setup), which make these tools available system-wide, independent of any project's virtual environment; pass `-h` to either tool for usage details.

`sindri_packages.py` manages which `sindri/submodules/` packages are installed into a given Python project's `.venv`. This is intended when the repository is under active development alongside the packages that are not yet pinned as formal dependencies. This script takes a `--target-dir` (the project root), and flags for each package (`--jormi`, `--quokka`, etc.) with `--no-<package>` variants to uninstall, and `--self-install`/`--self-uninstall` for the target project's own package; `--status` shows the current installed state of all packages in the current repo. Once a dependency is settled, it should be declared properly in `pyproject.toml` and the local install should be removed.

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

> Note: `sindri` depends on `jormi` (for logging and shell utilities), and uses `jormi` installed as a non-editable path dependency. After significant `jormi` changes, update the tools.

## Project layout

```text
sindri/
├── tools/
│   ├── install.sh  # installs the sindri CLI tools via uv
│   ├── update.sh  # reinstalls the sindri CLI tools
│   ├── uninstall.sh  # removes the sindri CLI tools
│   └── cli/  # source for both Python command line tools
├── submodules/
│   ├── aegir/  # exact 1D ideal-MHD Riemann solver (reference solutions)
│   ├── bifrost/  # data pipeline utilities
│   ├── heimdall/  # terminal output and command running for command line tools
│   ├── jormi/  # utility library (logging, shell, numerics)
│   ├── vegtamr/  # visualisation utilities
│   ├── ww-arepo-sims/  # AREPO simulation interface
│   ├── ww-flash-sims/  # FLASH simulation interface
│   ├── ww-pencil-sims/  # Pencil Code simulation interface
│   └── ww-quokka-sims/  # QUOKKA simulation interface
├── pyproject.toml  # package definition and tooling config
└── uv.lock
```

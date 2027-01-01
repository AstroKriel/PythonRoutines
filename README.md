# PythonRoutines (`sindri`; brother of Brokkr)

`sindri` is [Asgard](https://github.com/AstroKriel/Asgard)'s Python dev layer. It's the home of my Python packages (see [Project layout](#project-layout)), and provides a command line tool to help with development. You can install and manage it using the convenient scripts in [Getting set up](#getting-set-up), which make it available system-wide, independent of any project's virtual environment; pass `-h` for usage details.

`format_python_files.py` standardises the formatting of Python file content (indentation, spacing, line length, etc.) based on the rules defined in `.style.yapf` and `apply_layout_rules.py`, and sorts and splits imports based on `.isort.cfg`. It also optionally takes `targets` (files or directories); if none are given, then it recursively formats all Python files under the current working directory.

## Getting set up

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

> Note: `sindri` depends on `huginn` (for logging and shell utilities) and on `jormi` (for list utilities), each pinned to a git commit. Changes in their submodules do not reach the command line tool; after bumping a pin, update the tools.

## Project layout

```text
sindri/  # project root
├── tools/
│   ├── install.sh  # installs the sindri CLI tools via uv
│   ├── update.sh  # reinstalls the sindri CLI tools
│   ├── uninstall.sh  # removes the sindri CLI tools
│   └── cli/  # source for the Python command line tool
│       ├── format_python_files.py  # finds the files and runs the steps in order
│       ├── apply_layout_rules.py  # the layout rules that no other formatter covers
│       ├── run_formatters.py  # runs `isort`, `add-trailing-comma` and `yapf`
│       ├── .isort.cfg  # settings of `isort`
│       └── .style.yapf  # settings of `yapf`
├── utests/  # unit tests of the layout rules and of the whole formatter
├── submodules/
│   ├── aegir/  # exact 1D ideal-MHD Riemann solver (reference solutions)
│   ├── bifrost/  # HDF5 data manager
│   ├── heimdall/  # types and validation
│   ├── hlidskjalf/  # rendering 3D scenes, and moving around in them
│   ├── huginn/  # terminal output and command running for command line tools
│   ├── jormi/  # MHD turbulence statistics, fitting, and field analysis
│   ├── loki/  # correlation statistics of scalar and vector fields
│   ├── saga/  # figures for any project that uses matplotlib
│   ├── sleipnir/  # energy transfer between scales
│   ├── vegtamr/  # line integral convolutions
│   ├── ww-arepo-sims/  # AREPO simulation interface
│   ├── ww-flash-sims/  # FLASH simulation interface
│   ├── ww-pencil-sims/  # Pencil Code simulation interface
│   └── ww-quokka-sims/  # QUOKKA simulation interface
├── pyproject.toml  # package definition and tooling config
└── uv.lock
```

## License

This project is licensed under the MIT License; see the [LICENSE](./LICENSE) file for details.

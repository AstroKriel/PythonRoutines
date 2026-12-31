## { MODULE

##
## === DEPENDENCIES
##

## stdlib
import shutil

from pathlib import Path

## personal
from huginn import manage_log, manage_shell

##
## === GLOBAL PARAMS
##

PACKAGE_DIR = Path(__file__).resolve().parent
YAPF_SETTINGS_PATH = PACKAGE_DIR / ".style.yapf"
ISORT_SETTINGS_PATH = PACKAGE_DIR / ".isort.cfg"

##
## === CHECKS
##


def ensure_settings_files_exist() -> None:
    for settings_path in (YAPF_SETTINGS_PATH, ISORT_SETTINGS_PATH):
        if not settings_path.exists():
            manage_log.exit_with_error(
                f"Settings file `{settings_path.name}` not found; expected it at {settings_path}.",
            )


def ensure_uv_is_available() -> None:
    ## checking for uv is fine, since uvx is a subcommand of it
    if shutil.which("uv") is None:
        manage_log.exit_with_error("`uv` not found in PATH. Install uv first.")
    manage_log.log_outcome(
        "Found `uv`",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


##
## === FORMATTERS
##


def _run_formatter(
    *,
    formatter_name: str,
    options: list[str | tuple[str, str]],
    python_file_paths: list[Path],
) -> None:
    manage_log.log_task(f"Running `{formatter_name}` ({len(python_file_paths)} files)")
    _ = manage_shell.run_cmd_and_show_output(
        cmd_parts=[
            "uvx",
            ("--from", formatter_name),
            formatter_name,
            *options,
            *[str(_file_path) for _file_path in python_file_paths],
        ],
        timeout_seconds=300,
    )
    manage_log.log_outcome(
        f"Completed running `{formatter_name}`",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


def sort_and_split_imports(
    python_file_paths: list[Path],
) -> None:
    """Run `isort`, which sorts the imports and puts three or more names on a line each."""
    _run_formatter(
        formatter_name="isort",
        options=[("--settings-file", str(ISORT_SETTINGS_PATH))],
        python_file_paths=python_file_paths,
    )


def add_trailing_commas(
    python_file_paths: list[Path],
) -> None:
    """Run `add-trailing-comma`, which ends code that is already split with a trailing comma."""
    _run_formatter(
        formatter_name="add-trailing-comma",
        options=["--exit-zero-even-if-changed"],
        python_file_paths=python_file_paths,
    )


def run_yapf(
    python_file_paths: list[Path],
) -> None:
    """Run `yapf` (Yet Another Python Formatter), which sets the line breaks, indentation and spacing."""
    _run_formatter(
        formatter_name="yapf",
        options=[
            "-i",
            "--parallel",
            "--verbose",
            ("--style", str(YAPF_SETTINGS_PATH)),
        ],
        python_file_paths=python_file_paths,
    )


## } MODULE

## { SCRIPT

##
## === DEPENDENCIES
##

## stdlib
import argparse
import os
import sys
import typing

from collections.abc import Callable
from pathlib import Path

## personal
from huginn import manage_log
from jormi import ww_lists

## local
from cli import apply_layout_rules, run_formatters

##
## === GLOBAL PARAMS
##

FILES_TO_IGNORE: set[str] = set()
DIRS_TO_IGNORE: tuple[str, ...] = (
    ".DS_Store",
    "__pycache__",
    ".venv",
    ".git",
    "build",
    "dist",
    ".eggs",
)

##
## === FILE COLLECTION
##


def check_dir_is_ignored(
    dir_name: str,
) -> bool:
    return dir_name in DIRS_TO_IGNORE


def check_file_is_ignored(
    file_path: Path,
) -> bool:
    if file_path.name in FILES_TO_IGNORE:
        return True
    if file_path.suffix.lower() != ".py":
        return True
    if any(_path_part in DIRS_TO_IGNORE for _path_part in file_path.parts):
        return True
    return False


def collect_python_file_paths(
    target_paths: list[Path],
) -> list[Path]:
    python_file_paths: list[Path] = []
    for target_path in target_paths:
        if not target_path.exists():
            continue
        if target_path.is_file():
            if not check_file_is_ignored(target_path):
                python_file_paths.append(target_path)
            continue
        for dir_path, dir_names, file_names in os.walk(target_path, topdown=True):
            dir_names[:] = [_dir_name for _dir_name in dir_names if not check_dir_is_ignored(_dir_name)]
            for file_name in file_names:
                file_path = Path(dir_path) / file_name
                if check_file_is_ignored(file_path):
                    continue
                python_file_paths.append(file_path)
    python_file_paths.sort()
    return python_file_paths


##
## === LAYOUT RULES
##


def apply_layout_rule(
    python_file_paths: list[Path],
    *,
    layout_rule: Callable[[str], str],
    description: str,
) -> None:
    """Change the text of each file with `layout_rule`; a file that stays the same is not written."""
    manage_log.log_task(f"{description} ({len(python_file_paths)} files)")
    for file_path in python_file_paths:
        source = file_path.read_text(encoding="utf-8")
        new_source = layout_rule(source)
        if new_source != source:
            _ = file_path.write_text(new_source, encoding="utf-8")
    manage_log.log_outcome(
        f"Completed: {description}",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


##
## === MAIN ROUTINE
##


def format_project(
    targets: list[str] | None = None,
) -> int:
    manage_log.log_task("Formatting Python files...")
    run_formatters.ensure_settings_files_exist()
    run_formatters.ensure_uv_is_available()
    manage_log.log_note(f"Using `yapf` settings from: {run_formatters.YAPF_SETTINGS_PATH}")
    if not targets:
        target_paths = [Path.cwd()]
    else:
        target_paths = [Path(_target).resolve() for _target in targets]
    manage_log.log_note("Scanning targets: " + ww_lists.format_list_as_string(elems=target_paths))
    python_file_paths = collect_python_file_paths(target_paths)
    manage_log.log_note(f"Found {len(python_file_paths)} Python files across {len(target_paths)} target(s)")
    if not python_file_paths:
        manage_log.log_note(
            "No Python files were found under: " + ww_lists.format_list_as_string(elems=target_paths),
        )
        manage_log.log_outcome(
            "Nothing to do",
            status=manage_log.OutcomeStatus.SKIPPED,
        )
        return 0
    ## must come first: `yapf` then formats the imports that it splits.
    run_formatters.sort_and_split_imports(python_file_paths)
    ## must precede `yapf`, which puts one blank line around each nested function or class.
    apply_layout_rule(
        python_file_paths,
        layout_rule=apply_layout_rules.remove_blank_lines_in_functions,
        description="Remove blank lines inside functions",
    )
    ## must precede `yapf`: without a trailing comma, a single-argument call that fits on one line is joined again.
    apply_layout_rule(
        python_file_paths,
        layout_rule=apply_layout_rules.remove_trailing_commas_from_single_argument_calls,
        description="Remove trailing commas from single-argument calls",
    )
    ## breaks the lines that are too long, so that the comma steps below see which calls are split.
    run_formatters.run_yapf(python_file_paths)
    ## must precede the steps that split calls: it removes trailing commas on one line, which would undo them.
    run_formatters.add_trailing_commas(python_file_paths)
    apply_layout_rule(
        python_file_paths,
        layout_rule=apply_layout_rules.split_signatures,
        description="Split signatures",
    )
    apply_layout_rule(
        python_file_paths,
        layout_rule=apply_layout_rules.split_calls_with_keyword_arguments,
        description="Split calls with two or more keyword arguments",
    )
    ## must follow the steps that split calls: a split inner call also splits the call around it.
    apply_layout_rule(
        python_file_paths,
        layout_rule=apply_layout_rules.split_nested_calls,
        description="Split nested calls",
    )
    ## splits everything that ends in a trailing comma.
    run_formatters.run_yapf(python_file_paths)
    ## the code around those is now split too, so it gets its trailing commas and is formatted again.
    run_formatters.add_trailing_commas(python_file_paths)
    run_formatters.run_yapf(python_file_paths)
    manage_log.log_outcome(
        "Formatting finished",
        status=manage_log.OutcomeStatus.SUCCESS,
    )
    return 0


##
## === USER INTERFACE
##


def main(
    argv: list[str] | None = None,
) -> int:
    parser = argparse.ArgumentParser(description="Format python files.")
    _ = parser.add_argument(
        "targets",
        nargs="*",
        help=(
            "Folders or files to format. "
            "If none are provided, the current working directory is scanned and formatted. "
            "If provided, paths are resolved relative to your current working directory; "
            "absolute paths are also accepted."
        ),
    )
    args = parser.parse_args(argv if (argv is not None) else sys.argv[1:])
    return format_project(
        typing.cast(
            list[str],
            args.targets,
        ),
    )


##
## === ENTRY POINT
##

if __name__ == "__main__":
    raise SystemExit(main())

## } SCRIPT

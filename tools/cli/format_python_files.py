## { SCRIPT

##
## === DEPENDENCIES
##

## stdlib
import argparse
import os
import shutil
import sys
import typing

from pathlib import Path

## third-party
import libcst

## personal
from huginn import manage_log, manage_shell
from jormi import ww_lists

##
## === GLOBAL PARAMS
##

SCRIPT_DIR = Path(__file__).resolve().parent
YAPF_SETTINGS_PATH = SCRIPT_DIR / ".style.yapf"
ISORT_SETTINGS_PATH = SCRIPT_DIR / ".isort.cfg"
TYPE_CHECK_COMMENT = "pyright: ignore"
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
## `libcst` sets the names of the `visit_*` and `leave_*` methods and of their arguments.
##


class _CommaTransformer(libcst.CSTTransformer):
    """Leave statements that end in a type-check comment alone: the comment only applies to its own line."""

    def visit_SimpleStatementLine(
        self,
        node: libcst.SimpleStatementLine,
    ) -> bool:
        comment = node.trailing_whitespace.comment
        return (comment is None) or (TYPE_CHECK_COMMENT not in comment.value)


class _RemoveTrailingCommasFromSingleArgumentCalls(_CommaTransformer):

    def leave_Call(
        self,
        original_node: libcst.Call,
        updated_node: libcst.Call,
    ) -> libcst.Call:
        if len(updated_node.args) != 1:
            return updated_node
        single_argument = updated_node.args[0]
        if isinstance(single_argument.comma, libcst.MaybeSentinel):
            return updated_node
        if check_comma_has_comment(single_argument.comma):
            return updated_node
        return updated_node.with_changes(
            args=(single_argument.with_changes(comma=libcst.MaybeSentinel.DEFAULT), ),
        )


def check_comma_has_comment(
    comma: libcst.Comma,
) -> bool:
    whitespace_after = comma.whitespace_after
    if not isinstance(whitespace_after, libcst.ParenthesizedWhitespace):
        return False
    return whitespace_after.first_line.comment is not None


class _RemoveBlankLinesInFunctions(libcst.CSTTransformer):
    """Keep only the blank lines around a nested function or class, and those in the body of a nested class."""

    def __init__(
        self,
    ) -> None:
        super().__init__()
        self._inside_function_stack: list[bool] = [False]
        self._blank_lines_to_keep: set[libcst.EmptyLine] = set()

    def visit_FunctionDef_body(
        self,
        node: libcst.FunctionDef,
    ) -> None:
        self._inside_function_stack.append(True)

    def leave_FunctionDef_body(
        self,
        node: libcst.FunctionDef,
    ) -> None:
        self._inside_function_stack.pop()

    def visit_ClassDef_body(
        self,
        node: libcst.ClassDef,
    ) -> None:
        self._inside_function_stack.append(False)

    def leave_ClassDef_body(
        self,
        node: libcst.ClassDef,
    ) -> None:
        self._inside_function_stack.pop()

    def visit_IndentedBlock(
        self,
        node: libcst.IndentedBlock,
    ) -> None:
        previous_is_function_or_class = False
        for statement in node.body:
            is_function_or_class = isinstance(statement, (libcst.FunctionDef, libcst.ClassDef))
            ## every statement is one of these two kinds; their shared base class does not declare `leading_lines`
            has_leading_lines = isinstance(
                statement,
                (libcst.SimpleStatementLine, libcst.BaseCompoundStatement),
            )
            if has_leading_lines and (is_function_or_class or previous_is_function_or_class):
                for leading_line in statement.leading_lines:
                    if leading_line.comment is not None:
                        break
                    self._blank_lines_to_keep.add(leading_line)
            previous_is_function_or_class = is_function_or_class

    def leave_EmptyLine(
        self,
        original_node: libcst.EmptyLine,
        updated_node: libcst.EmptyLine,
    ) -> libcst.EmptyLine | libcst.RemovalSentinel:
        line_is_blank = original_node.comment is None
        line_is_inside_function = self._inside_function_stack[-1]
        if line_is_inside_function and line_is_blank and original_node not in self._blank_lines_to_keep:
            return libcst.RemoveFromParent()
        return updated_node


class _SplitSignatures(_CommaTransformer):

    def leave_FunctionDef(
        self,
        original_node: libcst.FunctionDef,
        updated_node: libcst.FunctionDef,
    ) -> libcst.FunctionDef:
        return updated_node.with_changes(params=add_trailing_comma_to_signature(updated_node.params))


def add_trailing_comma_to_signature(
    params: libcst.Parameters,
) -> libcst.Parameters:
    comma: libcst.Comma = libcst.Comma(whitespace_after=libcst.SimpleWhitespace(""))
    if params.star_kwarg is not None:
        if isinstance(params.star_kwarg.comma, libcst.MaybeSentinel):
            return params.with_changes(star_kwarg=params.star_kwarg.with_changes(comma=comma))
    elif params.kwonly_params:
        last_param = params.kwonly_params[-1]
        if isinstance(last_param.comma, libcst.MaybeSentinel):
            return params.with_changes(
                kwonly_params=(
                    *params.kwonly_params[:-1],
                    last_param.with_changes(comma=comma),
                ),
            )
    elif params.params:
        last_param = params.params[-1]
        if isinstance(last_param.comma, libcst.MaybeSentinel):
            return params.with_changes(params=(*params.params[:-1], last_param.with_changes(comma=comma)))
    elif params.posonly_params:
        last_param = params.posonly_params[-1]
        if isinstance(last_param.comma, libcst.MaybeSentinel):
            return params.with_changes(
                posonly_params=(
                    *params.posonly_params[:-1],
                    last_param.with_changes(comma=comma),
                ),
            )
    return params


class _SplitCallsWithKeywordArguments(_CommaTransformer):

    def leave_Call(
        self,
        original_node: libcst.Call,
        updated_node: libcst.Call,
    ) -> libcst.Call:
        num_keyword_arguments = sum(1 for _argument in updated_node.args if _argument.keyword is not None)
        if num_keyword_arguments < 2:
            return updated_node
        last_argument = updated_node.args[-1]
        if not isinstance(last_argument.comma, libcst.MaybeSentinel):
            return updated_node
        comma = libcst.Comma(whitespace_after=libcst.SimpleWhitespace(""))
        return updated_node.with_changes(
            args=(*updated_node.args[:-1], last_argument.with_changes(comma=comma)),
        )


class _SplitNestedCalls(_CommaTransformer):

    def leave_Call(
        self,
        original_node: libcst.Call,
        updated_node: libcst.Call,
    ) -> libcst.Call:
        if len(updated_node.args) != 1:
            return updated_node
        outer_argument = updated_node.args[0]
        if not isinstance(outer_argument.value, libcst.Call):
            return updated_node
        inner_arguments = outer_argument.value.args
        if not inner_arguments:
            return updated_node
        inner_is_split = not isinstance(inner_arguments[-1].comma, libcst.MaybeSentinel)
        if not inner_is_split or not isinstance(outer_argument.comma, libcst.MaybeSentinel):
            return updated_node
        comma = libcst.Comma(whitespace_after=libcst.SimpleWhitespace(""))
        return updated_node.with_changes(args=(outer_argument.with_changes(comma=comma), ))


##
## === FORMATTING STEPS
##


def ensure_settings_files_exist() -> None:
    for settings_path in (YAPF_SETTINGS_PATH, ISORT_SETTINGS_PATH):
        if not settings_path.exists():
            manage_log.exit_with_error(
                f"Settings file `{settings_path.name}` not found next to this script; "
                f"expected it at {settings_path}.",
            )


def ensure_uv_is_available() -> None:
    ## checking for uv is fine, since uvx is a subcommand of it
    if shutil.which("uv") is None:
        manage_log.exit_with_error("`uv` not found in PATH. Install uv first.")
    manage_log.log_outcome(
        "Found `uv`",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


def sort_and_split_imports(
    python_file_paths: list[Path],
) -> None:
    if not python_file_paths:
        manage_log.log_note("No Python files to sort and split imports in")
        return
    manage_log.log_task(f"Sorting and splitting imports ({len(python_file_paths)} files)")
    _ = manage_shell.run_cmd_and_show_output(
        cmd_parts=[
            "uvx",
            ("--from", "isort"),
            "isort",
            ("--settings-file", str(ISORT_SETTINGS_PATH)),
            *[str(_file_path) for _file_path in python_file_paths],
        ],
        timeout_seconds=300,
    )
    manage_log.log_outcome(
        "Completed sorting and splitting imports",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


def remove_blank_lines_in_functions(
    python_file_paths: list[Path],
) -> None:
    if not python_file_paths:
        manage_log.log_note("No Python files to remove blank lines from")
        return
    manage_log.log_task(f"Removing blank lines inside functions ({len(python_file_paths)} files)")
    for file_path in python_file_paths:
        source = file_path.read_text(encoding="utf-8")
        new_source = libcst.parse_module(source).visit(_RemoveBlankLinesInFunctions()).code
        if new_source != source:
            _ = file_path.write_text(new_source, encoding="utf-8")
    manage_log.log_outcome(
        "Completed removing blank lines inside functions",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


def remove_trailing_commas_from_single_argument_calls(
    python_file_paths: list[Path],
) -> None:
    if not python_file_paths:
        manage_log.log_note("No Python files to remove trailing commas from")
        return
    manage_log.log_task(
        f"Removing trailing commas from single-argument calls ({len(python_file_paths)} files)",
    )
    for file_path in python_file_paths:
        source = file_path.read_text(encoding="utf-8")
        new_source = libcst.parse_module(source).visit(_RemoveTrailingCommasFromSingleArgumentCalls()).code
        if new_source != source:
            _ = file_path.write_text(new_source, encoding="utf-8")
    manage_log.log_outcome(
        "Completed removing trailing commas from single-argument calls",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


def split_signatures(
    python_file_paths: list[Path],
) -> None:
    if not python_file_paths:
        manage_log.log_note("No Python files to split signatures in")
        return
    manage_log.log_task(f"Splitting signatures ({len(python_file_paths)} files)")
    for file_path in python_file_paths:
        source = file_path.read_text(encoding="utf-8")
        new_source = libcst.parse_module(source).visit(_SplitSignatures()).code
        if new_source != source:
            _ = file_path.write_text(new_source, encoding="utf-8")
    manage_log.log_outcome(
        "Completed splitting signatures",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


def split_calls_with_keyword_arguments(
    python_file_paths: list[Path],
) -> None:
    if not python_file_paths:
        manage_log.log_note("No Python files to split calls with keyword arguments in")
        return
    manage_log.log_task(
        f"Splitting calls with two or more keyword arguments ({len(python_file_paths)} files)",
    )
    for file_path in python_file_paths:
        source = file_path.read_text(encoding="utf-8")
        new_source = libcst.parse_module(source).visit(_SplitCallsWithKeywordArguments()).code
        if new_source != source:
            _ = file_path.write_text(new_source, encoding="utf-8")
    manage_log.log_outcome(
        "Completed splitting calls with keyword arguments",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


def split_nested_calls(
    python_file_paths: list[Path],
) -> None:
    if not python_file_paths:
        manage_log.log_note("No Python files to split nested calls in")
        return
    manage_log.log_task(f"Splitting nested calls ({len(python_file_paths)} files)")
    for file_path in python_file_paths:
        source = file_path.read_text(encoding="utf-8")
        new_source = libcst.parse_module(source).visit(_SplitNestedCalls()).code
        if new_source != source:
            _ = file_path.write_text(new_source, encoding="utf-8")
    manage_log.log_outcome(
        "Completed splitting nested calls",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


def add_trailing_commas(
    python_file_paths: list[Path],
) -> None:
    if not python_file_paths:
        manage_log.log_note("No Python files to add trailing commas to")
        return
    manage_log.log_task(f"Adding trailing commas to split code ({len(python_file_paths)} files)")
    _ = manage_shell.run_cmd_and_show_output(
        cmd_parts=[
            "uvx",
            ("--from", "add-trailing-comma"),
            "add-trailing-comma",
            "--exit-zero-even-if-changed",
            *[str(_file_path) for _file_path in python_file_paths],
        ],
        timeout_seconds=300,
    )
    manage_log.log_outcome(
        "Completed adding trailing commas",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


def format_code(
    python_file_paths: list[Path],
) -> None:
    """Run `yapf`, which sets the line breaks, indentation and spacing; the other steps handle the rest."""
    if not python_file_paths:
        manage_log.log_note("No Python files to format")
        return
    if not YAPF_SETTINGS_PATH.exists():
        manage_log.exit_with_error(
            f"Settings file `{YAPF_SETTINGS_PATH.name}` not found next to this script; "
            f"expected it at {YAPF_SETTINGS_PATH}.",
        )
    manage_log.log_task(f"Formatting code with `yapf` ({len(python_file_paths)} files)")
    _ = manage_shell.run_cmd_and_show_output(
        cmd_parts=[
            "uvx",
            ("--from", "yapf"),
            "yapf",
            "-i",
            "--parallel",
            "--verbose",
            ("--style", str(YAPF_SETTINGS_PATH)),
            *[str(_file_path) for _file_path in python_file_paths],
        ],
        timeout_seconds=300,
    )
    manage_log.log_outcome(
        "Completed formatting code with `yapf`",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


##
## === MAIN ROUTINE
##


def format_project(
    targets: list[str] | None = None,
) -> int:
    manage_log.log_task("Formatting Python files...")
    ensure_settings_files_exist()
    ensure_uv_is_available()
    manage_log.log_note(f"Using `yapf` settings from: {YAPF_SETTINGS_PATH}")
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
    ## must come first: `yapf` then lays out the imports that it splits.
    sort_and_split_imports(python_file_paths)
    ## must precede `yapf`, which puts one blank line around each nested function or class.
    remove_blank_lines_in_functions(python_file_paths)
    ## must precede `yapf`: without a trailing comma, a single-argument call that fits on one line is joined again.
    remove_trailing_commas_from_single_argument_calls(python_file_paths)
    ## breaks the lines that are too long, so that the comma steps below see which calls are split.
    format_code(python_file_paths)
    ## must precede the steps that split calls: it removes trailing commas on one line, which would undo them.
    add_trailing_commas(python_file_paths)
    split_signatures(python_file_paths)
    split_calls_with_keyword_arguments(python_file_paths)
    ## must follow the steps that split calls: a split inner call also splits the call around it.
    split_nested_calls(python_file_paths)
    ## splits everything that ends in a trailing comma.
    format_code(python_file_paths)
    ## the code around those is now split too, so it gets its trailing commas and is formatted again.
    add_trailing_commas(python_file_paths)
    format_code(python_file_paths)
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

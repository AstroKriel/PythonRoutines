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
STYLE_FILE_NAME = ".style.yapf"
STYLE_FILE_PATH = SCRIPT_DIR / STYLE_FILE_NAME
IMPORT_STYLE_FILE_NAME = ".isort.cfg"
IMPORT_STYLE_FILE_PATH = SCRIPT_DIR / IMPORT_STYLE_FILE_NAME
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


def should_ignore_dirname(
    dir_name: str,
) -> bool:
    return dir_name in DIRS_TO_IGNORE


def should_ignore_file(
    path: Path,
) -> bool:
    if path.name in FILES_TO_IGNORE:
        return True
    if path.suffix.lower() != ".py":
        return True
    if any(path_part in DIRS_TO_IGNORE for path_part in path.parts):
        return True
    return False


def collect_py_files(
    paths: list[Path],
) -> list[Path]:
    py_paths: list[Path] = []
    for path in paths:
        if not path.exists():
            continue
        if path.is_file():
            if not should_ignore_file(path):
                py_paths.append(path)
            continue
        for dir_path, dir_names, file_names in os.walk(path, topdown=True):
            dir_names[:] = [dir_name for dir_name in dir_names if not should_ignore_dirname(dir_name)]
            for file_name in file_names:
                full_path = Path(dir_path) / file_name
                if should_ignore_file(full_path):
                    continue
                py_paths.append(full_path)
    py_paths.sort()
    return py_paths


##
## === TRANSFORMERS
##


class _LayoutTransformer(libcst.CSTTransformer):
    """Leave statements that end in a type-check comment alone: the comment only applies to its own line."""

    def visit_SimpleStatementLine(
        self,
        node: libcst.SimpleStatementLine,
    ) -> bool:
        comment = node.trailing_whitespace.comment
        return (comment is None) or (TYPE_CHECK_COMMENT not in comment.value)


class _RemoveSingleArgTrailingComma(_LayoutTransformer):

    def leave_Call(
        self,
        original_node: libcst.Call,
        updated_node: libcst.Call,
    ) -> libcst.Call:
        if len(updated_node.args) != 1:
            return updated_node
        single_arg = updated_node.args[0]
        if isinstance(single_arg.comma, libcst.MaybeSentinel):
            return updated_node
        if _comma_carries_comment(single_arg.comma):
            return updated_node
        return updated_node.with_changes(
            args=(single_arg.with_changes(comma=libcst.MaybeSentinel.DEFAULT), ),
        )


def _comma_carries_comment(
    comma: libcst.Comma,
) -> bool:
    whitespace_after = comma.whitespace_after
    if not isinstance(whitespace_after, libcst.ParenthesizedWhitespace):
        return False
    return whitespace_after.first_line.comment is not None


class _RemoveBlankLinesInFunctions(libcst.CSTTransformer):
    """Keep only the blank lines around a nested function or class, and those inside a nested class body."""

    def __init__(
        self,
    ) -> None:
        super().__init__()
        self._is_inside_function: list[bool] = [False]
        self._lines_to_keep: set[libcst.EmptyLine] = set()

    def visit_FunctionDef_body(
        self,
        node: libcst.FunctionDef,
    ) -> None:
        self._is_inside_function.append(True)

    def leave_FunctionDef_body(
        self,
        node: libcst.FunctionDef,
    ) -> None:
        self._is_inside_function.pop()

    def visit_ClassDef_body(
        self,
        node: libcst.ClassDef,
    ) -> None:
        self._is_inside_function.append(False)

    def leave_ClassDef_body(
        self,
        node: libcst.ClassDef,
    ) -> None:
        self._is_inside_function.pop()

    def visit_IndentedBlock(
        self,
        node: libcst.IndentedBlock,
    ) -> None:
        previous_is_definition = False
        for statement in node.body:
            is_definition = isinstance(statement, (libcst.FunctionDef, libcst.ClassDef))
            ## every statement is one of these two kinds, but their shared base class does not declare `leading_lines`
            has_leading_lines = isinstance(
                statement,
                (libcst.SimpleStatementLine, libcst.BaseCompoundStatement),
            )
            if has_leading_lines and (is_definition or previous_is_definition):
                for line in statement.leading_lines:
                    if line.comment is not None:
                        break
                    self._lines_to_keep.add(line)
            previous_is_definition = is_definition

    def leave_EmptyLine(
        self,
        original_node: libcst.EmptyLine,
        updated_node: libcst.EmptyLine,
    ) -> libcst.EmptyLine | libcst.RemovalSentinel:
        is_blank = original_node.comment is None
        if self._is_inside_function[-1] and is_blank and original_node not in self._lines_to_keep:
            return libcst.RemoveFromParent()
        return updated_node


class _AddTrailingCommas(_LayoutTransformer):

    def leave_FunctionDef(
        self,
        original_node: libcst.FunctionDef,
        updated_node: libcst.FunctionDef,
    ) -> libcst.FunctionDef:
        return updated_node.with_changes(params=_ensure_trailing_comma(updated_node.params))


def _ensure_trailing_comma(
    params: libcst.Parameters,
) -> libcst.Parameters:
    comma: libcst.Comma = libcst.Comma(whitespace_after=libcst.SimpleWhitespace(""))
    if params.star_kwarg is not None:
        if isinstance(params.star_kwarg.comma, libcst.MaybeSentinel):
            return params.with_changes(star_kwarg=params.star_kwarg.with_changes(comma=comma))
    elif params.kwonly_params:
        last = params.kwonly_params[-1]
        if isinstance(last.comma, libcst.MaybeSentinel):
            return params.with_changes(
                kwonly_params=(
                    *params.kwonly_params[:-1],
                    last.with_changes(comma=comma),
                ),
            )
    elif params.params:
        last = params.params[-1]
        if isinstance(last.comma, libcst.MaybeSentinel):
            return params.with_changes(params=(*params.params[:-1], last.with_changes(comma=comma)))
    elif params.posonly_params:
        last = params.posonly_params[-1]
        if isinstance(last.comma, libcst.MaybeSentinel):
            return params.with_changes(
                posonly_params=(
                    *params.posonly_params[:-1],
                    last.with_changes(comma=comma),
                ),
            )
    return params


class _ExpandKeywordArgCalls(_LayoutTransformer):

    def leave_Call(
        self,
        original_node: libcst.Call,
        updated_node: libcst.Call,
    ) -> libcst.Call:
        keyword_arg_count = sum(1 for arg in updated_node.args if arg.keyword is not None)
        if keyword_arg_count < 2:
            return updated_node
        last_arg = updated_node.args[-1]
        if not isinstance(last_arg.comma, libcst.MaybeSentinel):
            return updated_node
        comma = libcst.Comma(whitespace_after=libcst.SimpleWhitespace(""))
        return updated_node.with_changes(args=(*updated_node.args[:-1], last_arg.with_changes(comma=comma)))


class _ExpandNestedSingleArgCalls(_LayoutTransformer):

    def leave_Call(
        self,
        original_node: libcst.Call,
        updated_node: libcst.Call,
    ) -> libcst.Call:
        if len(updated_node.args) != 1:
            return updated_node
        outer_arg = updated_node.args[0]
        if not isinstance(outer_arg.value, libcst.Call):
            return updated_node
        inner_args = outer_arg.value.args
        inner_is_split = bool(inner_args) and not isinstance(inner_args[-1].comma, libcst.MaybeSentinel)
        if not inner_is_split or not isinstance(outer_arg.comma, libcst.MaybeSentinel):
            return updated_node
        comma = libcst.Comma(whitespace_after=libcst.SimpleWhitespace(""))
        return updated_node.with_changes(args=(outer_arg.with_changes(comma=comma), ))


##
## === PIPELINE STEPS
##


def ensure_styling_rules_exist() -> None:
    for style_file_path in (STYLE_FILE_PATH, IMPORT_STYLE_FILE_PATH):
        if not style_file_path.exists():
            manage_log.exit_with_error(
                f"Style file `{style_file_path.name}` not found next to this script; "
                f"expected it at {style_file_path}.",
            )


def ensure_uv_is_available() -> None:
    ## checking for uv is fine, since uvx is a subcommand of it
    if shutil.which("uv") is None:
        manage_log.exit_with_error("`uv` not found in PATH. Install uv first.")
    manage_log.log_outcome(
        "Found `uv`",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


def apply_import_style(
    py_paths: list[Path],
) -> None:
    if not py_paths:
        manage_log.log_note("No Python files to sort imports in")
        return
    manage_log.log_task(f"Sorting and splitting imports ({len(py_paths)} files)")
    _ = manage_shell.run_cmd_and_show_output(
        cmd_parts=[
            "uvx",
            ("--from", "isort"),
            "isort",
            ("--settings-file", str(IMPORT_STYLE_FILE_PATH)),
            *[str(file_path) for file_path in py_paths],
        ],
        timeout_seconds=300,
    )
    manage_log.log_outcome(
        "Completed import sorting",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


def apply_blank_line_removal(
    py_paths: list[Path],
) -> None:
    if not py_paths:
        manage_log.log_note("No Python files to remove blank lines from")
        return
    manage_log.log_task(f"Removing blank lines inside functions ({len(py_paths)} files)")
    for file_path in py_paths:
        source = file_path.read_text(encoding="utf-8")
        new_source = libcst.parse_module(source).visit(_RemoveBlankLinesInFunctions()).code
        if new_source != source:
            _ = file_path.write_text(new_source, encoding="utf-8")
    manage_log.log_outcome(
        "Completed blank-line removal",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


def apply_single_arg_trailing_comma_removal(
    py_paths: list[Path],
) -> None:
    if not py_paths:
        manage_log.log_note("No Python files to strip single-arg trailing commas from")
        return
    manage_log.log_task(f"Removing trailing commas from single-arg calls ({len(py_paths)} files)")
    transformer = _RemoveSingleArgTrailingComma()
    for file_path in py_paths:
        source = file_path.read_text(encoding="utf-8")
        new_source = libcst.parse_module(source).visit(transformer).code
        if new_source != source:
            _ = file_path.write_text(new_source, encoding="utf-8")
    manage_log.log_outcome(
        "Completed single-arg trailing-comma removal",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


def apply_fn_signature_expansion(
    py_paths: list[Path],
) -> None:
    if not py_paths:
        manage_log.log_note("No Python files to expand function signatures")
        return
    manage_log.log_task(f"Expanding function signatures to multi-line ({len(py_paths)} files)")
    transformer = _AddTrailingCommas()
    for file_path in py_paths:
        source = file_path.read_text(encoding="utf-8")
        new_source = libcst.parse_module(source).visit(transformer).code
        if new_source != source:
            _ = file_path.write_text(new_source, encoding="utf-8")
    manage_log.log_outcome(
        "Completed function signature expansion",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


def apply_keyword_arg_call_expansion(
    py_paths: list[Path],
) -> None:
    if not py_paths:
        manage_log.log_note("No Python files to expand keyword-arg calls")
        return
    manage_log.log_task(f"Expanding multi-keyword-arg calls to multi-line ({len(py_paths)} files)")
    transformer = _ExpandKeywordArgCalls()
    for file_path in py_paths:
        source = file_path.read_text(encoding="utf-8")
        new_source = libcst.parse_module(source).visit(transformer).code
        if new_source != source:
            _ = file_path.write_text(new_source, encoding="utf-8")
    manage_log.log_outcome(
        "Completed keyword-arg call expansion",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


def apply_nested_call_expansion(
    py_paths: list[Path],
) -> None:
    if not py_paths:
        manage_log.log_note("No Python files to expand nested calls")
        return
    manage_log.log_task(f"Expanding single-arg nested calls to multi-line ({len(py_paths)} files)")
    transformer = _ExpandNestedSingleArgCalls()
    for file_path in py_paths:
        source = file_path.read_text(encoding="utf-8")
        new_source = libcst.parse_module(source).visit(transformer).code
        if new_source != source:
            _ = file_path.write_text(new_source, encoding="utf-8")
    manage_log.log_outcome(
        "Completed nested-call expansion",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


def apply_trailing_commas_to_multiline(
    py_paths: list[Path],
) -> None:
    if not py_paths:
        manage_log.log_note("No Python files to update for trailing commas")
        return
    manage_log.log_task(f"Adding trailing commas where safe ({len(py_paths)} files)")
    _ = manage_shell.run_cmd_and_show_output(
        cmd_parts=[
            "uvx",
            ("--from", "add-trailing-comma"),
            "add-trailing-comma",
            "--exit-zero-even-if-changed",
            *[str(file_path) for file_path in py_paths],
        ],
        timeout_seconds=300,
    )
    manage_log.log_outcome(
        "Completed trailing-commas pass",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


def apply_yapf_style(
    py_paths: list[Path],
) -> None:
    if not py_paths:
        manage_log.log_note("No files for YAPF")
        return
    if not STYLE_FILE_PATH.exists():
        manage_log.exit_with_error(
            f"Style file `{STYLE_FILE_NAME}` was not found next to this script; expected it at {STYLE_FILE_PATH}.",
        )
    manage_log.log_task(f"Running YAPF-styling on {len(py_paths)} file(s)")
    _ = manage_shell.run_cmd_and_show_output(
        cmd_parts=[
            "uvx",
            ("--from", "yapf"),
            "yapf",
            "-i",
            "--parallel",
            "--verbose",
            ("--style", str(STYLE_FILE_PATH)),
            *[str(file_path) for file_path in py_paths],
        ],
        timeout_seconds=300,
    )
    manage_log.log_outcome(
        "Completed YAPF formatting",
        status=manage_log.OutcomeStatus.SUCCESS,
    )


##
## === MAIN ROUTINE
##


def format_project(
    paths: list[str] | None = None,
) -> int:
    manage_log.log_task("Formatting Python files...")
    ensure_styling_rules_exist()
    ensure_uv_is_available()
    manage_log.log_note(f"Using style rules from: {STYLE_FILE_PATH}")
    if not paths:
        resolved_targets = [Path.cwd()]
    else:
        resolved_targets = [Path(target).resolve() for target in paths]
    manage_log.log_note("Scanning target roots: " + ww_lists.format_list_as_string(elems=resolved_targets))
    py_paths = collect_py_files(resolved_targets)
    manage_log.log_note(f"Found {len(py_paths)} Python files across {len(resolved_targets)} target(s)")
    if not py_paths:
        manage_log.log_note(
            "No Python files were found under: " + ww_lists.format_list_as_string(elems=resolved_targets),
        )
        manage_log.log_outcome(
            "Nothing to do",
            status=manage_log.OutcomeStatus.SKIPPED,
        )
        return 0
    ## must come first: imports that it splits are then laid out by YAPF.
    apply_import_style(py_paths)
    ## must precede YAPF, which puts one blank line around each nested definition.
    apply_blank_line_removal(py_paths)
    ## must precede YAPF: without their trailing comma, single-arg calls that fit on one line are joined again.
    apply_single_arg_trailing_comma_removal(py_paths)
    ## breaks the lines that are too long, so that the comma steps below see which calls are split.
    apply_yapf_style(py_paths)
    ## must precede keyword-arg expansion: it strips inline trailing commas, which would undo that step.
    apply_trailing_commas_to_multiline(py_paths)
    apply_fn_signature_expansion(py_paths)
    apply_keyword_arg_call_expansion(py_paths)
    ## must follow the steps that split calls: a split inner call also splits the call around it.
    apply_nested_call_expansion(py_paths)
    ## expands every trailing-comma construct to multi-line.
    apply_yapf_style(py_paths)
    ## calls around those constructs are now multi-line too, so they get their trailing commas and are laid out.
    apply_trailing_commas_to_multiline(py_paths)
    apply_yapf_style(py_paths)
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
        "paths",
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
            args.paths,
        ),
    )


##
## === ENTRY POINT
##

if __name__ == "__main__":
    raise SystemExit(main())

## } SCRIPT

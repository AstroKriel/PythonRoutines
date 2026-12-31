## { U-TEST

##
## === DEPENDENCIES
##

## stdlib
import tempfile
import textwrap
import unittest

from pathlib import Path
from typing import ClassVar

## local
from cli import format_python_files

##
## === CASES
## each case holds the code before and after formatting; where the code should not change, both are the same.
##

LONG_NAME_A = "a" * 40
LONG_NAME_B = "b" * 40
LONG_NAME_C = "c" * 40

CALL_CASES: dict[str, tuple[str, str]] = {
    "no_keyword_arguments": (
        "foo(a, b, c)",
        "foo(a, b, c)",
    ),
    "one_keyword_argument": (
        "foo(a, b, scale=3)",
        "foo(a, b, scale=3)",
    ),
    "positional_and_two_keyword_arguments": (
        "foo(a, scale=3, width=2)",
        """
        foo(
            a,
            scale=3,
            width=2,
        )
        """,
    ),
    "two_keyword_arguments": (
        "foo(scale=3, width=2)",
        """
        foo(
            scale=3,
            width=2,
        )
        """,
    ),
    "trailing_comma_after_single_argument": (
        "foo(a,)",
        "foo(a)",
    ),
    "trailing_comma_after_positional_arguments": (
        "foo(a, b,)",
        "foo(a, b)",
    ),
    "trailing_comma_after_one_keyword_argument": (
        """
        foo(
            a,
            scale=3,
        )
        """,
        "foo(a, scale=3)",
    ),
    "too_long_for_one_line": (
        f"foo({LONG_NAME_A}, {LONG_NAME_B}, {LONG_NAME_C})",
        f"""
        foo(
            {LONG_NAME_A},
            {LONG_NAME_B},
            {LONG_NAME_C},
        )
        """,
    ),
    "only_argument_is_split_call": (
        "foo(bar(scale=3, width=2))",
        """
        foo(
            bar(
                scale=3,
                width=2,
            ),
        )
        """,
    ),
    "only_argument_is_joined_call": (
        "foo(bar(a, b,),)",
        "foo(bar(a, b))",
    ),
    "one_of_the_arguments_is_split_call": (
        "foo(a, bar(scale=3, width=2))",
        """
        foo(
            a,
            bar(
                scale=3,
                width=2,
            ),
        )
        """,
    ),
    "comment_between_arguments": (
        """
        foo(
            a,  # the reason
            b,
        )
        """,
        """
        foo(
            a,  # the reason
            b,
        )
        """,
    ),
    "type_check_comment": (
        "foo(scale=3, width=2)  # pyright: ignore[reportCallIssue]",
        "foo(scale=3, width=2)  # pyright: ignore[reportCallIssue]",
    ),
}

COLLECTION_CASES: dict[str, tuple[str, str]] = {
    "list_with_trailing_comma": (
        "values = [1, 2,]",
        """
        values = [
            1,
            2,
        ]
        """,
    ),
    "list_without_trailing_comma": (
        "values = [1, 2]",
        "values = [1, 2]",
    ),
    "dictionary_with_trailing_comma": (
        'values = {"a": 1, "b": 2,}',
        """
        values = {
            "a": 1,
            "b": 2,
        }
        """,
    ),
}

FUNCTION_CASES: dict[str, tuple[str, str]] = {
    "signature": (
        "def foo(a, *, b=1): return a",
        """
        def foo(
            a,
            *,
            b=1,
        ):
            return a
        """,
    ),
    "signature_ending_in_star_argument": (
        "def foo(a, *values): return a",
        """
        def foo(
            a,
            *values,
        ):
            return a
        """,
    ),
    "signature_ending_in_slash": (
        "def foo(a, /): return a",
        """
        def foo(
            a,
            /,
        ):
            return a
        """,
    ),
    "signature_without_parameters": (
        """
        def foo():
            return 1
        """,
        """
        def foo():
            return 1
        """,
    ),
    "blank_lines_inside_function": (
        """
        def foo():

            a = 1

            ## a comment
            b = 2


            return a + b
        """,
        """
        def foo():
            a = 1
            ## a comment
            b = 2
            return a + b
        """,
    ),
    "blank_lines_around_nested_function": (
        """
        def foo():
            a = 1
            def bar():

                return a
            return bar
        """,
        """
        def foo():
            a = 1

            def bar():
                return a

            return bar
        """,
    ),
}

IMPORT_CASES: dict[str, tuple[str, str]] = {
    "two_names": (
        "from foo import b, a",
        "from foo import a, b",
    ),
    "three_names": (
        "from foo import c, b, a",
        """
        from foo import (
            a,
            b,
            c,
        )
        """,
    ),
    "groups_keep_their_comments": (
        """
        ## stdlib
        from pathlib import Path
        import sys
        import os

        ## personal
        from huginn import manage_log
        """,
        """
        ## stdlib
        import os
        import sys

        from pathlib import Path

        ## personal
        from huginn import manage_log
        """,
    ),
}

##
## === HELPERS
##


def dedent_code(
    code: str,
) -> str:
    return textwrap.dedent(code).strip("\n") + "\n"


##
## === TEST SUITE
##


class TestFormatter_Layout(unittest.TestCase):
    """Format all the cases in one run, because starting the outside formatters takes most of the time."""

    first_run: ClassVar[dict[str, str]] = {}
    second_run: ClassVar[dict[str, str]] = {}

    @classmethod
    def setUpClass(
        cls,
    ):
        cases = CALL_CASES | COLLECTION_CASES | FUNCTION_CASES | IMPORT_CASES
        with tempfile.TemporaryDirectory() as temporary_dir:
            for case_name, (source, _) in cases.items():
                file_path = Path(temporary_dir) / f"{case_name}.py"
                _ = file_path.write_text(dedent_code(source), encoding="utf-8")
            cls.first_run = cls._format_and_read_files(Path(temporary_dir))
            cls.second_run = cls._format_and_read_files(Path(temporary_dir))

    @staticmethod
    def _format_and_read_files(
        dir_path: Path,
    ) -> dict[str, str]:
        _ = format_python_files.format_project([str(dir_path)])
        return {
            _file_path.stem: _file_path.read_text(encoding="utf-8")
            for _file_path in dir_path.glob("*.py")
        }

    def _check_cases(
        self,
        cases: dict[str, tuple[str, str]],
    ) -> None:
        for case_name, (_, expected) in cases.items():
            with self.subTest(case_name=case_name):
                self.assertEqual(self.first_run[case_name], dedent_code(expected))

    def test_calls(
        self,
    ):
        self._check_cases(CALL_CASES)

    def test_lists_and_dictionaries(
        self,
    ):
        self._check_cases(COLLECTION_CASES)

    def test_functions(
        self,
    ):
        self._check_cases(FUNCTION_CASES)

    def test_imports(
        self,
    ):
        self._check_cases(IMPORT_CASES)

    def test_second_run_changes_nothing(
        self,
    ):
        self.assertEqual(self.second_run, self.first_run)


class TestFormatter_FilesToFormat(unittest.TestCase):

    def test_only_python_files_outside_ignored_folders_are_collected(
        self,
    ):
        with tempfile.TemporaryDirectory() as temporary_dir:
            dir_path = Path(temporary_dir)
            for file_name in ("b.py", "a.py", "notes.md", ".venv/c.py", "package/d.py"):
                file_path = dir_path / file_name
                file_path.parent.mkdir(exist_ok=True)
                file_path.touch()
            self.assertEqual(
                format_python_files.collect_python_file_paths([dir_path]),
                [dir_path / "a.py", dir_path / "b.py", dir_path / "package" / "d.py"],
            )


##
## === ENTRY POINT
##

if __name__ == "__main__":
    unittest.main()

## } U-TEST

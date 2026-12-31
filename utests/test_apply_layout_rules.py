## { U-TEST

##
## === DEPENDENCIES
##

## stdlib
import textwrap
import unittest

## local
from cli import apply_layout_rules

##
## === HELPERS
##


def dedent_code(
    code: str,
) -> str:
    return textwrap.dedent(code).lstrip("\n")


##
## === TEST SUITE
##


class TestLayoutRules_BlankLinesInFunctions(unittest.TestCase):

    def test_blank_lines_between_statements_are_removed(
        self,
    ):
        source = dedent_code(
            """
            def compute_sum(a, b):

                total = a + b

                ## a comment

                return total
            """,
        )
        expected = dedent_code(
            """
            def compute_sum(a, b):
                total = a + b
                ## a comment
                return total
            """,
        )
        self.assertEqual(apply_layout_rules.remove_blank_lines_in_functions(source), expected)

    def test_blank_lines_around_nested_function_stay(
        self,
    ):
        source = dedent_code(
            """
            def run_solver():
                step = 1

                def adapt_arguments(x):
                    return x + step

                return adapt_arguments
            """,
        )
        self.assertEqual(apply_layout_rules.remove_blank_lines_in_functions(source), source)

    def test_blank_lines_outside_functions_stay(
        self,
    ):
        source = dedent_code(
            """
            a = 1

            class Point:

                x: int = 0

                y: int = 0
            """,
        )
        self.assertEqual(apply_layout_rules.remove_blank_lines_in_functions(source), source)

    def test_blank_lines_inside_strings_stay(
        self,
    ):
        source = 'def get_text():\n    return """first\n\nsecond"""\n'
        self.assertEqual(apply_layout_rules.remove_blank_lines_in_functions(source), source)


class TestLayoutRules_TrailingCommasOfCalls(unittest.TestCase):

    def test_calls_with_fewer_than_two_keyword_arguments_lose_trailing_comma(
        self,
    ):
        cases = {
            "compute(a,)\n": "compute(a)\n",
            "compute(a, b,)\n": "compute(a, b)\n",
            "compute(a, b, c=2,)\n": "compute(a, b, c=2)\n",
            "compute(*values, **options,)\n": "compute(*values, **options)\n",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(apply_layout_rules.remove_trailing_commas_from_calls(source), expected)

    def test_other_trailing_commas_stay(
        self,
    ):
        cases = {
            "two keyword arguments": "compute(b=1, c=2,)\n",
            "comment after the comma": "compute(\n    a,  # the reason\n)\n",
            "type-check comment": "compute(a, b,)  # pyright: ignore[reportCallIssue]\n",
            "tuple": "pair = (a,)\n",
            "list": "values = [1, 2,]\n",
            "dictionary": "values = {1: 2,}\n",
            "signature": "def compute(a,): ...\n",
        }
        for case_name, source in cases.items():
            with self.subTest(case_name=case_name):
                self.assertEqual(apply_layout_rules.remove_trailing_commas_from_calls(source), source)


class TestLayoutRules_Signatures(unittest.TestCase):

    def test_last_parameter_gets_trailing_comma(
        self,
    ):
        cases = {
            "def f(a): ...\n": "def f(a,): ...\n",
            "def f(*, a): ...\n": "def f(*, a,): ...\n",
            "def f(a, *values): ...\n": "def f(a, *values,): ...\n",
            "def f(a, /): ...\n": "def f(a, /,): ...\n",
            "def f(a, /, b): ...\n": "def f(a, /, b,): ...\n",
            "def f(a, **options): ...\n": "def f(a, **options,): ...\n",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(apply_layout_rules.split_signatures(source), expected)

    def test_signatures_that_need_no_comma_stay(
        self,
    ):
        for source in ("def f(): ...\n", "def f(a,): ...\n", "def f(*values,): ...\n", "def f(a, /,): ...\n"):
            with self.subTest(source=source):
                self.assertEqual(apply_layout_rules.split_signatures(source), source)


class TestLayoutRules_KeywordArguments(unittest.TestCase):

    def test_two_keyword_arguments_get_trailing_comma(
        self,
    ):
        self.assertEqual(
            apply_layout_rules.split_calls_with_keyword_arguments("compute(a, b=1, c=2)\n"),
            "compute(a, b=1, c=2,)\n",
        )

    def test_one_keyword_argument_stays(
        self,
    ):
        source = "compute(a, b, c=2)\n"
        self.assertEqual(apply_layout_rules.split_calls_with_keyword_arguments(source), source)

    def test_statement_with_type_check_comment_stays(
        self,
    ):
        source = "compute(b=1, c=2)  # pyright: ignore[reportCallIssue]\n"
        self.assertEqual(apply_layout_rules.split_calls_with_keyword_arguments(source), source)


class TestLayoutRules_NestedCalls(unittest.TestCase):

    def test_call_around_split_call_gets_trailing_comma(
        self,
    ):
        self.assertEqual(
            apply_layout_rules.split_nested_calls("outer(inner(b=1, c=2,))\n"),
            "outer(inner(b=1, c=2,),)\n",
        )

    def test_call_around_joined_call_stays(
        self,
    ):
        source = "outer(inner(a))\nouter(inner())\n"
        self.assertEqual(apply_layout_rules.split_nested_calls(source), source)


##
## === ENTRY POINT
##

if __name__ == "__main__":
    unittest.main()

## } U-TEST

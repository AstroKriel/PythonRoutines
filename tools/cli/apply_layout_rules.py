## { MODULE

##
## === DEPENDENCIES
##

## third-party
import libcst

##
## === GLOBAL PARAMS
##

TYPE_CHECK_COMMENT = "pyright: ignore"

##
## === LAYOUT CLASSES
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


class _RemoveTrailingCommasFromCalls(_CommaTransformer):

    def leave_Call(
        self,
        original_node: libcst.Call,
        updated_node: libcst.Call,
    ) -> libcst.Call:
        if (not updated_node.args) or (_count_keyword_arguments(updated_node) >= 2):
            return updated_node
        last_argument = updated_node.args[-1]
        if isinstance(last_argument.comma, libcst.MaybeSentinel):
            return updated_node
        if _check_comma_has_comment(last_argument.comma):
            return updated_node
        return updated_node.with_changes(
            args=(*updated_node.args[:-1], last_argument.with_changes(comma=libcst.MaybeSentinel.DEFAULT)),
        )


def _count_keyword_arguments(
    call: libcst.Call,
) -> int:
    return sum(1 for _argument in call.args if _argument.keyword is not None)


def _check_comma_has_comment(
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
        return updated_node.with_changes(params=_add_trailing_comma_to_signature(updated_node.params))


def _add_trailing_comma_to_signature(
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
    elif isinstance(params.star_arg, libcst.Param):
        if isinstance(params.star_arg.comma, libcst.MaybeSentinel):
            return params.with_changes(star_arg=params.star_arg.with_changes(comma=comma))
    elif params.params:
        last_param = params.params[-1]
        if isinstance(last_param.comma, libcst.MaybeSentinel):
            return params.with_changes(params=(*params.params[:-1], last_param.with_changes(comma=comma)))
    elif isinstance(params.posonly_ind, libcst.ParamSlash):
        ## the `/` comes last here, so it takes the comma.
        if isinstance(params.posonly_ind.comma, libcst.MaybeSentinel):
            return params.with_changes(posonly_ind=params.posonly_ind.with_changes(comma=comma))
    return params


class _SplitCallsWithKeywordArguments(_CommaTransformer):

    def leave_Call(
        self,
        original_node: libcst.Call,
        updated_node: libcst.Call,
    ) -> libcst.Call:
        if _count_keyword_arguments(updated_node) < 2:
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
## === LAYOUT RULES
## each function takes the text of a Python file and returns the changed text.
##


def remove_blank_lines_in_functions(
    source: str,
) -> str:
    """Remove the blank lines inside functions; the ones around a nested function or class stay."""
    return libcst.parse_module(source).visit(_RemoveBlankLinesInFunctions()).code


def remove_trailing_commas_from_calls(
    source: str,
) -> str:
    """Remove trailing commas from calls that name fewer than two arguments; `yapf` then joins what fits."""
    return libcst.parse_module(source).visit(_RemoveTrailingCommasFromCalls()).code


def split_signatures(
    source: str,
) -> str:
    """Add a trailing comma to each function signature, so that `yapf` puts every parameter on its own line."""
    return libcst.parse_module(source).visit(_SplitSignatures()).code


def split_calls_with_keyword_arguments(
    source: str,
) -> str:
    """Add a trailing comma to each call with two or more keyword arguments, so that `yapf` splits it."""
    return libcst.parse_module(source).visit(_SplitCallsWithKeywordArguments()).code


def split_nested_calls(
    source: str,
) -> str:
    """Add a trailing comma to each call whose only argument is a split call, so that `yapf` splits both."""
    return libcst.parse_module(source).visit(_SplitNestedCalls()).code


## } MODULE

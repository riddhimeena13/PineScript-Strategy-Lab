import re

from app.schemas.compiler import CompileResponse, Diagnostic


_VERSION = re.compile(r"^\\s*//\\s*@version=(\\d+)\\s*$", re.MULTILINE)
_DECLARATION = re.compile(r"\\b(indicator|strategy|library)\\s*\\(")


def validate_pine_source(source: str) -> CompileResponse:
    diagnostics: list[Diagnostic] = []
    version_match = _VERSION.search(source)
    language_version = version_match.group(1) if version_match else None

    if language_version is None:
        diagnostics.append(Diagnostic(
            severity="error", code="PINE001",
            message="Missing Pine version directive (for example: //@version=6).",
            line=1, column=1,
        ))
    elif language_version != "6":
        diagnostics.append(Diagnostic(
            severity="error", code="PINE002",
            message=f"Pine Script version {language_version} is not supported; use version 6.",
            line=source[:version_match.start()].count("\\n") + 1,
            column=1,
        ))

    declaration = _DECLARATION.search(source)
    script_type = declaration.group(1) if declaration else None
    if declaration is None:
        diagnostics.append(Diagnostic(
            severity="error", code="PINE003",
            message="Expected an indicator(), strategy(), or library() declaration.",
            line=1, column=1,
        ))

    pairs = {")": "(", "]": "[", "}": "{"}
    stack: list[tuple[str, int, int]] = []
    quote: str | None = None
    escaped = False
    line = column = 1
    in_comment = False
    index = 0
    while index < len(source):
        char = source[index]
        next_char = source[index + 1] if index + 1 < len(source) else ""
        if char == "\\n":
            if quote:
                diagnostics.append(Diagnostic(
                    severity="error", code="PINE004",
                    message="Unterminated string literal.", line=line, column=column,
                ))
                quote = None
            line += 1
            column = 1
            in_comment = False
            escaped = False
            index += 1
            continue
        if in_comment:
            index += 1
            column += 1
            continue
        if quote:
            if escaped:
                escaped = False
            elif char == "\\\\":
                escaped = True
            elif char == quote:
                quote = None
            index += 1
            column += 1
            continue
        if char == "/" and next_char == "/":
            in_comment = True
            index += 2
            column += 2
            continue
        if char in ("'", '"'):
            quote = char
        elif char in "([{":
            stack.append((char, line, column))
        elif char in ")]}":
            if not stack or stack[-1][0] != pairs[char]:
                diagnostics.append(Diagnostic(
                    severity="error", code="PINE005",
                    message=f"Unmatched closing delimiter '{char}'.",
                    line=line, column=column,
                ))
            else:
                stack.pop()
        index += 1
        column += 1

    if quote:
        diagnostics.append(Diagnostic(
            severity="error", code="PINE004",
            message="Unterminated string literal.", line=line, column=column,
        ))
    for delimiter, open_line, open_column in stack:
        diagnostics.append(Diagnostic(
            severity="error", code="PINE006",
            message=f"Unclosed delimiter '{delimiter}'.",
            line=open_line, column=open_column,
        ))

    return CompileResponse(
        valid=not any(item.severity == "error" for item in diagnostics),
        language_version=language_version,
        script_type=script_type,
        diagnostics=diagnostics,
    )

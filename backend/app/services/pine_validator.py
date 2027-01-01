import re

from app.schemas.compiler import CompileResponse, Diagnostic


_VERSION = re.compile(r"^\s*//\s*@version=(\d+)\s*$", re.MULTILINE)
_DECLARATION = re.compile(r"\b(indicator|strategy|library)\s*\(")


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
            line=source[:version_match.start()].count("\n") + 1,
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

    # Check delimiters while ignoring comments and quoted strings.
    pairs = {")": "(", "]": "[", "}": "{"}
    stack: list[tuple[str, int, int]] = []
    quote: str | None = None
    escaped = False
    line = column = 1
    in_comment = False
    for char in source:
        if char == "\n":
            line += 1
            column = 1
            in_comment = False
            if quote and not escaped:
                diagnostics.append(Diagnostic(
                    severity="error", code="PINE004",
                    message="Unterminated string literal.",
                    line=line - 1, column=column,
                ))
                quote = None
            escaped = False
            continue
        if in_comment:
            column += 1
            continue
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            column += 1
            continue
        if char == "/" and column < len(source) and source[source.find(char):source.find(char)+2] == "//":
            in_comment = True
            column += 1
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
        column += 1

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

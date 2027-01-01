from pydantic import BaseModel, Field


class CompileRequest(BaseModel):
    pine_source: str = Field(min_length=1, max_length=200_000)


class Diagnostic(BaseModel):
    severity: str
    code: str
    message: str
    line: int
    column: int


class CompileResponse(BaseModel):
    valid: bool
    language_version: str | None
    script_type: str | None
    diagnostics: list[Diagnostic]
    compiler_stage: str = "static-validation"

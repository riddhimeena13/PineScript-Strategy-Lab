from app.services.pine_validator import validate_pine_source


def test_valid_pine_v6_strategy_passes_static_checks() -> None:
    result = validate_pine_source(
        '// @version=6\nstrategy("EMA", overlay=true)\nif close > open\n    strategy.entry("L", strategy.long)\n'
    )
    assert result.valid is True
    assert result.language_version == "6"
    assert result.script_type == "strategy"
    assert result.diagnostics == []


def test_missing_version_is_reported() -> None:
    result = validate_pine_source('indicator("Demo")')
    assert not result.valid
    assert "PINE001" in {item.code for item in result.diagnostics}


def test_missing_script_declaration_is_reported() -> None:
    result = validate_pine_source("//@version=6\nplot(close)")
    assert "PINE003" in {item.code for item in result.diagnostics}


def test_unclosed_delimiter_is_reported() -> None:
    result = validate_pine_source('// @version=6\nindicator("Demo", overlay=true\n')
    assert "PINE006" in {item.code for item in result.diagnostics}


def test_delimiters_inside_strings_and_comments_are_ignored() -> None:
    result = validate_pine_source('// @version=6\nindicator("Demo ]") // ( ignored\nplot(close)\n')
    assert result.valid

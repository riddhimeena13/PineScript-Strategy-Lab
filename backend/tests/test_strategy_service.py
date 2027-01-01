from app.services.strategy_service import source_digest


def test_source_digest_is_stable() -> None:
    source = 'strategy("Example")\n'
    assert source_digest(source) == source_digest(source)


def test_source_digest_changes_when_source_changes() -> None:
    assert source_digest("close") != source_digest("open")


def test_source_digest_is_sha256_hex() -> None:
    digest = source_digest("strategy(\"Example\")")
    assert len(digest) == 64
    int(digest, 16)


def test_strategy_orm_relationships_configure() -> None:
    from sqlalchemy.orm import configure_mappers

    from app.models.strategy import Strategy, StrategyVersion

    configure_mappers()
    assert Strategy.versions.property.mapper.class_ is StrategyVersion

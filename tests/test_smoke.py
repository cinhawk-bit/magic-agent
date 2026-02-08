def test_smoke_basic_imports():
    # Lightweight import checks to ensure package is loadable
    import magic_agent  # noqa: F401
    from magic_agent.config import get_settings  # noqa: F401

    s = get_settings()
    assert s is not None

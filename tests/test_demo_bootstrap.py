from scripts.bootstrap_demo import demo_bootstrap_enabled


def test_empty_demo_database_requires_a_strong_password(db, monkeypatch):
    from scripts import bootstrap_demo
    import pytest

    monkeypatch.setattr(bootstrap_demo, "DEMO_PASSWORD", "")
    with pytest.raises(ValueError, match="at least 12 characters"):
        bootstrap_demo.bootstrap_if_empty()


def test_demo_bootstrap_does_not_touch_existing_users(db, monkeypatch):
    from conftest import make_tenant, make_user
    from scripts import bootstrap_demo

    tenant = make_tenant(db)
    make_user(db, tenant.id)
    monkeypatch.setattr(bootstrap_demo, "DEMO_PASSWORD", "")

    assert not bootstrap_demo.bootstrap_if_empty()


def test_demo_bootstrap_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("DEMO_BOOTSTRAP", raising=False)

    assert not demo_bootstrap_enabled()


def test_demo_bootstrap_requires_explicit_opt_in(monkeypatch):
    for value in ("0", "false", "no", ""):
        monkeypatch.setenv("DEMO_BOOTSTRAP", value)
        assert not demo_bootstrap_enabled()

    for value in ("1", "true", "yes", "on"):
        monkeypatch.setenv("DEMO_BOOTSTRAP", value)
        assert demo_bootstrap_enabled()

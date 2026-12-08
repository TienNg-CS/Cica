import importlib

import app.config as config


def reload_with(monkeypatch, tmp_path, env_file: str, **env):
    """Reload app.config with a fake backend/.env and the given real environment variables."""
    for name in ("DATABASE_URL", "GOOGLE_CLIENT_ID", "FRONTEND_URL", "CODESPACE_NAME",
                 "GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    (tmp_path / "app").mkdir()
    (tmp_path / ".env").write_text(env_file)
    monkeypatch.setattr("pathlib.Path.resolve", lambda self: tmp_path / "app" / "config.py")
    return importlib.reload(config)


def test_dotenv_values_and_sqlite_path(monkeypatch, tmp_path):
    cfg = reload_with(monkeypatch, tmp_path, "DATABASE_URL=sqlite:///./skincare.db\nGOOGLE_CLIENT_ID=abc.apps\n")
    try:
        assert cfg.settings.google_client_id == "abc.apps"
        assert cfg.settings.database_url == f"sqlite:///{tmp_path / 'skincare.db'}"
        assert cfg.settings.frontend_url == "http://localhost:3000"
    finally:
        monkeypatch.undo()
        importlib.reload(config)


def test_real_environment_overrides_dotenv(monkeypatch, tmp_path):
    cfg = reload_with(monkeypatch, tmp_path, "GOOGLE_CLIENT_ID=from-file\n", GOOGLE_CLIENT_ID="from-env")
    try:
        assert cfg.settings.google_client_id == "from-env"
    finally:
        monkeypatch.undo()
        importlib.reload(config)


def test_codespaces_frontend_url_and_empty_value(monkeypatch, tmp_path):
    cfg = reload_with(monkeypatch, tmp_path, "FRONTEND_URL=\n", CODESPACE_NAME="vui-ve-abc",
                      GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN="app.github.dev")
    try:
        assert cfg.settings.frontend_url == "https://vui-ve-abc-3000.app.github.dev"
    finally:
        monkeypatch.undo()
        importlib.reload(config)

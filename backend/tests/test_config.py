from warehouse_inventory_backend.core.config import ENV_FILE


def test_env_file_is_resolved_from_project_root() -> None:
    # Must not depend on the current working directory.
    assert ENV_FILE.is_absolute()
    assert ENV_FILE.name == ".env"
    assert (ENV_FILE.parent / "pyproject.toml").is_file()

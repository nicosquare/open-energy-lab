from pathlib import Path

import pytest

from open_energy_lab.core.credentials import read_credentials

KEYS = ("API_ID", "API_SECRET")


def test_exported_values_win_per_key_over_the_dotenv_file(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("API_ID=from-file\nAPI_SECRET='file secret'\nOTHER=ignored\n")

    values = read_credentials(KEYS, env_file=env, environ={"API_ID": "exported"})

    assert values == {"API_ID": "exported", "API_SECRET": "file secret"}


def test_missing_file_is_fine_when_everything_is_exported(tmp_path: Path) -> None:
    values = read_credentials(
        KEYS, env_file=tmp_path / "absent", environ={"API_ID": "a", "API_SECRET": "b"}
    )

    assert values == {"API_ID": "a", "API_SECRET": "b"}


def test_missing_keys_are_named_without_echoing_values(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("export API_ID=sensitive-value\nAPI_SECRET=\n")

    with pytest.raises(KeyError) as error:
        read_credentials(KEYS, env_file=env, environ={})

    assert "API_SECRET" in str(error.value)
    assert "sensitive-value" not in str(error.value)


@pytest.mark.parametrize(
    "text", ["API_ID=a\nAPI_ID=b\n", "API_ID='unclosed\n"]
)
def test_malformed_requested_lines_are_rejected(tmp_path: Path, text: str) -> None:
    env = tmp_path / ".env"
    env.write_text(text)

    with pytest.raises(ValueError):
        read_credentials(("API_ID",), env_file=env, environ={})

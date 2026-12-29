import pytest

from lucdn.config import config_path, load


@pytest.mark.parametrize("name", ["", "../outside", "/absolute", "a/b"])
def test_invalid_name(name: str) -> None:
    with pytest.raises(ValueError, match="Name"):
        config_path(name)


@pytest.mark.parametrize(
    "raw",
    [
        "[]",
        "{}",
        '{"path":".","remote":"repo","branch":1}',
        '{"path":".","remote":"repo","branch":"main","pending":false}',
    ],
)
def test_invalid_configuration(raw: str) -> None:
    path = config_path("data")

    path.parent.mkdir(parents=True)
    path.write_text(raw)

    with pytest.raises(ValueError, match="Invalid connection"):
        load("data")

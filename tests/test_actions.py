import pytest

from paddesk.actions import parse_combo


def test_parse_combo_basic():
    assert parse_combo("ctrl+shift+m") == [0x11, 0x10, ord("M")]
    assert parse_combo("win+d") == [0x5B, ord("D")]
    assert parse_combo("f5") == [0x74]
    assert parse_combo("ctrl++") == [0x11, 0x6B]


@pytest.mark.parametrize("bad", ["", "ctrl+pez", "f25", "ñ"])
def test_parse_combo_rejects(bad):
    with pytest.raises(ValueError):
        parse_combo(bad)

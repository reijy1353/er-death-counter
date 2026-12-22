from pathlib import Path

import pytest

from er_counter.settings import DEFAULT_TEXT, Settings, load_settings


def write(tmp_path, text, encoding="utf-8"):
    path = tmp_path / "settings.ini"
    path.write_text(text, encoding=encoding)
    return path


def test_missing_file_is_created_with_defaults(tmp_path):
    path = tmp_path / "settings.ini"
    assert load_settings(path) == Settings(opacity=0.70, only_over_game=True)
    assert path.read_text(encoding="utf-8") == DEFAULT_TEXT
    assert load_settings(path) == Settings(opacity=0.70, only_over_game=True)


def test_example_file_matches_defaults():
    example = Path(__file__).resolve().parent.parent / "settings.ini.example"
    assert example.read_text(encoding="utf-8") == DEFAULT_TEXT


def test_reads_values(tmp_path):
    path = write(tmp_path, "[overlay]\nopacity = 0.5\nonly_over_game = no\n")
    assert load_settings(path) == Settings(opacity=0.5, only_over_game=False)


@pytest.mark.parametrize("text, expected", [
    ("0.05", 0.2), ("7", 1.0), ("-1", 0.2), ("0,55", 0.55), ("0.5 ; my note", 0.5),
    ("abc", 0.70), ("", 0.70), ("nan", 0.70), ("50%", 0.70),
])
def test_opacity_values(tmp_path, text, expected):
    path = write(tmp_path, f"[overlay]\nopacity = {text}\n")
    assert load_settings(path).opacity == expected


def test_one_bad_value_keeps_the_other(tmp_path):
    path = write(tmp_path, "[overlay]\nopacity = 0.4\nonly_over_game = maybe\n")
    assert load_settings(path) == Settings(opacity=0.4, only_over_game=True)


def test_notepad_bom(tmp_path):
    path = write(tmp_path, "[overlay]\nopacity = 0.4\n", encoding="utf-8-sig")
    assert load_settings(path).opacity == 0.4


@pytest.mark.parametrize("raw", [b"no section here", b"\xff\xfe\x00garbage", b""])
def test_broken_file_gives_defaults_and_is_not_touched(tmp_path, raw):
    path = tmp_path / "settings.ini"
    path.write_bytes(raw)
    assert load_settings(path) == Settings()
    assert path.read_bytes() == raw


@pytest.mark.parametrize("text, expected", [
    ("[overlay]\nopacity = 0.4\n", True),  # file from before 0.4.0
    ("[bosses]\nauto_boss = no\n", False),
    ("[overlay]\nauto_boss = no\n", False),
    ("[bosses]\nauto_boss = maybe\n", True),
])
def test_auto_boss(tmp_path, text, expected):
    assert load_settings(write(tmp_path, text)).auto_boss is expected


@pytest.mark.parametrize("value, expected", [("3", 3), ("0", 0), ("-5", 0), ("lots", 10), ("", 10)])
def test_backups_to_keep(tmp_path, value, expected):
    assert load_settings(write(tmp_path, f"[backups]\nkeep = {value}\n")).backups == expected

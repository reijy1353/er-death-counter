from pathlib import Path

import pytest

from er_counter.settings import (DEFAULT_TEXT, LAUNCHER_NOTE, Settings, color_code, load_settings,
                                 save_launcher, save_settings)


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


QUIET = Settings(theme="quiet", quiet_look="number", quiet_mode="hidden", quiet_opacity=0.2, color="blue")


def test_reads_the_look(tmp_path):
    path = write(tmp_path, "[overlay]\ntheme = Quiet\nquiet_look = number\nquiet_mode = hidden\n"
                           "quiet_opacity = 0.2\ncolor = blue\n")
    assert load_settings(path) == QUIET


def test_look_defaults():
    s = Settings()
    assert (s.theme, s.quiet_look, s.quiet_mode, s.quiet_opacity, s.color) == (
        "box", "two_lines", "glow", 0.35, "gold")


def test_unknown_word_only_resets_that_setting(tmp_path):
    path = write(tmp_path, "[overlay]\ntheme = quiet\nquiet_look = huge\nquiet_mode = faint\n")
    assert load_settings(path) == Settings(theme="quiet", quiet_mode="faint")


@pytest.mark.parametrize("text, expected", [
    ("0.05", 0.10), ("0,30", 0.30), ("abc", 0.35), ("0.5 # note", 0.5), ("3", 1.0)])
def test_quiet_opacity_values(tmp_path, text, expected):
    assert load_settings(write(tmp_path, f"[overlay]\nquiet_opacity = {text}\n")).quiet_opacity == expected


@pytest.mark.parametrize("text, expected", [
    ("#C8B27A", "#c8b27a"), ("#c8b27a # note", "#c8b27a"), ("#c8b27a ; note", "#c8b27a"),
    ("White", "white"), ("#12", "gold"), ("pink", "gold"), ("", "gold")])
def test_color_values(tmp_path, text, expected):
    assert load_settings(write(tmp_path, f"[overlay]\ncolor = {text}\n")).color == expected


def test_color_code():
    assert color_code("gold") == "#c8b27a"
    assert color_code("#123456") == "#123456"


def test_hash_note_after_opacity(tmp_path):
    assert load_settings(write(tmp_path, "[overlay]\nopacity = 0.5 # note\n")).opacity == 0.5


def test_save_changes_only_that_line(tmp_path):
    before = DEFAULT_TEXT.replace("theme = box", "theme = box ; my note").replace("\n", "\r\n")
    path = tmp_path / "settings.ini"
    path.write_bytes(before.encode())
    save_settings(path, Settings(theme="quiet"))
    assert path.read_bytes().decode() == before.replace("theme = box ;", "theme = quiet ;")
    assert load_settings(path) == Settings(theme="quiet")


def test_save_into_an_older_file(tmp_path):
    path = write(tmp_path, "; mine\n[overlay]\nopacity = 0.4\n\n[bosses]\nauto_boss = no\n")
    settings = load_settings(path)
    settings.theme, settings.color = "quiet", "#123456"
    save_settings(path, settings)
    text = path.read_text(encoding="utf-8")
    overlay, rest = text.split("[bosses]")
    assert overlay.startswith("; mine\n[overlay]\nopacity = 0.4\n")
    assert rest == "\nauto_boss = no\n"
    assert "; box = " in overlay and "theme = quiet\n" in overlay
    assert load_settings(path) == settings


def test_save_without_an_overlay_section(tmp_path):
    path = write(tmp_path, "[bosses]\nauto_boss = no")
    save_settings(path, Settings(theme="quiet"))
    assert load_settings(path) == Settings(theme="quiet", auto_boss=False)


@pytest.mark.parametrize("raw", [
    b"no section here", b"\xff\xfe\x00garbage"])
def test_save_over_a_broken_file_keeps_a_copy(tmp_path, raw):
    path = tmp_path / "settings.ini"
    path.write_bytes(raw)
    save_settings(path, QUIET)
    assert load_settings(path) == QUIET
    assert (tmp_path / "settings.ini.bak").read_bytes() == raw


def test_save_creates_a_missing_file(tmp_path):
    save_settings(tmp_path / "settings.ini", QUIET)
    assert load_settings(tmp_path / "settings.ini") == QUIET
    assert [p.name for p in tmp_path.iterdir()] == ["settings.ini"]


def test_save_over_a_notepad_file(tmp_path):
    path = write(tmp_path, "[overlay]\nopacity = 0.4\n", encoding="utf-8-sig")
    save_settings(path, QUIET)
    assert load_settings(path) == QUIET


def test_save_over_a_value_that_runs_into_the_next_line(tmp_path):
    raw = "[overlay]\nopacity = 0.4\n  theme = box\n"
    path = write(tmp_path, raw)
    save_settings(path, Settings(opacity=0.5))
    assert load_settings(path) == Settings(opacity=0.5)
    assert (tmp_path / "settings.ini.bak").read_text() == raw


def test_replacing_a_broken_file_keeps_the_values_that_could_be_read(tmp_path):
    path = write(tmp_path, "[overlay]\nopacity = 0.4\n  theme = box\nonly_over_game = no\n"
                           "[bosses]\nauto_boss = no\n[backups]\nkeep = 50\n")
    assert save_settings(path, Settings(opacity=0.5)) is True
    assert load_settings(path) == Settings(
        opacity=0.5, only_over_game=False, auto_boss=False, backups=50)


def test_save_says_if_the_file_was_replaced(tmp_path):
    path = tmp_path / "settings.ini"
    assert save_settings(path, QUIET) is False
    assert save_settings(path, Settings()) is False
    path.write_text("no section here")
    assert save_settings(path, QUIET) is True


ODD = r"C:\Games\ERR #2 ;x\100% [é]\2 - Launch (Windows).BAT"


def test_launcher_is_read_back_unchanged(tmp_path):
    path = tmp_path / "settings.ini"
    assert save_launcher(path, ODD) is False
    assert load_settings(path) == Settings(launcher=ODD)
    assert f"\nlauncher = {ODD}\n" in path.read_text(encoding="utf-8")
    save_launcher(path, r"C:\b.exe")
    assert load_settings(path).launcher == r"C:\b.exe"


@pytest.mark.parametrize("text, expected", [
    ('[game]\nlauncher = "C:\\a b\\x.bat"\n', r"C:\a b\x.bat"), ("[game]\nLauncher=C:\\x.bat  \n", r"C:\x.bat"),
    ("[game]\nlauncher =\n", ""), ("[overlay]\nopacity = 0.70\n", ""),
    ("[overlay]\nlauncher = C:\\x.bat\n", "")])
def test_launcher_values(tmp_path, text, expected):
    assert load_settings(write(tmp_path, text)) == Settings(launcher=expected)


def test_launcher_goes_into_an_older_file(tmp_path):
    before = "; mine\n[overlay]\nopacity = 0.4 ; note\n\n[backups]\nkeep = 3\n"
    path = write(tmp_path, before)
    save_launcher(path, ODD)
    after = path.read_text(encoding="utf-8")
    assert after.startswith(before)
    assert after.endswith(f"\n[game]\n; {LAUNCHER_NOTE}\nlauncher = {ODD}\n")


def test_saving_the_look_keeps_the_launcher(tmp_path):
    path = tmp_path / "settings.ini"
    save_launcher(path, ODD)
    save_settings(path, QUIET)  # QUIET has no launcher
    assert load_settings(path).launcher == ODD


def test_replacing_a_broken_file_keeps_the_launcher(tmp_path):
    broken = f"[overlay]\nopacity = 0.4\n  theme = box\n[game]\nlauncher = {ODD}\n"
    path = write(tmp_path, broken)
    assert save_settings(path, Settings(opacity=0.5)) is True
    assert load_settings(path) == Settings(opacity=0.5, launcher=ODD)


def test_saving_the_launcher_over_a_broken_file(tmp_path):
    path = write(tmp_path, "no section here")
    assert save_launcher(path, ODD) is True
    assert load_settings(path) == Settings(launcher=ODD)
    assert (tmp_path / "settings.ini.bak").read_text() == "no section here"


def test_close_with_game(tmp_path):
    assert load_settings(tmp_path / "new.ini").close_with_game
    path = write(tmp_path, "[game]\nclose_with_game = no\nlauncher = C:\\a.exe\n")
    assert not load_settings(path).close_with_game
    save_settings(path, Settings(theme="quiet"))
    save_launcher(path, "C:\\b.exe")
    assert not load_settings(path).close_with_game


def test_close_with_game_survives_a_broken_file(tmp_path):
    path = write(tmp_path, "[game]\nclose_with_game = no\n")
    from er_counter.settings import _fresh
    assert "close_with_game = no" in _fresh(load_settings(path))


def test_locked_file_is_not_the_defaults(tmp_path, monkeypatch):
    from er_counter.settings import read_settings
    path = write(tmp_path, "[overlay]\ntheme = quiet\n")

    def locked(*a, **k):
        raise PermissionError("in use")
    monkeypatch.setattr(Path, "read_text", locked)
    with pytest.raises(OSError):
        read_settings(path)
    assert load_settings(path) == Settings()  # still never raises


@pytest.mark.parametrize("text, expected", [
    ("0", 0), ("90", 90), ("2,5", 2.5), ("-5", 0), ("abc", 30), ("", 30), ("nan", 30)])
def test_close_time(tmp_path, text, expected):
    from er_counter.settings import _fresh
    path = write(tmp_path, f"[game]\nclose_time = {text}\n")
    assert load_settings(path).close_time == expected
    path.write_text(_fresh(load_settings(path)))
    assert load_settings(path).close_time == expected

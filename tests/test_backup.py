from datetime import datetime, timedelta

import pytest

from er_counter.backup import list_backups, make_backup

START = datetime(2026, 12, 22, 16, 30, 5)


@pytest.fixture
def data(tmp_path):
    (tmp_path / "state.json").write_text("0")
    (tmp_path / "history" / "gleb").mkdir(parents=True)
    (tmp_path / "history" / "gleb" / "game.txt").write_text("Margit: 9")
    (tmp_path / "settings.ini").write_text("mine")
    return tmp_path


def back_up(data, keep=10, minutes=0):
    return make_backup([data / "state.json", data / "history"], data / "backups", keep,
                       START + timedelta(minutes=minutes))


def test_copies_everything(data):
    made = back_up(data)
    assert made == data / "backups" / "2026-12-22--16-30-05"
    assert (made / "state.json").read_text() == "0"
    assert (made / "history" / "gleb" / "game.txt").read_text() == "Margit: 9"
    assert [p.name for p in (data / "backups").iterdir()] == [made.name]  # no .tmp left


def test_no_copy_when_nothing_changed(data):
    back_up(data)
    assert back_up(data, minutes=1) is None
    (data / "history" / "gleb" / "game.txt").unlink()  # a lost file is a change too
    assert back_up(data, minutes=2) is not None


def test_keeps_the_newest_and_leaves_other_things_alone(data):
    mine = data / "backups" / "my own copy"
    mine.mkdir(parents=True)
    for i in range(5):
        (data / "state.json").write_text(str(i))
        back_up(data, keep=3, minutes=i)
    kept = list_backups(data / "backups")
    assert [(b / "state.json").read_text() for b in kept] == ["2", "3", "4"]
    assert mine.exists()


def test_zero_makes_and_deletes_nothing(data):
    back_up(data)
    (data / "state.json").write_text("1")
    assert back_up(data, keep=0, minutes=1) is None
    assert len(list_backups(data / "backups")) == 1


def test_first_start_ever(tmp_path):
    assert back_up(tmp_path) is None
    assert not (tmp_path / "backups").exists()


def test_leftover_from_a_crash(data):
    left = data / "backups" / "2026-12-22--16-30-05.tmp"
    left.mkdir(parents=True)
    (left / "junk").write_text("x")
    assert not (back_up(data) / "junk").exists()

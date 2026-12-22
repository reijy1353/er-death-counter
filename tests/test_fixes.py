"""Tests for the final-review fixes."""
import os
import sys
import types

from er_counter import memory
from er_counter.app import run_safely, single_instance
from er_counter.memory import GAMEDATAMAN_AOB, DeathReader


# --- fake pymem --------------------------------------------------------------
class FakePm:
    instances = []

    def __init__(self, image: bytes, ptr: int = 0, deaths: int = 0, pid: int = 1):
        self.image, self.ptr, self.deaths = image, ptr, deaths
        self.process_id = pid
        self.process_handle = object()
        self.closed = False
        self.scans = 0
        FakePm.instances.append(self)

    def read_bytes(self, addr, n):
        self.scans += 1
        return self.image[addr - BASE: addr - BASE + n]

    def read_ulonglong(self, addr):
        if self.closed:
            raise OSError("gone")
        return self.ptr

    def read_uint(self, addr):
        return self.deaths

    def close_process(self):
        self.closed = True


BASE = 0x1000


def aob_bytes(disp: int) -> bytes:
    pat = bytes.fromhex(GAMEDATAMAN_AOB.replace("?? ?? ?? ??", "00 00 00 00").replace(" ", ""))
    return pat[:3] + disp.to_bytes(4, "little", signed=True) + pat[7:]


def install_fake_pymem(monkeypatch, make_pm, module=True):
    pymem_mod = types.ModuleType("pymem")
    proc_mod = types.ModuleType("pymem.process")
    pymem_mod.Pymem = lambda name: make_pm()

    def module_from_name(handle, name):
        if not module:
            return None
        pm = FakePm.instances[-1]
        return types.SimpleNamespace(lpBaseOfDll=BASE, SizeOfImage=len(pm.image))

    proc_mod.module_from_name = module_from_name
    pymem_mod.process = proc_mod
    monkeypatch.setitem(sys.modules, "pymem", pymem_mod)
    monkeypatch.setitem(sys.modules, "pymem.process", proc_mod)
    FakePm.instances.clear()


# --- Important #1: cache slot even when GameDataMan is still null ---------------
def test_slot_cached_when_pointer_null_no_rescan(monkeypatch):
    image = b"\x00" * 16 + aob_bytes(100) + b"\x00" * 200
    install_fake_pymem(monkeypatch, lambda: FakePm(image, ptr=0))
    r = DeathReader()
    assert r.try_attach() is True  # title screen: pattern found, pointer null
    scans = FakePm.instances[-1].scans
    assert r.read() is None
    assert r.try_attach() is True
    assert FakePm.instances[-1].scans == scans  # no second scan
    FakePm.instances[-1].ptr, FakePm.instances[-1].deaths = 0x5000, 7
    assert r.read() == 7


def test_no_pattern_backs_off_instead_of_rescanning(monkeypatch):
    image = b"\x00" * 300
    install_fake_pymem(monkeypatch, lambda: FakePm(image, ptr=0, pid=42))
    clock = [1000.0]
    monkeypatch.setattr(memory.time, "monotonic", lambda: clock[0])
    r = DeathReader()
    assert r.try_attach() is False
    assert r.unsupported is True
    n = len(FakePm.instances)
    clock[0] += 10
    assert r.try_attach() is False
    total_scans = sum(pm.scans for pm in FakePm.instances[n:])
    assert total_scans == 0  # within back-off window: no scan
    assert all(pm.closed for pm in FakePm.instances)


# --- Important #3: no handle leak when the module lookup fails ----------------
def test_handle_closed_when_module_lookup_fails(monkeypatch):
    install_fake_pymem(monkeypatch, lambda: FakePm(b"\x00" * 10), module=False)
    r = DeathReader()
    assert r.try_attach() is False
    assert FakePm.instances[-1].closed is True


# --- Important #2: one failing event must not stop the event loop ------------
def test_run_safely_returns_error_text_instead_of_raising():
    def boom():
        raise PermissionError("state.json is locked")

    assert "state.json is locked" in run_safely(boom)


def test_run_safely_returns_none_on_success():
    assert run_safely(lambda: None) is None


# --- new character with 0 deaths must still be noticed ----------------------
def test_reading_sent_for_new_character_with_zero_deaths():
    from er_counter.app import reading_to_send

    assert reading_to_send("bagdan", 0, ("gleb", 5)) == ("bagdan", 0)


def test_reading_not_sent_twice_or_without_name():
    from er_counter.app import reading_to_send

    assert reading_to_send("gleb", 5, ("gleb", 5)) is None
    assert reading_to_send(None, 5, None) is None


# --- Important #5: only one copy may run ---------------------------------------
def test_single_instance_second_acquire_fails():
    name = f"Local\\er_death_counter_test_{os.getpid()}"  # tests may run side by side
    assert single_instance(name) is not None
    assert single_instance(name) is None

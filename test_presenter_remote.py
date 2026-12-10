"""Tests for presenter-remote's byte → key mapping and CLI guards."""
from __future__ import annotations

import importlib.machinery
import importlib.util
from pathlib import Path

import pytest

loader = importlib.machinery.SourceFileLoader("presenter_remote", str(Path(__file__).with_name("presenter-remote")))
spec = importlib.util.spec_from_loader("presenter_remote", loader)
pr = importlib.util.module_from_spec(spec)
loader.exec_module(pr)


def test_next_and_previous_map_to_page_keys():
    # bytes observed from asteroid-btsyncd on 2026-12-04: Next -> 01, Previous -> 00
    assert pr.key_for(b"\x01") == ("next", "Page_Down")
    assert pr.key_for(b"\x00") == ("previous", "Page_Up")


@pytest.mark.parametrize("data", [b"\x02", b"\x03", b"\x04\x32", b"", b"\x01\x00"])
def test_other_media_commands_are_ignored(data):
    # play 02, pause 03, volume 04+level, and malformed lengths
    assert pr.key_for(data) is None


def test_dry_run_sends_nothing(monkeypatch):
    calls = []
    monkeypatch.setattr(pr.subprocess, "run", lambda *a, **k: calls.append(a))
    pr.press("Page_Down", dry_run=True)
    assert calls == []
    pr.press("Page_Down", dry_run=False)
    assert calls == [(["xdotool", "key", "--clearmodifiers", "Page_Down"],)]


def test_missing_xdotool_fails(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr(pr.shutil, "which", lambda _: None)
    assert pr.main(["AA:BB:CC:DD:EE:FF"]) == 1
    assert "xdotool" in capsys.readouterr().err


def test_adapter_on_is_no_verdict():
    assert pr.adapter_verdict("hci2", ["on"] * 20, []) is None


def test_adapter_off_says_power_on():
    assert pr.adapter_verdict("hci2", ["off"] * 20, []) == "adapter hci2 is off: bluetoothctl power on"


def test_cycling_adapter_names_blueman_manager():
    v = pr.adapter_verdict("hci2", ["on", "on-disabling", "off", "off-enabling", "on"], [4242])
    assert v.startswith("adapter hci2 is power-cycling (on on-disabling off off-enabling)")
    assert "blueman-manager (pid 4242)" in v


def test_no_adapter():
    assert pr.adapter_verdict("hci0", [], []) == "no Bluetooth adapter on this laptop"


def test_run_says_each_diagnosis_once(capsys, monkeypatch):
    class Down:
        def __init__(self, *_a):
            pass

        async def __aenter__(self):
            raise RuntimeError("org.bluez.Error.Failed")

        async def __aexit__(self, *_a):
            pass

    verdicts = iter(["cycling", "cycling", None, None])

    async def diagnose(_w, _a):
        try:
            return next(verdicts)
        except StopIteration:
            raise KeyboardInterrupt from None

    async def no_sleep(_s):
        pass

    monkeypatch.setattr(pr.asyncio, "sleep", no_sleep)
    with pytest.raises(KeyboardInterrupt):
        pr.asyncio.run(pr.run(Down, "AA:BB", None, True, False, diagnose))
    assert capsys.readouterr().err.splitlines() == ["cycling", "laptop adapter is on again"]


def test_given_watch_is_remembered(tmp_path):
    saved = tmp_path / "asteroid-presenter" / "watch"
    assert pr.resolve_watch("AA:BB:CC:DD:EE:FF", saved) == "AA:BB:CC:DD:EE:FF"
    assert pr.resolve_watch(None, saved) == "AA:BB:CC:DD:EE:FF"
    assert pr.resolve_watch("11:22:33:44:55:66", saved) == "11:22:33:44:55:66"
    assert pr.resolve_watch(None, saved) == "11:22:33:44:55:66"


def test_no_watch_given_nor_remembered_fails(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert pr.main([]) == 1
    assert "give its address once" in capsys.readouterr().err

import sqlite3
import numpy as np
import pytest

from smartvision.api import Options
from smartvision.background import Background, duplicate
from smartvision.rules import Rules, Detection
from smartvision.settings import UNKNOWN, WORLD_START
from smartvision.store import Store
from smartvision.world import prepare_prompts

BOX = (123, 95, 168, 132)


def scene():
    base = np.full((210, 320, 3), 170, dtype=np.uint8)
    changed = base.copy()
    changed[95:132, 123:168] = (140, 50, 30)
    bg = Background()
    for _ in range(8):
        assert not bg.find(base, [], [])
    return bg, base, changed


def test_foreground_persists_and_clears():
    bg, base, changed = scene()
    for _ in range(65):
        (patch,) = bg.find(changed, [], [])
        assert duplicate(BOX, patch)
    assert not bg.find(base, [], [])


def test_avoid_person_and_named_duplicates():
    bg, _, changed = scene()
    assert not bg.find(changed, [], [BOX])
    assert not bg.find(changed, [(110, 15, 188, 159)], [])
    assert not duplicate(BOX, (190, 70, 220, 130))


def test_light_and_motion():
    bg, base, _ = scene()
    assert not bg.find(base + 50, [], [])
    moved = base.copy()
    moved[:100] = 30
    assert not bg.find(moved, [], [])


def test_initially_occluded_floor_is_not_an_object():
    bg = Background()
    blocked = np.full((210, 320, 3), 170, dtype=np.uint8)
    blocked[50:147, 70:130] = 5
    for _ in range(9):
        assert not bg.find(blocked, [(70, 50, 130, 147)], [])
    for _ in range(12):
        assert not bg.find(np.full_like(blocked, 170), [], [])


def test_prompt_validation_and_translation():
    assert prepare_prompts(["Ví tiền", "wallet", "purple bag"]) == (
        ("wallet", "Ví tiền"),
        ("purple bag", "purple bag"),
    )
    for bad in [[""], ["=CMD"], ["x" * 49], ["<html>"], ["prompt"] * 13]:
        with pytest.raises(ValueError):
            Options(prompts=bad)
    assert Options(classes=[], prompts=[], background=True)
    assert Options(classes=[], prompts=["keys"], background=False)
    assert len(Options().classes) == 24


def test_owner_from_recent_frames_and_upgraded_label():
    policy = Rules(timeout=2)
    for n in range(10):
        policy.update([Detection(6, 0, (80, 10, 135, 160))], n / 10, 320, 210)
    alerts = []
    for n in range(10, 70):
        obj = (
            Detection(10, UNKNOWN, BOX)
            if n < 29
            else Detection(15, WORLD_START, BOX, 0.77, None, "wallet")
        )
        alerts.extend(policy.update([obj], n / 10, 320, 210)[2])
    assert len(alerts) == 1
    assert alerts[0].owner == 6
    assert alerts[0].det.label == "wallet"
    assert alerts[0].det.method == "YOLO-World"


def test_existing_events_are_preserved(tmp_path):
    db = tmp_path / "smartvision.sqlite3"
    with sqlite3.connect(db) as con:
        con.execute("CREATE TABLE events (id TEXT PRIMARY KEY,kind TEXT)")
        con.execute("INSERT INTO events VALUES ('old','Vali')")
    storage = Store(tmp_path)
    assert storage.events()[0] == {"id": "old", "kind": "Vali", "method": "YOLO11"}

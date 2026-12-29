"""Tests for tools/registry.py: IDs, find, split, doctor, and undo."""

from __future__ import annotations

import sys
from pathlib import Path

TOOLKIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLKIT / "tools"))

import registry


def test_doctor_passes_on_seed_registry():
    reg = registry.load_reg()
    assert registry.cmd_doctor(reg) == 0


def test_find_matches_title_and_describer(capsys):
    reg = registry.load_reg()
    assert registry.cmd_find(reg, "yard shortcuts") == 0
    assert "T07" in capsys.readouterr().out


def test_next_id_is_append_only():
    reg = {"tools": {"T01": {"file": "a.py"}, "T09": {"file": "b.py"}}}
    assert registry.next_id(reg) == "T10"


def test_split_creates_children_and_keeps_parent(tmp_path, monkeypatch):
    reg = registry.load_reg()
    fake_reg = tmp_path / "registry.json"
    fake_menu = tmp_path / "TOOLS-MENU.md"
    monkeypatch.setattr(registry, "REG_PATH", fake_reg)
    monkeypatch.setattr(registry, "MENU_MD", fake_menu)
    assert registry.cmd_split(reg, "T07") == 0
    assert "T07a" in reg["tools"] and "T07b" in reg["tools"]
    assert reg["tools"]["T07"]["children"] == ["T07a", "T07b"]


def test_doctor_flags_unregistered_tool(tmp_path, monkeypatch, capsys):
    tools_dir = tmp_path / "tools"
    docs_dir = tmp_path / "docs" / "tools"
    tools_dir.mkdir(parents=True)
    docs_dir.mkdir(parents=True)
    (tools_dir / "a.py").write_text("print(1)\n", encoding="utf-8")
    (tools_dir / "rogue.py").write_text("print(2)\n", encoding="utf-8")
    (docs_dir / "a.md").write_text("# a\n", encoding="utf-8")
    import hashlib
    reg = {"tools": {"T01": {"id": "T01", "file": "a.py", "status": "active", "children": []}},
           "id_hash": hashlib.sha256(b"T01:a.py").hexdigest()[:16]}
    monkeypatch.setattr(registry, "HERE", tools_dir)
    assert registry.cmd_doctor(reg) == 1
    assert "rogue.py" in capsys.readouterr().out

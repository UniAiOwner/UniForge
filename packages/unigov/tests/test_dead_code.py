"""Unit tests for UniGov Safe Dead Code & Orphan AST Analyzer."""

import pytest
from pathlib import Path
from unigov.dead_code import DeadCodeScanner, DeadCodeReport, DeadSymbol


def test_dead_code_scanner_python(tmp_path: Path):
    src_dir = tmp_path / "src"
    src_dir.mkdir(parents=True)

    # File A declares UsedClass and DeadClass
    file_a = src_dir / "module_a.py"
    file_a.write_text(
        "class UsedClass:\n"
        "    def used_method(self):\n"
        "        pass\n\n"
        "class DeadClass:\n"
        "    def dead_method(self):\n"
        "        pass\n"
    )

    # File B uses UsedClass
    file_b = src_dir / "module_b.py"
    file_b.write_text(
        "from module_a import UsedClass\n"
        "x = UsedClass()\n"
    )

    scanner = DeadCodeScanner(tmp_path)
    report = scanner.scan()

    assert report.total_files_scanned == 2
    symbol_names = [s.symbol_name for s in report.dead_symbols]
    assert "DeadClass" in symbol_names
    assert "UsedClass" not in symbol_names


def test_dead_code_scanner_kotlin(tmp_path: Path):
    src_dir = tmp_path / "src"
    src_dir.mkdir(parents=True)

    # File A declares a Composable and ViewModel
    file_a = src_dir / "MyFeatureScreen.kt"
    file_a.write_text(
        "package com.example\n\n"
        "class MyDeadViewModel\n\n"
        "@Composable\n"
        "fun MyDeadComposable() {\n"
        "}\n\n"
        "@Composable\n"
        "fun MyActiveComposable() {\n"
        "}\n"
    )

    # File B uses MyActiveComposable
    file_b = src_dir / "NavGraph.kt"
    file_b.write_text(
        "package com.example\n\n"
        "fun setupNav() {\n"
        "    MyActiveComposable()\n"
        "}\n"
    )

    scanner = DeadCodeScanner(tmp_path)
    report = scanner.scan()

    assert report.total_files_scanned == 2
    dead_names = [s.symbol_name for s in report.dead_symbols if s.confidence == "HIGH"]
    assert "MyDeadViewModel" in dead_names
    assert "MyDeadComposable" in dead_names
    assert "MyActiveComposable" not in dead_names

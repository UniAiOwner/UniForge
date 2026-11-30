"""
Tests for UniWatch Multi-Language Parsers.
"""

from uniwatch.parsers import (
    validate_python_syntax,
    validate_json_syntax,
    validate_delimiter_balance,
)


def test_python_valid_syntax():
    code = """
def calculate_sum(a: int, b: int) -> int:
    return a + b
"""
    ok, err = validate_python_syntax(code, "valid.py")
    assert ok is True
    assert err is None


def test_python_invalid_syntax():
    code = """
def broken_fn(a, b:
    return a + b
"""
    ok, err = validate_python_syntax(code, "broken.py")
    assert ok is False
    assert "Syntax Error" in err


def test_json_valid_syntax():
    content = '{"name": "UniWatch", "active": true, "count": 42}'
    ok, err = validate_json_syntax(content, "valid.json")
    assert ok is True
    assert err is None


def test_json_invalid_syntax():
    content = '{"name": "UniWatch", "active": true, missing_quote}'
    ok, err = validate_json_syntax(content, "broken.json")
    assert ok is False
    assert "JSON Syntax Error" in err


def test_kotlin_balanced_delimiters():
    code = """
package com.uniai.core

class Engine(val id: String) {
    fun run() {
        val list = listOf(1, 2, 3)
        println("Processing ${list.size} items in engine $id")
    }
}
"""
    ok, err = validate_delimiter_balance(code, "Engine.kt")
    assert ok is True
    assert err is None


def test_kotlin_unbalanced_braces():
    code = """
package com.uniai.core

class Engine {
    fun broken() {
        println("missing closing brace")
}
"""
    ok, err = validate_delimiter_balance(code, "Engine.kt")
    assert ok is False
    assert "Unclosed delimiter '{'" in err


def test_kotlin_mismatched_brackets():
    code = """
val items = listOf(1, 2, 3]
"""
    ok, err = validate_delimiter_balance(code, "Test.kt")
    assert ok is False
    assert "Mismatched ']'" in err


def test_kotlin_char_literals():
    code = """
fun isBracket(c: Char): Boolean {
    return c == '}' || c == ')' || c == ']' || c == '{' || c == '(' || c == '['
}
"""
    ok, err = validate_delimiter_balance(code, "CharTest.kt")
    assert ok is True
    assert err is None


def test_toml_syntax_validation(tmp_path):
    from uniwatch.parsers import validate_file_syntax

    valid_toml = tmp_path / "good.toml"
    valid_toml.write_text('[project]\nname = "uniwatch"\n', encoding="utf-8")
    ok, err = validate_file_syntax(valid_toml)
    assert ok is True
    assert err is None

    broken_toml = tmp_path / "broken.toml"
    broken_toml.write_text('[project\nname = "uniwatch"\n', encoding="utf-8")
    ok_bad, err_bad = validate_file_syntax(broken_toml)
    assert ok_bad is False
    assert "TOML Syntax Error" in err_bad


def test_yaml_and_sql_syntax_validation(tmp_path):
    from uniwatch.parsers import validate_file_syntax

    good_yaml = tmp_path / "good.yaml"
    good_yaml.write_text("service:\n  port: 8080\n", encoding="utf-8")
    assert validate_file_syntax(good_yaml)[0] is True

    bad_yaml = tmp_path / "bad.yaml"
    bad_yaml.write_text("service:\n\tport: 8080\n", encoding="utf-8")
    ok_y, err_y = validate_file_syntax(bad_yaml)
    assert ok_y is False
    assert "YAML Syntax Error" in err_y

    good_sql = tmp_path / "good.sql"
    good_sql.write_text("SELECT count(*) FROM users WHERE name = 'O''Brien';\n", encoding="utf-8")
    assert validate_file_syntax(good_sql)[0] is True

    bad_sql = tmp_path / "bad.sql"
    bad_sql.write_text("SELECT count(* FROM users;\n", encoding="utf-8")
    ok_s, err_s = validate_file_syntax(bad_sql)
    assert ok_s is False
    assert "SQL Syntax Error" in err_s



import pytest

from patchpilot.codebase.parser import CodeParser


def test_parse_source_returns_tree():
    parser = CodeParser()
    tree = parser.parse_source("def foo():\n    return 1\n")

    assert tree.root_node.type == "module"
    assert tree.root_node.child_count > 0


def test_parse_source_detects_function_definition():
    parser = CodeParser()
    tree = parser.parse_source("def foo():\n    pass\n")

    function_nodes = [
        node for node in tree.root_node.children
        if node.type == "function_definition"
    ]
    assert len(function_nodes) == 1


def test_parse_source_detects_class_definition():
    parser = CodeParser()
    tree = parser.parse_source("class Foo:\n    pass\n")

    class_nodes = [
        node for node in tree.root_node.children
        if node.type == "class_definition"
    ]
    assert len(class_nodes) == 1


def test_parse_source_unsupported_language_raises():
    parser = CodeParser()

    with pytest.raises(ValueError):
        parser.parse_source("fn main() {}", language="rust")


def test_supports_known_and_unknown_languages():
    parser = CodeParser()

    assert parser.supports("python") is True
    assert parser.supports("rust") is False


def test_parse_file_reads_and_parses(tmp_path):
    file_path = tmp_path / "sample.py"
    file_path.write_text("def greet():\n    return 'hi'\n", encoding="utf-8")

    parser = CodeParser()
    tree = parser.parse_file(file_path)

    function_nodes = [
        node for node in tree.root_node.children
        if node.type == "function_definition"
    ]
    assert len(function_nodes) == 1


def test_parse_file_missing_file_raises(tmp_path):
    parser = CodeParser()

    with pytest.raises(FileNotFoundError):
        parser.parse_file(tmp_path / "does_not_exist.py")


def test_has_syntax_errors_false_for_valid_code():
    parser = CodeParser()
    tree = parser.parse_source("def foo():\n    return 1\n")

    assert parser.has_syntax_errors(tree) is False


def test_has_syntax_errors_true_for_broken_code():
    parser = CodeParser()
    tree = parser.parse_source("def foo(:\n    return 1\n")

    assert parser.has_syntax_errors(tree) is True
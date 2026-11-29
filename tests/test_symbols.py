from patchpilot.codebase.symbols import SymbolExtractor


def test_extract_top_level_function():
    extractor = SymbolExtractor()
    symbols = extractor.extract_from_source("def foo():\n    return 1\n")

    assert len(symbols) == 1
    assert symbols[0].name == "foo"
    assert symbols[0].kind == "function"
    assert symbols[0].parent is None


def test_extract_class_with_no_methods():
    extractor = SymbolExtractor()
    symbols = extractor.extract_from_source("class Foo:\n    pass\n")

    assert len(symbols) == 1
    assert symbols[0].name == "Foo"
    assert symbols[0].kind == "class"
    assert symbols[0].children == []


def test_extract_class_with_methods():
    source = (
        "class Foo:\n"
        "    def bar(self):\n"
        "        return 1\n"
        "\n"
        "    def baz(self):\n"
        "        return 2\n"
    )
    extractor = SymbolExtractor()
    symbols = extractor.extract_from_source(source)

    assert len(symbols) == 1
    class_symbol = symbols[0]
    assert class_symbol.name == "Foo"

    method_names = [m.name for m in class_symbol.children]
    assert method_names == ["bar", "baz"]
    assert all(m.kind == "method" for m in class_symbol.children)
    assert all(m.parent == "Foo" for m in class_symbol.children)


def test_extract_multiple_top_level_functions_and_classes():
    source = (
        "def foo():\n    pass\n\n"
        "class Bar:\n    def method_a(self):\n        pass\n\n"
        "def baz():\n    pass\n"
    )
    extractor = SymbolExtractor()
    symbols = extractor.extract_from_source(source)

    top_level_names = [s.name for s in symbols]
    assert top_level_names == ["foo", "Bar", "baz"]


def test_line_numbers_are_correct():
    source = "def foo():\n    return 1\n"
    extractor = SymbolExtractor()
    symbols = extractor.extract_from_source(source)

    assert symbols[0].start_line == 1
    assert symbols[0].end_line == 2


def test_flatten_includes_nested_methods():
    source = (
        "class Foo:\n"
        "    def bar(self):\n"
        "        pass\n"
    )
    extractor = SymbolExtractor()
    symbols = extractor.extract_from_source(source)
    flat = extractor.flatten(symbols)

    flat_names = [s.name for s in flat]
    assert flat_names == ["Foo", "bar"]


def test_extract_from_file(tmp_path):
    file_path = tmp_path / "sample.py"
    file_path.write_text("def greet():\n    return 'hi'\n", encoding="utf-8")

    extractor = SymbolExtractor()
    symbols = extractor.extract_from_file(file_path)

    assert len(symbols) == 1
    assert symbols[0].name == "greet"


def test_symbol_to_dict_shape():
    extractor = SymbolExtractor()
    symbols = extractor.extract_from_source("def foo():\n    pass\n")

    result = symbols[0].to_dict()
    assert result["name"] == "foo"
    assert result["kind"] == "function"
    assert "start_line" in result
    assert "end_line" in result
    assert result["children"] == []


def test_empty_source_returns_no_symbols():
    extractor = SymbolExtractor()
    symbols = extractor.extract_from_source("")

    assert symbols == []
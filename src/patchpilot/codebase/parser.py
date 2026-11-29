from pathlib import Path

import tree_sitter_python as tspython
from tree_sitter import Language, Parser


PYTHON_LANGUAGE = Language(tspython.language())


class CodeParser:
    """
    Thin wrapper around tree-sitter for parsing source files into
    syntax trees. Currently supports Python; more languages can be
    added by extending LANGUAGE_MAP.
    """

    LANGUAGE_MAP = {
        "python": PYTHON_LANGUAGE,
    }

    def __init__(self):
        self._parsers = {}

        for language_name, language in self.LANGUAGE_MAP.items():
            parser = Parser(language)
            self._parsers[language_name] = parser

    def supports(self, language: str) -> bool:
        return language in self._parsers

    def parse_source(self, source_code: str, language: str = "python"):
        """
        Parses raw source text and returns a tree-sitter Tree object.
        Raises ValueError if the language isn't supported.
        """
        if language not in self._parsers:
            raise ValueError(f"Unsupported language: {language}")

        parser = self._parsers[language]
        tree = parser.parse(bytes(source_code, "utf-8"))
        return tree

    def parse_file(self, file_path, language: str = "python"):
        """
        Reads a file from disk and parses it. Raises FileNotFoundError
        if the file doesn't exist.
        """
        path = Path(file_path)

        if not path.is_file():
            raise FileNotFoundError(f"File not found: {file_path}")

        source_code = path.read_text(encoding="utf-8", errors="replace")
        return self.parse_source(source_code, language=language)

    def has_syntax_errors(self, tree) -> bool:
        """Returns True if the parsed tree contains any ERROR nodes."""
        return self._contains_error(tree.root_node)

    def _contains_error(self, node) -> bool:
        if node.type == "ERROR" or node.is_missing:
            return True

        for child in node.children:
            if self._contains_error(child):
                return True

        return False
from dataclasses import dataclass, field

from patchpilot.codebase.parser import CodeParser


@dataclass
class Symbol:
    """A single extracted function, method, or class definition."""
    name: str
    kind: str              # "function" | "class" | "method"
    start_line: int         # 1-indexed, inclusive
    end_line: int           # 1-indexed, inclusive
    parent: str | None = None   # containing class name, for methods
    children: list = field(default_factory=list)  # nested Symbols (methods inside a class)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "kind": self.kind,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "parent": self.parent,
            "children": [child.to_dict() for child in self.children],
        }


class SymbolExtractor:
    """
    Walks a tree-sitter syntax tree and extracts function/class/method
    definitions as a flat and a nested view.
    """

    def __init__(self, parser: CodeParser | None = None):
        self.parser = parser or CodeParser()

    def _get_name_node_text(self, node, source_bytes: bytes) -> str:
        name_node = node.child_by_field_name("name")
        if name_node is None:
            return "<anonymous>"
        return source_bytes[name_node.start_byte:name_node.end_byte].decode("utf-8")

    def _extract_from_node(self, node, source_bytes: bytes, parent_name: str | None):
        """
        Recursively walks children of `node`, returning a list of Symbol
        objects found at this level (and nested within class bodies).
        """
        symbols = []

        for child in node.children:
            if child.type == "function_definition":
                name = self._get_name_node_text(child, source_bytes)
                kind = "method" if parent_name else "function"

                symbol = Symbol(
                    name=name,
                    kind=kind,
                    start_line=child.start_point[0] + 1,
                    end_line=child.end_point[0] + 1,
                    parent=parent_name,
                )
                symbols.append(symbol)

            elif child.type == "class_definition":
                class_name = self._get_name_node_text(child, source_bytes)

                class_symbol = Symbol(
                    name=class_name,
                    kind="class",
                    start_line=child.start_point[0] + 1,
                    end_line=child.end_point[0] + 1,
                    parent=parent_name,
                )

                # Find the class body and recurse into it to find methods.
                body_node = child.child_by_field_name("body")
                if body_node is not None:
                    class_symbol.children = self._extract_from_node(
                        body_node, source_bytes, parent_name=class_name
                    )

                symbols.append(class_symbol)

            else:
                # Keep walking in case definitions are nested in unexpected
                # wrapper nodes (e.g. decorated_definition).
                symbols.extend(
                    self._extract_from_node(child, source_bytes, parent_name)
                )

        return symbols

    def extract_from_source(self, source_code: str, language: str = "python") -> list[Symbol]:
        tree = self.parser.parse_source(source_code, language=language)
        source_bytes = bytes(source_code, "utf-8")
        return self._extract_from_node(tree.root_node, source_bytes, parent_name=None)

    def extract_from_file(self, file_path, language: str = "python") -> list[Symbol]:
        tree = self.parser.parse_file(file_path, language=language)
        source_code = tree.root_node.text.decode("utf-8")
        return self._extract_from_node(tree.root_node, source_code.encode("utf-8"), parent_name=None)

    def flatten(self, symbols: list[Symbol]) -> list[Symbol]:
        """Flattens nested symbols (e.g. methods inside classes) into one list."""
        flat = []

        for symbol in symbols:
            flat.append(symbol)
            if symbol.children:
                flat.extend(self.flatten(symbol.children))

        return flat
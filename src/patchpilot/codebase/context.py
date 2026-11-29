import re
from dataclasses import dataclass, field

from patchpilot.codebase.symbols import SymbolExtractor, Symbol


@dataclass
class ContextMatch:
    file_path: str
    score: int
    matched_symbols: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "file_path": self.file_path,
            "score": self.score,
            "matched_symbols": [s.to_dict() for s in self.matched_symbols],
        }


def _extract_keywords(task_description: str) -> set[str]:
    tokens = re.findall(r"[a-zA-Z_][a-zA-Z0-9_]*", task_description.lower())

    stopwords = {
        "the", "a", "an", "is", "are", "in", "on", "of", "to", "for",
        "and", "or", "it", "this", "that", "with", "fix", "bug", "error",
    }

    return {t for t in tokens if t not in stopwords and len(t) > 2}


def _tokenize(text: str) -> set[str]:
    """Breaks any text (path or source/content) into whole lowercase words."""
    return set(re.findall(r"[a-zA-Z_][a-zA-Z0-9_]*", text.lower()))


class ContextSelector:

    def __init__(self, symbol_extractor: SymbolExtractor | None = None):
        self.symbol_extractor = symbol_extractor or SymbolExtractor()

    def _score_symbol(self, symbol: Symbol, keywords: set[str]) -> int:
        name_tokens = _tokenize(symbol.name)
        return sum(1 for kw in keywords if kw in name_tokens)

    def _score_text(self, text: str, keywords: set[str]) -> int:
        """Whole-word overlap score between keywords and any text (path or content)."""
        text_tokens = _tokenize(text)
        return sum(1 for kw in keywords if kw in text_tokens)

    def select(
        self,
        task_description: str,
        files: dict[str, str],
        top_n: int = 10,
    ) -> list[ContextMatch]:
        keywords = _extract_keywords(task_description)
        matches = []

        for relative_path, source_code in files.items():
            path_score = self._score_text(relative_path, keywords)
            content_score = self._score_text(source_code, keywords)

            language = "python" if relative_path.endswith(".py") else None
            matched_symbols = []
            symbol_score_total = 0

            if language:
                try:
                    symbols = self.symbol_extractor.extract_from_source(
                        source_code, language=language
                    )
                except ValueError:
                    symbols = []

                flat_symbols = self.symbol_extractor.flatten(symbols)

                for symbol in flat_symbols:
                    symbol_score = self._score_symbol(symbol, keywords)
                    if symbol_score > 0:
                        matched_symbols.append(symbol)
                        symbol_score_total += symbol_score

            total_score = path_score + content_score + symbol_score_total

            if total_score > 0:
                matches.append(
                    ContextMatch(
                        file_path=relative_path,
                        score=total_score,
                        matched_symbols=matched_symbols,
                    )
                )

        matches.sort(key=lambda m: m.score, reverse=True)
        return matches[:top_n]
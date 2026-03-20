from __future__ import annotations

import random
from pathlib import Path
from typing import TYPE_CHECKING

from app.base.base_accessor import BaseAccessor

if TYPE_CHECKING:
    from app.web.app import Application

_WORD_LISTS_DIR = Path(__file__).parent / "word_lists"


class DictionaryAccessor(BaseAccessor):
    WIKTIONARY_URL = "https://{lang}.wiktionary.org/w/api.php"
    WORD_LISTS: dict[str, list[str]] = {}

    def __init__(self, app: "Application") -> None:
        super().__init__(app)

    async def connect(self, app: "Application") -> None:
        for lang in ("en", "ru", "es", "pt"):
            path = _WORD_LISTS_DIR / f"{lang}.txt"
            if path.exists():
                self.WORD_LISTS[lang] = [
                    w.strip()
                    for w in path.read_text(encoding="utf-8").splitlines()
                    if w.strip()
                ]

    async def validate_word(self, word: str, language: str) -> bool:
        """Проверяет слово через Wiktionary API. Возвращает True, если слово существует"""
        url = self.WIKTIONARY_URL.format(lang=language)
        try:
            async with self.app.store.http_session.get(
                url,
                params={"action": "query", "titles": word, "format": "json"},
                timeout=5,
            ) as resp:
                data = await resp.json()
                pages = data.get("query", {}).get("pages", {})
                return "-1" not in pages
        except Exception:
            # При ошибке сети — разрешаем слово (graceful degradation)
            return True

    def find_word_for_system(
        self, letter: str, language: str, exclude: set[str]
    ) -> str | None:
        """Находит случайное слово из встроенного списка для системного игрока"""
        candidates = [
            w
            for w in self.WORD_LISTS.get(language, [])
            if w and w[0].lower() == letter.lower() and w.lower() not in exclude
        ]
        return random.choice(candidates) if candidates else None

"""Text helpers."""
import re

__all__ = ["slugify", "word_count", "truncate", "title_case", "initials", "reading_time"]


def slugify(text: str, separator: str = "-") -> str:
    return separator.join(re.findall(r"[a-z0-9]+", text.lower()))


def word_count(text: str) -> int:
    return len(text.split())


def truncate(text: str, limit: int, suffix: str = "...") -> str:
    if limit < len(suffix):
        raise ValueError("limit is shorter than the suffix")
    if len(text) <= limit:
        return text
    return text[: limit - len(suffix)] + suffix


def title_case(text: str) -> str:
    return re.sub(r"\S+", lambda m: m.group(0)[:1].upper() + m.group(0)[1:].lower(), text)


def initials(text: str) -> str:
    return "".join(word[0].upper() for word in text.split())


def reading_time(text: str, words_per_minute: int = 200) -> int:
    if words_per_minute < 1:
        raise ValueError("words_per_minute must be at least 1")
    return -(-word_count(text) // words_per_minute)

"""Sentence captions and whitespace-token offsets for reader subtitles."""

import re


_WORDS = re.compile(r"\S+")
_BOUNDARIES = re.compile(
    r'''[.!?…。！？]+["'’”»)\]}）】」』〉》]*(?=\s|$)|[\r\n]+'''
)


def subtitle_for_word(text: str, word_index: int) -> tuple[str, tuple[int, int] | None]:
    """Return the sentence containing a Reader whitespace token and its span."""
    words = list(_WORDS.finditer(text))
    if not words:
        return "", None
    word = words[max(0, min(word_index, len(words) - 1))]
    start, end = 0, len(text)
    for boundary in _BOUNDARIES.finditer(text):
        if boundary.end() <= word.start():
            start = boundary.end()
        elif boundary.end() >= word.end():
            end = boundary.end()
            break
    sentence = text[start:end]
    origin = start + len(sentence) - len(sentence.lstrip())
    return sentence.strip(), (word.start() - origin, word.end() - origin)

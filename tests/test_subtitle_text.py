import pytest

from subtitle_text import subtitle_for_word


@pytest.mark.parametrize(
    "text,index,caption,highlight",
    [
        ("", 0, "", None),
        (" \n\t ", 100, "", None),
        ("  Hello world.  Next sentence! ", 1, "Hello world.", (6, 12)),
        ("  Hello world.  Next sentence! ", 2, "Next sentence!", (0, 4)),
        ("First sentence. Second one.", -4, "First sentence.", (0, 5)),
        ("First sentence. Second one.", 99, "Second one.", (7, 11)),
        ('He said “hello.” Then left.', 2, 'He said “hello.”', (8, 16)),
        ("Read (this sentence!) Next.", 2, "Read (this sentence!)", (11, 21)),
        ("Price is 3.14 today. Next.", 2, "Price is 3.14 today.", (9, 13)),
        ("Visit example.com today. Next.", 1, "Visit example.com today.", (6, 17)),
        ("First line\nSecond line", 2, "Second line", (0, 6)),
        ("First line\r\n\r\nSecond line", 1, "First line", (6, 10)),
        ("Wait… Next thought.", 1, "Next thought.", (0, 4)),
        ("你好。 再见！", 1, "再见！", (0, 3)),
        ("שלום עולם! משפט נוסף.", 1, "שלום עולם!", (5, 10)),
        ("  unfinished sentence  ", 1, "unfinished sentence", (11, 19)),
    ],
)
def test_current_sentence_and_word(text, index, caption, highlight):
    assert subtitle_for_word(text, index) == (caption, highlight)

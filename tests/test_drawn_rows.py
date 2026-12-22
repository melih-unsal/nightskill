"""Lists an app draws itself: their rows are read from the screen. The words are the ones OCR gave for the furniture
catalog of Sweet Home 3D (a Java list with no children on the accessibility bus)."""

from nightskill.drivers.base import Element, resolve_selector
from nightskill.drivers.drawn_rows import captions, names_row, numbered
from nightskill.drivers.position_check import Word

WORDS = [Word(t, b) for t, b in [
    ("Abdominal", (4, 56, 59, 9)), ("b...", (68, 56, 15, 9)), ("Acacia", (107, 56, 38, 9)), ("Air", (175, 56, 15, 9)),
    ("conditio...", (195, 56, 53, 9)), ("Air", (259, 56, 15, 9)), ("conditio", (279, 56, 44, 9)),
    ("Apple", (174, 133, 31, 11)), ("iMac", (210, 133, 26, 9)), ("..", (241, 140, 4, 2)),
    ("Aquarium", (183, 210, 54, 11)), ("Aquarium", (267, 210, 54, 11)), (">", (285, 234, 11, 8))]]


def test_the_words_under_the_pictures_are_one_caption_each():
    rows = [name for name, _ in numbered(captions(WORDS))]
    assert rows[:4] == ["Abdominal b...", "Acacia", "Air conditio...", "Air conditio... (2)"]
    assert rows[-2:] == ["Aquarium", "Aquarium (2)"] and not any(">" in r for r in rows)


def test_the_rest_of_a_picture_and_an_i_read_as_l_are_put_right():
    assert [n for n, _ in captions([Word("_", (0, 1, 4, 9)), Word("lron", (6, 0, 20, 9)), Word("bed", (30, 0, 16, 9))])] == [
        "Iron bed"]


def test_a_row_of_a_tree_is_its_whole_line():
    line = [Word("Doors", (40, 10, 30, 9)), Word("and", (90, 10, 20, 9)), Word("windows", (140, 10, 40, 9))]
    assert captions(line, whole_lines=True) == [("Doors and windows", (40, 10, 140, 9))]
    assert len(captions(line)) == 3


def test_a_row_shown_cut_short_is_found_by_its_full_name():
    rows = [Element(id=f"e{i}", role="list item", name=n, bbox=b, attrs={"drawn": "1"})
            for i, (n, b) in enumerate(numbered(captions(WORDS)))]
    assert resolve_selector(rows, {"role": "list item", "name": "Air conditioner"}).id == "e2"
    assert resolve_selector(rows, {"role": "list item", "name": "Acacia"}).id == "e1"
    assert resolve_selector(rows, {"role": "list item", "name": "Aquarium (2)"}).name == "Aquarium (2)"
    assert resolve_selector(rows, {"role": "list item", "name": "Bathtub"}) is None
    assert not names_row("Ab...", "Abdominal bench")
    assert names_row("Airmattress", "Air mattress")


def test_rows_that_differ_only_in_a_lost_space_are_counted_together():
    box = (0, 0, 9, 9)
    assert [n for n, _ in numbered([("Cornersofa", box), ("Corner sofa", box)])] == ["Corner sofa", "Corner sofa (2)"]


def test_a_label_without_its_colon_finds_the_field_not_the_text_inside_it():
    fields = [Element(id="e1", role="spin button", name="Price:"), Element(id="e2", role="text", name="Price")]
    assert resolve_selector(fields, {"role": "spin button", "name": "Price"}).id == "e1"
    assert resolve_selector(fields, {"role": "text", "name": "Price"}).id == "e2"

import random
import sys

import pytest

from p2obt.backend import utils

NUMBER: int = random.randint(100000, 199999)


@pytest.mark.parametrize(
    ("is_terminal", "no_color", "term", "expected"),
    [
        (True, "", "xterm", "\x1b[31mExample\x1b[0m\n"),
        (False, "", "xterm", "Example\n"),
        (True, "1", "xterm", "Example\n"),
        (True, "", "dumb", "Example\n"),
    ],
)
def test_cprint(monkeypatch, capsys, is_terminal, no_color, term, expected) -> None:
    monkeypatch.setattr(sys.stdout, "isatty", lambda: is_terminal)
    monkeypatch.setenv("NO_COLOR", no_color)
    monkeypatch.setenv("TERM", term)

    utils.cprint("Example", "red")

    assert capsys.readouterr().out == expected


def test_cprint_unknown_color() -> None:
    with pytest.raises(ValueError, match="Unknown console color"):
        utils.cprint("Example", "orange")


@pytest.mark.skip(reason="Test not yet implemented.")
def test_replace_elements() -> None:
    """Tests the backend.utils.replace_elements function."""


@pytest.mark.parametrize("input_str", [f"HD{' ' * i}{NUMBER}" for i in range(2)])
def test_add_space(input_str: str) -> None:
    """Tests the backend.utils.add_space function."""
    assert utils.add_space(input_str) == f"HD {NUMBER}"


@pytest.mark.parametrize("input_str", [f"HD{' ' * i}{NUMBER}" for i in range(1, 5)])
def test_remove_spaces(input_str: str) -> None:
    """Tests the backend.utils.remove_spaces function."""
    assert utils.remove_spaces(input_str) == f"HD {NUMBER}"


@pytest.mark.parametrize(
    "input_str", [f"{l}HD {NUMBER}{r}" for l, r in [("(", ")"), ("[", "]"), ("{", "}")]]
)
def test_remove_parenthesis(input_str: str) -> None:
    """Tests the backend.utils.remove_parenthesis function."""
    assert utils.remove_parenthesis(input_str) == f"HD {NUMBER}"


def test_contains_element() -> None:
    """Tests the backend.utils.contains_element function."""


@pytest.mark.skip(reason="Test not yet implemented.")
def test_convert_proper_motions() -> None:
    """Tests the backend.utils.convert_proper_motions function."""

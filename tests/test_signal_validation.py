import pytest

from silentsos.logic.signal import validate_sequence


def test_valid_sequences():
    assert validate_sequence(["left", "UP", "Right"]) == ["LEFT", "UP", "RIGHT"]
    assert len(validate_sequence(["LEFT", "RIGHT", "LEFT", "DOWN"])) == 4


@pytest.mark.parametrize("bad", [
    ["LEFT", "RIGHT"],                       # too short
    ["LEFT", "RIGHT", "UP", "DOWN", "LEFT"],  # too long
    ["LEFT", "LEFT", "UP"],                  # repeated move
    ["LEFT", "SPIN", "UP"],                  # unknown move
    "LEFT RIGHT UP",                         # not a list
    None,
])
def test_invalid_sequences(bad):
    with pytest.raises(ValueError):
        validate_sequence(bad)

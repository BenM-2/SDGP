"""
@Author:        Jonathan Lincoln-Smith
@Date:          18/12/2026
@Name:          test_delivery.py
@Description:   Automated tests for delivery data parsing and validation.
"""

import pytest

from delivery.delivery_parsing.delivery import (
    read_csv,
    parse_headquarters,
    parse_sectors,
    validate_time,
)
from delivery.errors.errors import IOError as DeliveryIOError, ParsingError


def test_read_csv():
    """Check that all 26 data rows are imported correctly."""

    data = read_csv()

    assert len(data) == 26
    assert data[0] == ["A", "17", "", "", "A1", "A2", "7"]


def test_parse_headquarters():
    """Check that headquarters travel times match Table A."""

    data = read_csv()
    result = parse_headquarters(data)

    assert result == {"A": 17, "B": 18, "C": 19, "D": 20}


def test_parse_sectors():
    """Check that sector connections are grouped by delivery area."""

    data = read_csv()
    result = parse_sectors(data)

    assert set(result) == {"A", "B", "C", "D"}
    assert len(result["A"]) == 7
    assert len(result["B"]) == 5
    assert len(result["C"]) == 7
    assert len(result["D"]) == 7
    assert result["A"][0] == [1, 2, 7]


def test_missing_file(tmp_path):
    """Check that a missing CSV file raises an error."""

    file_path = tmp_path / "missing.csv"

    with pytest.raises(DeliveryIOError):
        read_csv(file_path)


def test_empty_file(tmp_path):
    """Check that an empty CSV file raises an error."""

    file_path = tmp_path / "empty.csv"
    file_path.write_text("", encoding="utf-8")

    with pytest.raises(ParsingError):
        read_csv(file_path)


def test_invalid_columns(tmp_path):
    """Check that an incorrect column count raises an error."""

    file_path = tmp_path / "invalid.csv"
    file_path.write_text(
        "Area,Time,Sector\nA,17,A1\n",
        encoding="utf-8"
    )

    with pytest.raises(ParsingError):
        read_csv(file_path)


@pytest.mark.parametrize("value, expected", [
    ("0", 0),
    ("5", 5),
    ("17", 17),
    ("120", 120),
])
def test_valid_travel_time(value, expected):
    """Check that valid travel times are converted into integers."""

    assert validate_time(value, 2) == expected


@pytest.mark.parametrize("value", [
    "",
    "-5",
    "abc",
    "5.5",
])
def test_invalid_travel_time(value):
    """Check that invalid travel times raise a parsing error."""

    with pytest.raises(ParsingError):
        validate_time(value, 2)


def test_alternative_dataset():
    """Check that an alternative delivery dataset is processed correctly."""

    data = [
        ["E", "25", "", "", "E10", "E11", "8"],
        ["", "", "", "", "E11", "E12", "12"],
    ]

    headquarters = parse_headquarters(data)
    sectors = parse_sectors(data)

    assert headquarters == {"E": 25}
    assert sectors == {"E": [[10, 11, 8], [11, 12, 12]]}
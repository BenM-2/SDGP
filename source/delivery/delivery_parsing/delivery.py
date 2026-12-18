"""
@Author:        Jonathan Lincoln-Smith
@Date:          17/12/2026
@Name:          delivery.py
@Description:   Reads delivery area and sector travel times from an external data file.   
"""

import csv
import re
from pathlib import Path

from ..errors.errors import IOError as DeliveryIOError, ParsingError

DEFAULT_FILE = Path(__file__).parent / "data_files" / "Table_A.csv"


def read_csv(file_path: Path = DEFAULT_FILE) -> list[list[str]]:
    """Read the CSV file and return the data without column headings."""

    try:
        with file_path.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.reader(file)
            next(reader, None)
            data = list(reader)
        
    except OSError as error:
        raise DeliveryIOError(f"Unable to read file: {file_path}") from error

    if not data:
        raise ParsingError("The CSV file contains no delivery data.")

    for row_number, row in enumerate(data, start=2):
        if len(row) != 7:
            raise ParsingError(
                f"Invalid number of columns on row {row_number}. "
                f"Expected 7, found {len(row)}."
            )

    return data


def validate_time(value: str, row_number: int) -> int:
    """Validate and convert a travel time into a non-negative integer."""

    if not value:
        raise ParsingError(f"Missing travel time on row {row_number}.")

    try:
        time = int(value)

    except ValueError as error:
        raise ParsingError(
            f"Invalid travel time on row {row_number}: {value}."
        ) from error

    if time < 0:
        raise ParsingError(
            f"Negative travel time on row {row_number}: {value}."
        )

    return time


def parse_headquarters(data: list[list[str]]) -> dict[str, int]:
    """Extract travel times from headquarters to each delivery area."""

    headquarters_times = {}

    for row_number, row in enumerate(data, start=2):
        area = row[0].strip()
        time = row[1].strip()

        if not area and not time:
            continue

        if not area:
            raise ParsingError(
                f"Missing delivery area on row {row_number}."
            )

        headquarters_times[area] = validate_time(time, row_number)

    return headquarters_times


def parse_sectors(data: list[list[str]]) -> dict[str, list[list[int]]]:
    """Extract and group sector travel times by delivery area."""

    sector_times = {}

    for row_number, row in enumerate(data, start=2):
        start = row[4].strip()
        end = row[5].strip()
        time = row[6].strip()

        if not start and not end and not time:
            continue

        if not start or not end:
            raise ParsingError(
                f"Missing sector identifier on row {row_number}."
            )

        for sector in (start, end):
            if not re.fullmatch(r"[A-Z][1-9][0-9]*", sector):
                raise ParsingError(
                    f"Invalid sector identifier on row {row_number}: {sector}."
                )

        if start[0] != end[0]:
            raise ParsingError(
                f"Sectors belong to different areas on row {row_number}."
            )

        if start == end:
            raise ParsingError(
                f"Identical sectors on row {row_number}."
            )

        
        area = start[0]
        source = int(start[1:])
        destination = int(end[1:])
        travel_time = validate_time(time, row_number)

        if area not in sector_times:
            sector_times[area] = []

        sector_times[area].append([source, destination, travel_time])

    return sector_times


if __name__ == "__main__":
    data = read_csv()
    headquarters_times = parse_headquarters(data)
    sector_times = parse_sectors(data)

    print("Headquarters travel times:")
    print(headquarters_times)

    print("\nInternal sector travel times:")

    for area, connections in sector_times.items():
        print(f"{area}: {connections}")
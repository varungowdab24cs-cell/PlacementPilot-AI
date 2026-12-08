"""Create a new database for the expanded curriculum and paired assessments."""

import argparse

from scripts.create_demo_database import _create_database
from scripts.curriculum_dataset import PREREQUISITES, benchmark_forms, curriculum_questions


def create_curriculum_database(destination):
    rows = curriculum_questions()
    return _create_database(
        destination, rows, prerequisites=PREREQUISITES, benchmark_forms=benchmark_forms(rows),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", required=True)
    args = parser.parse_args()
    try:
        path = create_curriculum_database(args.destination)
    except ValueError as error:
        parser.exit(1, f"{error}\n")
    print(f"Created curriculum database at {path} with 96 curriculum questions and two 30-question forms.")


if __name__ == "__main__":
    main()

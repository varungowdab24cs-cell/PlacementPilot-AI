"""Preview by default; explicitly --apply to an existing absolute SQLite path."""
import argparse

from scripts.load_learning_resources import load_database
from scripts.coding_problem_dataset import load_problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--dry-run', action='store_true')
    group.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    try:
        report = load_database(args.database, apply=args.apply, loader=load_problems)
        print(('Applied: ' if args.apply else 'Preview only: ') + str(report))
    except ValueError as exc:
        parser.exit(1, f'Loading refused: {exc}\n')
    except Exception:
        parser.exit(1, 'Loading failed; transaction rolled back. Check the destination schema and permissions.\n')


if __name__ == '__main__':
    main()

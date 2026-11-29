"""Private CLI for frozen-policy comparisons; production uses python -m pgm."""
from .__main__ import main as _main


def main(argv=None):
    return _main(argv, _reference=True)


if __name__ == "__main__":
    main()

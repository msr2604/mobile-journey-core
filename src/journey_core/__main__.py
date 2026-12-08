"""`python -m journey_core`: print the version and what the package holds."""

from journey_core import __version__


def main() -> None:
    print(f"mobile-journey-core {__version__}: screen, platform, llm, book, workspace, catalog")


if __name__ == "__main__":
    main()

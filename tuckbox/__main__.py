"""Lets `python -m tuckbox` work like the `tuckbox` command."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())

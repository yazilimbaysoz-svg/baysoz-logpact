"""Baysöz Labs <baysozlabs@proton.me> — package entry point."""

from .cli import main

__all__ = ["main"]

if __name__ == "__main__":
    raise SystemExit(main())

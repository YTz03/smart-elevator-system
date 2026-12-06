"""CLI launcher for the FastAPI gateway (`python -m smart_elevator.api`)."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

import uvicorn

from smart_elevator.api.app import create_app


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m smart_elevator.api",
        description="Run the Smart Elevator FastAPI server.",
    )
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0).")
    parser.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000).")
    parser.add_argument(
        "--plugins-dir",
        type=Path,
        default=None,
        help="Optional directory of drop-in *.py allocator plugins.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Launch the Uvicorn ASGI server for `smart_elevator.api`."""
    args = _build_parser().parse_args(list(argv) if argv is not None else None)
    application = create_app(plugins_dir=args.plugins_dir)
    uvicorn.run(application, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

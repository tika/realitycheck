"""Run the Reality Check 3-camera simulation teleop collection server."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import uvicorn

from collector.app import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description="Reality Check 3-camera teleop collection server")
    parser.add_argument("--host", default=os.environ.get("RC_COLLECTOR_HOST", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("RC_COLLECTOR_PORT", "8080")))
    parser.add_argument("--data-dir", default=os.environ.get("RC_DATA_DIR", ""))
    args = parser.parse_args()

    data_dir = Path(args.data_dir) if args.data_dir else None
    app = create_app(data_dir=data_dir)
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()

"""Launch local documentation server for STK Attitude Designer."""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
import webbrowser
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Serve the STK Attitude Designer wiki on localhost.")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind (default: 8000)")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host address (default: 127.0.0.1)")
    parser.add_argument("--no-browser", action="store_true", help="Do not automatically open the browser")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    mkdocs_cfg = repo_root / "mkdocs.yml"
    if not mkdocs_cfg.exists():
        print(f"Error: mkdocs.yml not found at {mkdocs_cfg}", file=sys.stderr)
        return 1

    cmd = [
        sys.executable,
        "-m",
        "mkdocs",
        "serve",
        "--config-file",
        str(mkdocs_cfg),
        "--dev-addr",
        f"{args.host}:{args.port}",
    ]

    print(f"=== STK Attitude Designer Technical Wiki Server ===")
    print(f"Serving local documentation at: http://{args.host}:{args.port}/")
    print(f"Press Ctrl+C to terminate the server.\n")

    if not args.no_browser:
        # Schedule browser opening shortly after server starts
        import threading
        def open_browser():
            time.sleep(1.2)
            webbrowser.open(f"http://{args.host}:{args.port}/")
        threading.Thread(target=open_browser, daemon=True).start()

    try:
        proc = subprocess.run(cmd, cwd=str(repo_root))
        return proc.returncode
    except KeyboardInterrupt:
        print("\nDocumentation server stopped by user.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())


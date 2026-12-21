"""Launcher: `python -m croer.explore [--port N]`.

Read-only pilot explorer. Same stack and start-up as the review app (croer.review): Streamlit
bound to 127.0.0.1 only (the Supek login node is shared), first free port from --port, and a
random access token, so the app opens only from the printed URL. See docs/explorer.md.
"""

from __future__ import annotations

import argparse
import os
import secrets
import sys
from pathlib import Path

from croer.review.__main__ import HOST, free_port


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m croer.explore",
                                 description="Read-only explorer of the pilot results.")
    ap.add_argument("--port", type=int, default=8601, help="first port to try")
    ap.add_argument("--all", action="store_true", help="show every detail page, not only "
                    "Pilot and Primjer")
    a = ap.parse_args(argv)
    token = secrets.token_urlsafe(18)
    port = free_port(a.port)
    os.environ["CROER_EXPLORE_TOKEN"] = token
    if a.all:
        os.environ["CROER_EXPLORE_ALL"] = "1"
    os.environ.setdefault("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "false")
    print(f"\n  Open:  http://{HOST}:{port}/?token={token}\n  Token: {token}\n"
          f"  Port:  {port}  (tunnel: see docs/explorer.md)\n", flush=True)
    from streamlit.web import cli as stcli

    sys.argv = ["streamlit", "run", str(Path(__file__).with_name("app.py")),
                "--server.address", HOST, "--server.port", str(port),
                "--server.headless", "true", "--browser.gatherUsageStats", "false",
                "--server.fileWatcherType", "none", "--server.runOnSave", "false",
                "--global.showWarningOnDirectExecution", "false"]
    sys.exit(stcli.main())


if __name__ == "__main__":
    main()

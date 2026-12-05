"""Start the local server or generate a private configuration without echoing secrets."""

import argparse
import socket
import sys
import threading
import webbrowser
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic, sleep

import uvicorn
from pydantic import ValidationError

from ..assets import DEFAULT_ASSET, DEFAULT_ASSETS
from ..contracts import AnalysisRequest, ResearchInputs
from ..history import HistoryService
from ..knowledge import demo_documents
from ..operating import GenerationMetadata, generate_operating_case
from ..persistence.errors import StorageError
from ..persistence.sqlite import SQLiteRepository
from ..telemetry import Scenario, start_observed_at
from .app import create_app
from .boundary import LocalHostOnly
from .settings import APISettings, initialize_config, load_settings

DEMO_CONFIG = Path(".local/demo/api-config.json")
# (asset, scenario, seed). Each catalog asset gets a record; the fan loss stays last so it
# leads the lists, and the seeds of the first asset's records are unchanged.
DEMO_RECORDS = (
    (DEFAULT_ASSET, Scenario.NORMAL, 42),
    ("synthetic-unit-02", Scenario.NORMAL, 46),
    (DEFAULT_ASSET, Scenario.SENSOR_MISSING, 43),
    (DEFAULT_ASSET, Scenario.COOLING_LOSS, 44),
    (DEFAULT_ASSET, Scenario.FAN_LOSS, 45),
)


def seed_demo(settings: APISettings) -> int:
    """Record a few analyses into an empty demo database; returns how many were added."""
    with SQLiteRepository(settings.database, create=True) as repo:
        if repo.list_incidents(limit=1):
            return 0
        history = HistoryService(repo)
        conditions = {asset.asset_id: asset.default_conditions for asset in DEFAULT_ASSETS}
        for asset_id, scenario, seed in DEMO_RECORDS:

            def metadata(start: datetime, asset_id=asset_id, scenario=scenario, seed=seed):
                return GenerationMetadata(
                    scenario=scenario,
                    count=360,
                    seed=seed,
                    start=start,
                    conditions=conditions[asset_id],
                    asset_id=asset_id,
                )

            generation = metadata(
                start_observed_at(
                    datetime.now(UTC), lambda probe: generate_operating_case(metadata(probe)).observation_time
                )
            )
            case = generate_operating_case(generation)
            request = AnalysisRequest(
                window=case.window,
                as_of=case.observation_time,
                research=ResearchInputs(documents=demo_documents()),
            )
            history.analyze(request, actor="demo-seed", generation=generation)
        return len(DEMO_RECORDS)


def demo_link(settings: APISettings) -> str:
    # The key travels in the URL fragment: browsers never send it to the server, and the
    # panel removes it from the address bar as soon as it has read it.
    return f"http://127.0.0.1:{settings.port}/panel/#access={settings.write_token.get_secret_value()}"


def open_when_listening(link: str, port: int, timeout_s: float = 15.0) -> None:
    """Open the browser once the local server accepts connections, not before."""

    def wait() -> None:
        deadline = monotonic() + timeout_s
        while monotonic() < deadline:
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            except OSError:
                sleep(0.1)
                continue
            webbrowser.open(link)
            return

    threading.Thread(target=wait, name="demo-browser", daemon=True).start()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CanovaTwin X local API")
    parser.add_argument("command", choices=("serve", "init", "demo"), nargs="?", default="serve")
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--no-browser", action="store_true", help="demo: print the link without opening it")
    args = parser.parse_args(argv)
    config = args.config or (DEMO_CONFIG if args.command == "demo" else Path(".local/api-config.json"))
    try:
        if args.command == "init":
            initialize_config(config)
            print("Private API configuration created. Existing files are never overwritten.")
            return 0
        if args.command == "demo" and not config.exists():
            initialize_config(config)
        settings = load_settings(config)
        app = create_app(settings)
        if args.command == "demo":
            added = seed_demo(settings)
            link = demo_link(settings)
            print(f"Demo workspace: {config.parent} ({added} sample analyses added).")
            print(f"Open the panel, already signed in as writer:\n  {link}")
            print("The link holds the demo write key. Do not share it.", flush=True)
            if not args.no_browser:
                open_when_listening(link, settings.port)
        uvicorn.run(
            LocalHostOnly(app),
            host="127.0.0.1",
            port=settings.port,
            access_log=False,
            server_header=False,
        )
        return 0
    except (OSError, ValidationError, ValueError, StorageError):
        print(
            "API configuration or startup failed; check the private configuration and database.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

"""Run a synthetic handover on an isolated loopback server and discard the database."""

import json
import socket
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep

import uvicorn

from relay.api import create_app
from relay.demo import at, run, seed
from relay.store import SQLiteStore


def smoke() -> dict[str, object]:
    with TemporaryDirectory(prefix="relay-") as folder, socket.socket() as listener:
        db = Path(folder) / "demo.sqlite3"
        seed(SQLiteStore(db))
        app = create_app(db, clock=lambda: at(15), offline=True)
        # Keep the socket bound between port selection and startup.
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(
            uvicorn.Config(app, access_log=False, log_config=None, ws="none")
        )
        worker = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        worker.start()
        try:
            deadline = monotonic() + 10
            while not server.started:
                if not worker.is_alive() or monotonic() >= deadline:
                    raise RuntimeError("Local demo server failed to start.")
                sleep(0.01)
            return run(f"http://127.0.0.1:{port}")
        finally:
            server.should_exit = True
            worker.join(timeout=10)
            if worker.is_alive():
                raise RuntimeError("Local demo server failed to stop.")


if __name__ == "__main__":
    print(json.dumps(smoke(), indent=2))

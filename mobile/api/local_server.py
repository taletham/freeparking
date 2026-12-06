#starts the real FastAPI backend (backend/) on this computer, in a background thread, so the whole
#system runs with one command. used when FREEPARKING_API_URL isn't set (see __init__.py).
#it's exactly the same backend as `uvicorn backend.main:app`, just started from inside the app

import socket
import threading
import time

STARTUP_TIMEOUT_SECONDS = 30


def start_local_backend():
    #returns the URL the backend is listening on, once it's ready
    import uvicorn
    from backend.main import app

    with socket.socket() as sock: #ask the OS for a free port
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, name="freeparking-backend", daemon=True).start()

    deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS

    while not server.started:
        if time.monotonic() > deadline:
            raise RuntimeError("The FreeParKing backend didn't start. Try running it on its own: uvicorn backend.main:app")

        time.sleep(0.05)

    return f"http://127.0.0.1:{port}"

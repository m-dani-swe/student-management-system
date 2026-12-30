"""Run the app so other computers on the school network can open it.

Start it with start_network.bat (or: python serve_network.py).
Uses waitress, a proper server, instead of Flask's built-in development one.
"""

import os
import socket

from waitress import serve

from app import app

PORT = int(os.environ.get("PORT", "5000"))


def this_computer_address():
    """The address other computers use to reach this one (not 127.0.0.1)."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("10.255.255.255", 1))  # nothing is sent; this only picks the network card
        return probe.getsockname()[0]
    except OSError:
        return "this-computer's-IP"
    finally:
        probe.close()


if __name__ == "__main__":
    print("\nStudent Management System is running.")
    print(f"  On this computer:      http://127.0.0.1:{PORT}")
    print(f"  On other computers:    http://{this_computer_address()}:{PORT}")
    print(f"                    or   http://{socket.gethostname()}:{PORT}")
    print("Keep this window open. Close it to stop the app.\n")
    serve(app, host="0.0.0.0", port=PORT, threads=8)

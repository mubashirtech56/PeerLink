"""Input checks for the GUI startup dialog. No Qt imports, so it is easy to test."""

import socket

MAX_NAME_LENGTH = 24
MIN_PORT = 1024
MAX_PORT = 65535


def validate_name(text):
    """Return (name, None) when the name is usable, or (None, error message)."""
    name = (text or "").strip()
    if name == "":
        return None, "Please enter a display name."
    if len(name) > MAX_NAME_LENGTH:
        return None, "The name can be at most " + str(MAX_NAME_LENGTH) + " characters."
    # chat.py uses "|" as the field separator inside chat payloads
    if "|" in name:
        return None, 'The name cannot contain the "|" character.'
    if not name.isprintable():
        return None, "The name contains characters that cannot be shown."
    return name, None


def validate_port(text):
    """Return (port, None) when the text is a usable TCP port, or (None, error message)."""
    text = (text or "").strip()
    if text == "" or not text.isdigit():
        return None, "The port must be a whole number."
    port = int(text)
    if port < MIN_PORT or port > MAX_PORT:
        return None, "Choose a port between " + str(MIN_PORT) + " and " + str(MAX_PORT) + "."
    return port, None


def check_port_available(port, host="0.0.0.0"):
    """Return None if the TCP port is free, otherwise a readable error message.

    TCPServer sets SO_REUSEADDR. On Windows that option lets a second program
    bind a port that is already in use, so starting the server would not fail.
    A plain bind (no options) does fail in that case, so we test with one first.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind((host, port))
    except OSError:
        return ("TCP port " + str(port) + " is already in use by another program. "
                "Close that program or choose a different port.")
    finally:
        sock.close()
    return None

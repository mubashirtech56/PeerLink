"""
PeerLink application entry point.

    python -m src.main                         open the desktop GUI
    python -m src.main --name NAME --port PORT open the GUI and skip the startup dialog
    python -m src.main --cli NAME PORT [HOST PORT]
                                               terminal chat (same as python -m src.application.chat)
"""

import argparse
import sys


def run_cli(args):
    from src.application import chat
    sys.argv = ["src.application.chat"] + args
    chat.main()
    return 0


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    if len(argv) > 0 and argv[0] == "--cli":
        return run_cli(argv[1:])

    parser = argparse.ArgumentParser(prog="python -m src.main", description="PeerLink desktop GUI")
    parser.add_argument("--name", help="display name (skips the startup dialog together with --port)")
    parser.add_argument("--port", type=int, help="TCP port to listen on")
    parser.add_argument("--rendezvous", help="rendezvous server for WAN discovery (e.g. HOST:PORT)")
    parser.add_argument("--cli", action="store_true",
                        help="use the terminal chat instead: --cli NAME PORT [HOST PORT]")
    options = parser.parse_args(argv)

    try:
        from src.application.gui.app import run_gui
    except ImportError as e:
        print("The PeerLink GUI needs PySide6:", e)
        print("Install it with:  pip install -r requirements.txt")
        print("Or use the terminal chat:  python -m src.main --cli NAME PORT")
        return 1
    return run_gui(options.name, options.port, options.rendezvous)


if __name__ == "__main__":
    sys.exit(main())

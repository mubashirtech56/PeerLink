"""Repeatable two-physical-device NAT traversal diagnostic.

Run the rendezvous server on a publicly reachable host:
    python -m src.discovery.physical_nat_test server --port 5004

Run each peer on a separate device:
    python -m src.discovery.physical_nat_test peer --peer-id peer-a --server-host SERVER_IP --target-peer-id peer-b
    python -m src.discovery.physical_nat_test peer --peer-id peer-b --server-host SERVER_IP --target-peer-id peer-a

Start both peer commands as close together as possible.
"""

import argparse
import json
import socket
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional

from src.discovery.hole_punching import UDPHolePuncher
from src.discovery.rendezvous_server import RendezvousServer, RendezvousClient


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def local_ip_addresses() -> list:
    addresses = set()
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            address = info[4][0]
            if not address.startswith("127."):
                addresses.add(address)
    except OSError:
        pass

    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("1.1.1.1", 80))
        addresses.add(probe.getsockname()[0])
    except OSError:
        pass
    finally:
        probe.close()
    return sorted(addresses)


def save_json(result: Dict, output: Optional[str]) -> Optional[Path]:
    if not output:
        return None
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return path


def run_server(args) -> int:
    server = RendezvousServer(host=args.host, port=args.port, peer_timeout=args.peer_timeout)
    server.start()
    print(json.dumps({
        "timestamp": utc_now(),
        "role": "rendezvous-server",
        "host": args.host,
        "port": args.port,
        "status": "running",
    }, indent=2))
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print(json.dumps({"timestamp": utc_now(), "role": "rendezvous-server", "status": "stopped"}))
    finally:
        server.stop()
    return 0


def run_peer(args) -> int:
    client = RendezvousClient(
        peer_id=args.peer_id,
        username=args.username,
        server_host=args.server_host,
        server_port=args.server_port,
        tcp_port=args.tcp_port,
        udp_port=args.udp_port,
    )
    puncher = UDPHolePuncher(peer_id=args.peer_id, sock=client.sock)

    result = {
        "timestamp": utc_now(),
        "role": "peer",
        "peer_id": args.peer_id,
        "username": args.username,
        "server": f"{args.server_host}:{args.server_port}",
        "target_peer_id": args.target_peer_id,
        "os_interface_ips": local_ip_addresses(),
        "local_udp_port": puncher.local_port,
        "registered": False,
        "mapped_endpoint": None,
        "target_endpoint": None,
        "connection_request_sent": False,
        "hole_punch_success": False,
    }

    try:
        ack = client.register(timeout=args.register_timeout)
        if not ack:
            result["error"] = "registration failed or rendezvous server unreachable"
            print(json.dumps(result, indent=2))
            save_json(result, args.output)
            return 1

        result["registered"] = True
        result["mapped_endpoint"] = {
            "ip": client.mapped_ip,
            "port": client.mapped_port,
        }

        deadline = time.monotonic() + args.lookup_timeout
        target = None
        while time.monotonic() < deadline:
            target = client.get_peer(args.target_peer_id, timeout=min(1.0, args.lookup_timeout))
            if target:
                break
            time.sleep(0.3)

        if not target:
            result["error"] = "target peer not registered or not visible"
            print(json.dumps(result, indent=2))
            save_json(result, args.output)
            return 2

        target_ip = target.get("public_ip")
        target_port = target.get("public_port")
        result["target_endpoint"] = {"ip": target_ip, "port": target_port}

        request = client.request_connection(args.target_peer_id, timeout=args.lookup_timeout)
        result["connection_request_sent"] = request is not None

        print(json.dumps({**result, "status": "starting simultaneous hole punch"}, indent=2), flush=True)
        started = time.monotonic()
        success = puncher.punch(
            target_ip,
            target_port,
            attempts=args.attempts,
            interval=args.interval,
            timeout=args.timeout,
        )
        elapsed = round(time.monotonic() - started, 3)

        result["hole_punch_success"] = success
        result["elapsed_seconds"] = elapsed
        result["status"] = "success" if success else "failure"
        if not success:
            result["limitation"] = (
                "No bidirectional PUNCH_ACK/SYN exchange occurred; possible firewall, "
                "CGNAT/symmetric NAT, endpoint mismatch, or peer process timing issue"
            )

        print(json.dumps(result, indent=2), flush=True)
        saved = save_json(result, args.output)
        if saved:
            print(json.dumps({"result_file": str(saved)}, indent=2))
        return 0 if success else 3
    finally:
        try:
            client.deregister(timeout=1.0)
        except Exception:
            pass
        puncher.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="PeerLink two-device NAT traversal test")
    subparsers = parser.add_subparsers(dest="mode", required=True)

    server = subparsers.add_parser("server", help="run the rendezvous server")
    server.add_argument("--host", default="0.0.0.0")
    server.add_argument("--port", type=int, default=5004)
    server.add_argument("--peer-timeout", type=float, default=30.0)

    peer = subparsers.add_parser("peer", help="run one peer on a physical device")
    peer.add_argument("--peer-id", required=True)
    peer.add_argument("--username", default="PhysicalPeer")
    peer.add_argument("--server-host", required=True)
    peer.add_argument("--server-port", type=int, default=5004)
    peer.add_argument("--target-peer-id", required=True)
    peer.add_argument("--tcp-port", type=int, default=5000)
    peer.add_argument("--udp-port", type=int, default=5001)
    peer.add_argument("--attempts", type=int, default=30)
    peer.add_argument("--interval", type=float, default=0.1)
    peer.add_argument("--timeout", type=float, default=6.0)
    peer.add_argument("--register-timeout", type=float, default=3.0)
    peer.add_argument("--lookup-timeout", type=float, default=3.0)
    peer.add_argument("--output", help="write machine-readable JSON evidence")

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if args.mode == "server":
        return run_server(args)
    return run_peer(args)


if __name__ == "__main__":
    raise SystemExit(main())

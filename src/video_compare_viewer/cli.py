"""Command-line interface for VideoCompareViewer."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .manifest import ScanError, write_manifest
from .server import create_server


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="vcv", description="Compare video and image-sequence results")
    parser.add_argument("--version", action="version", version="%(prog)s 0.1.0")
    commands = parser.add_subparsers(dest="command", required=True)

    scan = commands.add_parser("scan", help="build manifest.json from a comparison root")
    scan.add_argument("root", type=Path)
    scan.add_argument("--output", "-o", type=Path)
    scan.add_argument("--reference", help="layer name to use as the spatial reference")

    serve = commands.add_parser("serve", help="serve a comparison root and bundled viewer")
    serve.add_argument("root", type=Path)
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--reference", help="layer name used when regenerating the manifest")
    serve.add_argument("--no-scan", action="store_true", help="use an existing manifest.json")
    serve.add_argument("--quiet", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "scan":
            destination = write_manifest(args.root, args.output, args.reference)
            print(f"wrote {destination}")
            return 0

        root = args.root.expanduser().resolve()
        if not args.no_scan:
            destination = write_manifest(root, reference=args.reference)
            print(f"wrote {destination}")
        server = create_server(root, args.host, args.port, args.quiet)
        host, port = server.server_address[:2]
        print(f"serving {root} at http://{host}:{port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nstopped")
        finally:
            server.server_close()
        return 0
    except (ScanError, FileNotFoundError, OSError) as error:
        print(f"vcv: error: {error}", file=sys.stderr)
        return 2

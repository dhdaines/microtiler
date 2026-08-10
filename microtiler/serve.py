"""Trivially simple server for gzip-compressed vector tiles."""

from http.server import SimpleHTTPRequestHandler


def main():
    import argparse
    from http.server import HTTPServer
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--host", help="Host or IP address to serve from", default="localhost"
    )
    parser.add_argument(
        "-p", "--port", type=int, help="Port to serve from", default=8000
    )
    parser.add_argument(
        "--origin", type=str, help="Allow requests from this origin"
    )
    parser.add_argument(
        "directory", type=Path, help="Directory to serve from"
    )

    args = parser.parse_args()

    class MyServer(HTTPServer):
        def finish_request(self, request, client_address):
            """Override finish_request to pass directory to handler."""
            self.RequestHandlerClass(
                request, client_address, self, directory=args.directory
            )

    class MyRequestHandler(SimpleHTTPRequestHandler):
        def end_headers(self):
            """Override end_headers to add Content-Encoding"""
            if ".pbf" in self.path:
                self.send_header("Content-Encoding", "gzip")
            if args.origin:
                self.send_header("Access-Control-Allow-Origin", args.origin)
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
                self.send_header("Vary", "Origin")
            super().end_headers()

    with MyServer((args.host, args.port), MyRequestHandler) as httpd:
        print(f"serving at {args.host}:{args.port}")
        httpd.serve_forever()


if __name__ == "__main__":
    main()

"""Convert MBTiles metadata to TileJSON 3.0.0"""

import json

def main():
    import argparse
    import json
    from http.server import HTTPServer
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "-b",
        "--base-url",
        default="http://localhost:8000",
        help="Base URL from which tiles are to be served",
    )
    parser.add_argument('metadata', help="Input metadata", type=Path)
    parser.add_argument('tilejson', help="Output TileJSON", type=Path)
    args = parser.parse_args()

    metadata = json.loads(args.metadata.read_text())
    if "vector_layers" not in metadata and "json" in metadata:
        # WTF, Planetiler
        data = json.loads(metadata["json"])
        metadata.update(data)
    converted_bounds = [float(x.strip()) for x in metadata["bounds"].split(",")]
    converted_center = [float(x.strip()) for x in metadata["center"].split(",")]
    tilejson = {
        "tilejson": "3.0.0",
        "tiles": [
            f"{args.base_url}/{{z}}/{{x}}/{{y}}.pbf",
        ],
        "vector_layers": metadata["vector_layers"],
        "attribution": metadata["attribution"],
        "bounds": converted_bounds,
        "center": converted_center,
        "minzoom": int(metadata["minzoom"]),
        "maxzoom": int(metadata["maxzoom"]),
        "attribution": """<a href="https://www.openstreetmap.org/copyright" target="_blank">&copy; OpenStreetMap contributors</a>""",
    }
    args.tilejson.write_text(json.dumps(tilejson, indent=2))

if __name__ == "__main__":
    main()

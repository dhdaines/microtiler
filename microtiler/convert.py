"""
Convert OSM to tiles using Planetiler.
"""

import argparse
import datetime
import json
import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.error import HTTPError

THISDIR = Path(__file__).parent
DATADIR = THISDIR / "data"
# TODO: ~/Library/whatever on MacOS and %BORK%/%BORK%/%BORK% on Windows
SHARE = Path(os.environ["HOME"]) / ".local" / "share"
MTDIR = SHARE / "microtiler"
PTURL = (
    "https://github.com/onthegomap/planetiler/releases/latest/download/planetiler.jar"
)
LOG = logging.getLogger(__name__)


def download_file(url: str, outpath: Path) -> None:
    """Download a file if updated"""
    LOG.info("Checking URL %s vs file %s", url, outpath)
    try:
        mtime = datetime.datetime.fromtimestamp(
            outpath.stat().st_mtime, tz=datetime.timezone.utc
        )
        modified = mtime.strftime("%a, %d %b %Y %H:%M:%S GMT")
        req = Request(url, headers={"if-modified-since": modified})
    except FileNotFoundError:
        modified = "forever"
        req = Request(url)
    try:
        with urlopen(req) as r:
            LOG.info("Downloading URL %s to %s ...", url, outpath)
            with open(outpath, "wb") as outfh:
                shutil.copyfileobj(r, outfh)
    except HTTPError as e:
        if e.code == 304:
            LOG.info("URL %s not modified since %s", url, modified)
        else:
            LOG.error("Failed to download %s: %s", url, e)


def run_planetiler(download_dir: Path, osm: Path, tiles: Path, force: bool = False) -> None:
    """Run Planetiler to make some tiles."""
    # Surely there is a function for this somewhere in the stdlib?
    osmsize = osm.stat().st_size
    gigs = (osmsize + 999_999_999) // 1_000_000_000
    ptpath = download_dir / "planetiler.jar"
    cachedir = download_dir / "data" / "sources"
    with tempfile.TemporaryDirectory(prefix="microtiler_") as tempdir:
        ptargs = [
            "java",
            f"-Xmx{gigs}g",
            "-jar",
            str(ptpath),
            f"--download-dir={cachedir}",
            f"--tile-weights={cachedir}/tile_weights.tsv.gz",
            f"--tmpdir={tempdir}",
            "--download",
            "--fetch-wikidata",
            f"--osm-path={osm}",
            f"--output={tiles}/",
        ]
        if force:
            ptargs.append("--force")
        subprocess.run(ptargs, check=True)


def convert_metadata(tiledir: Path, base_url: str = "http://localhost:8000") -> dict:
    """Convert Planetiler metadata to mostly valid TileJSON 3.0.0."""
    metadata = json.loads(
        Path(tiledir / "metadata.json").read_text(encoding="utf-8")
    )
    if "vector_layers" not in metadata and "json" in metadata:
        # WTF, Planetiler
        data = json.loads(metadata["json"])
        metadata.update(data)
    converted_bounds = [float(x.strip()) for x in metadata["bounds"].split(",")]
    converted_center = [float(x.strip()) for x in metadata["center"].split(",")]
    tilejson = {
        "tilejson": "3.0.0",
        "tiles": [
            f"{base_url}/{{z}}/{{x}}/{{y}}.pbf",
        ],
        "vector_layers": metadata["vector_layers"],
        "attribution": metadata["attribution"],
        "bounds": converted_bounds,
        "center": converted_center,
        "minzoom": int(metadata["minzoom"]),
        "maxzoom": int(metadata["maxzoom"]),
        "attribution": """<a href="https://www.openstreetmap.org/copyright" target="_blank">&copy; OpenStreetMap contributors</a>""",
    }
    with open(Path(tiledir / "tiles.json"), "w",encoding="utf-8") as outfh:
        json.dump(tilejson, outfh, ensure_ascii=False, indent=2)
    return tilejson


def add_style(tiledir: Path, tilejson: dict, base_url: str = "http://localhost:8000") -> dict:
    """Add a basic style for serving tiles locally."""
    long, lat, zoom = tilejson["center"]
    with open(DATADIR / "index.html", encoding="utf-8") as infh:
        with open(tiledir / "index.html", "w", encoding="utf-8") as outfh:
            # Yes, we could use a real template thingy
            html = infh.read()
            html = html.replace("@BASE@", base_url)
            html = html.replace("@CENTER@", f"[{long}, {lat}]")
            html = html.replace("@ZOOM@", str(zoom))
            outfh.write(html)
            
    with open(DATADIR / "style.json", encoding="utf-8") as infh:
        with open(tiledir / "style.json", "w", encoding="utf-8") as outfh:
            outfh.write(infh.read().replace("@BASE@", base_url))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "-d",
        "--download-dir",
        default=MTDIR,
        type=Path,
        help="Directory in which to store downloaded Planetiler files",
    )
    parser.add_argument(
        "-p", "--planetiler-url", default=PTURL, help="URL for Planetiler jar file"
    )
    parser.add_argument("-f", "--force", action="store_true")
    parser.add_argument(
        "-b",
        "--base-url",
        default="http://localhost:8000",
        help="Base URL from which tiles are to be served",
    )
    parser.add_argument(
        "-l",
        "--local",
        action="store_true",
        help="Use a file:/// url to configure tiles for local use",
    )
    parser.add_argument("osm", help="OSM file to convert to tiles", type=Path)
    parser.add_argument("tiles", help="Output directory for tiles", type=Path)
    args = parser.parse_args()
    if args.local:
        args.base_url = f"file://{args.tiles.absolute()}"
    logging.basicConfig(level=logging.INFO)
    (args.download_dir / "data" / "sources").mkdir(exist_ok=True, parents=True)
    ptpath = args.download_dir / "planetiler.jar"
    download_file(args.planetiler_url, ptpath)
    run_planetiler(args.download_dir, args.osm, args.tiles, args.force)
    tilejson = convert_metadata(args.tiles, args.base_url)
    add_style(args.tiles, tilejson, args.base_url)
    print(f"Access tiles via {args.base_url}/style.json")


if __name__ == "__main__":
    main()

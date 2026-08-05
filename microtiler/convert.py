"""
Convert OSM to tiles using Planetiler.
"""

import argparse
import datetime
import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.error import HTTPError

# TODO: ~/Library/whatever on MacOS and %BORK%/%BORK%/%BORK% on Windows
SHARE = Path(os.environ["HOME"]) / ".local" / "share"
MTDIR = SHARE / "microtiler"
PTURL = "https://github.com/onthegomap/planetiler/releases/latest/download/planetiler.jar"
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


def run_planetiler(download_dir: Path, osm: Path, tiles: Path) -> None:
    """Run Planetiler to make some tiles."""
    # Surely there is a function for this somewhere in the stdlib?
    osmsize = osm.stat().st_size
    gigs = (osmsize + 999_999_999) // 1_000_000_000
    ptpath = download_dir / "planetiler.jar"
    cachedir = download_dir / "data" / "sources"
    with tempfile.TemporaryDirectory(prefix="microtiler_") as tempdir:
        ptargs = ["java", f"-Xmx{gigs}g", "-jar", str(ptpath),
                  f"--download-dir={cachedir}",
                  f"--tile-weights={cachedir}/tile_weights.tsv.gz",
                  f"--tmpdir={tempdir}",
                  "--download", "--fetch-wikidata",
                  f"--osm-path={osm}", f"--output={tiles}/"]
        subprocess.run(ptargs, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('-d', '--download-dir',
                        default=MTDIR, type=Path,
                        help="Directory in which to store downloaded Planetiler files")
    parser.add_argument("-p", "--planetiler-url",
                        default=PTURL,
                        help="URL for Planetiler jar file")
    parser.add_argument("osm", help="OSM file to convert to tiles", type=Path)
    parser.add_argument("tiles", help="Output directory for tiles", type=Path)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    (args.download_dir / "data" / "sources").mkdir(exist_ok=True, parents=True)
    ptpath = args.download_dir / "planetiler.jar"
    download_file(args.planetiler_url, ptpath)
    run_planetiler(args.download_dir, args.osm, args.tiles)


if __name__ == '__main__':
    main()

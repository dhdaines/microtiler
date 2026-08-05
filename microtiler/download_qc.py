"""
Obtenir des fichiers OSM pour des municipalités (et autres unités
administratives) du Québec.

"""

import argparse
import logging
import os
import json
import re
import shutil
import time
from urllib.request import urlopen
from urllib.error import HTTPError
from pathlib import Path
from unicodedata import normalize

ME = Path(__file__)
LOG = logging.getLogger(ME.stem)
DATADIR = ME.parent / "data"
# TODO: Télécharger au besoin (pas besoin)
LAYERS = [
    {
        "id": 0,
        "name": "Région administrative",
        "fields": [
            "RES_CO_REG",
            "RES_DE_IND",
            "RES_NM_REG",
            "RES_CO_VER",
            "RES_VA_SUP",
            "OBJECTID",
            "SHAPE",
            "RES_VA_PER",
        ],
    },
    {
        "id": 1,
        "name": "Municipalité régionale de comté",
        "fields": [
            "MRS_CO_MRC",
            "MRS_NO_IND",
            "MRS_DE_IND",
            "MRS_NM_MRC",
            "MRS_CO_REG",
            "MRS_NM_REG",
            "MRS_CO_VER",
            "MRS_VA_SUP",
            "OBJECTID",
            "SHAPE",
            "MRS_VA_PER",
        ],
    },
    {
        "id": 2,
        "name": "Municipalité",
        "fields": [
            "MUS_CO_GEO",
            "MUS_DE_IND",
            "MUS_CO_DES",
            "MUS_NM_MUN",
            "MUS_CO_MRC",
            "MUS_NM_MRC",
            "MUS_CO_REG",
            "MUS_NM_REG",
            "MUS_NM_AGG",
            "MUS_NM_COM",
            "MUS_CO_VER",
            "MUS_VA_SUP",
            "SITE_WEB",
            "COURRIEL",
            "OBJECTID",
            "SHAPE",
            "MUS_NM_NMC",
            "MUS_CO_COM",
            "MUS_VA_PER",
            "TELEPHONE",
        ],
    },
    {
        "id": 3,
        "name": "Arrondissement",
        "fields": [
            "ARS_CO_ARR",
            "ARS_DE_IND",
            "ARS_NM_ARR",
            "ARS_NM_MUN",
            "ARS_CO_VER",
            "ARS_VA_SUP",
            "COURRIEL",
            "OBJECTID",
            "SHAPE",
            "ARS_VA_PER",
            "TELEPHONE",
        ],
    },
    {
        "id": 4,
        "name": "Communauté métropolitaine",
        "fields": [
            "CMS_DE_IND",
            "CMS_NM_COM",
            "CMS_CO_VER",
            "CMS_VA_SUP",
            "OBJECTID",
            "SHAPE",
            "CMS_VA_PER",
        ],
    },
    {
        "id": 5,
        "name": "Agglomération",
        "fields": [
            "AGS_CO_AGG",
            "AGS_DE_IND",
            "AGS_NM_AGG",
            "AGS_CO_REG",
            "AGS_CO_VER",
            "AGS_VA_SUP",
            "OBJECTID",
            "SHAPE",
            "AGS_VA_PER",
        ],
    },
]
LAYERMAP = {layer["name"]: layer["id"] for layer in LAYERS}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "-m",
        "--muni",
        help="Ajouter une municipalité aux unités à télécharger",
        nargs="*",
        default=[],
    )
    parser.add_argument(
        "-r",
        "--mrc",
        help="Ajouter une MRC aux unités à télécharger",
        nargs="*",
        default=[],
    )
    parser.add_argument(
        "-c",
        "--cmm",
        help="Ajouter une CMM aux unités à télécharger",
        nargs="*",
        default=[],
    )
    parser.add_argument(
        "-o", "--osm", help="Fichier dans lequel sauvegarder le OSM", type=Path
    )
    parser.add_argument(
        "-g", "--geojson", help="Fichier dans lequel sauvegarder le GeoJSON", type=Path
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    if not args.muni and not args.mrc and not args.cmm:
        parser.error("Au moins une municipalité, MRC, ou CMM doit être spécifiée")
    if not args.osm and not args.geojson:
        parser.error("Au moins une de --osm ou --geojson doit être spécifiée")
    urls = collect_endpoints(munis=args.muni, mrcs=args.mrc, cmms=args.cmm)
    if not urls:
        parser.error("Aucune municipalité a été reconnue dans les arguments")
    geometries = collect_geometries(urls)
    features = collect_polygons(geometries)
    if args.geojson:
        LOG.info("Écriture de GeoJSON à %s", args.geojson)
        features["features"][0]["properties"] = {
            "muni": args.muni,
            "mrc": args.mrc,
            "cmm": args.cmm,
        }
        with open(args.geojson, "w", encoding="utf-8") as fh:
            json.dump(features, fh, indent=2, ensure_ascii=False)
    if args.osm:
        jobid = submit_slice_job(features)
        download_osm(jobid, args.osm)


def download_osm(jobid: str, osmpath: Path, timeout: int = 600) -> None:
    """Attendre puis télécharger le fichier OSM."""
    time.sleep(0.1)
    while timeout > 0:
        url = f"https://slice.openstreetmap.us/api/{jobid}"
        LOG.info("Vérification d'état de traitement: %s", url)
        try:
            with urlopen(url) as r:
                data = r.read()
                if data:
                    result = json.loads(data)
                    if result["Complete"]:
                        break
        except HTTPError as e:
            if e.status != 404:
                raise RuntimeError(f"Échec de SliceOSM") from e
        time.sleep(2)
        timeout -= 2
    else:
        raise RuntimeError("Délai expiré pour requête SliceOSM")
    url = f"https://slice.openstreetmap.us/files/{jobid}.osm.pbf"
    LOG.info("Téléchargement de %s", url)
    with urlopen(url) as r:
        with open(osmpath, "wb") as outfh:
            shutil.copyfileobj(r, outfh)


def submit_slice_job(features: dict) -> str:
    """Partir un SliceOSM"""
    data = {"RegionType": "geojson", "RegionData": features["features"][0]["geometry"]}
    with urlopen(
        "https://slice.openstreetmap.us/api/", data=json.dumps(data).encode("utf-8")
    ) as r:
        if r.status != 201:
            raise RuntimeError(f"Échec de SliceOSM: %r", r.status)
        jobid = r.read().decode("utf-8")
        LOG.info("Lancement de tâche SliceOSM ID %s", jobid)
        return jobid


def collect_polygons(geometries: list[dict]) -> dict:
    """Collecter tout dans une seule géometrie pour envoyer à SliceOSM."""
    polygons = []
    for geo in geometries:
        if geo["type"] == "Polygon":
            polygons.append(geo["coordinates"])
        elif geo["type"] == "MultiPolygon":
            polygons.extend(geo["coordinates"])
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {
                    "type": "MultiPolygon",
                    "coordinates": polygons,
                },
            }
        ],
    }


def collect_geometries(urls: list[str]) -> list[dict]:
    """Télécharger les FeatureCollection pour les identificateurs trouvés."""
    geos = []
    for url in urls:
        LOG.info("Téléchargement du GeoJSON de %s", url)
        with urlopen(url) as r:
            if r.status != 200:
                raise RuntimeError(f"Échec de téléchargement du GeoJSON")
            coll = json.loads(r.read())
            for feature in coll["features"]:
                geos.append(feature["geometry"])
    return geos


def collect_endpoints(munis: list[str], mrcs: list[str], cmms: list[str]) -> list[str]:
    """Collecter les URLs de requête pour le serveur ArcGIS du MERN."""
    urls = []
    # TODO: Télécharger au besoin
    urls.extend(
        collect_from(LAYERMAP["Municipalité"], munis, "MUS_CO_GEO", "MUS_NM_MUN")
    )
    urls.extend(
        collect_from(
            LAYERMAP["Municipalité régionale de comté"],
            mrcs,
            "MRS_CO_MRC",
            "MRS_NM_MRC",
        )
    )
    urls.extend(collect_from(LAYERMAP["Communauté métropolitaine"], cmms, "CMS_NM_COM"))
    return urls


def lossy_folding(accented: str) -> str:
    """Very lossy accent folding, but we don't care"""
    norm = normalize("NFKD", accented)
    return re.sub(r"\W", "", norm).lower()


def collect_from(idx: int, names: list[str], *fields: str) -> list[str]:
    """Collecter les URLs de requête pour un endpoint spécifique."""
    if not names:
        return []
    # Télécharger la liste d'entités de cette couche (qui change
    # souvent...).  Si la fonctionnalité SQL du serveur du MERN
    # fonctionnait comme du monde on n'aurait pas à faire ceci.
    coll = get_layer_collection(idx)
    fnames = [lossy_folding(n) for n in names]
    objids = set()
    for f in coll["features"]:
        objid = f["properties"]["OBJECTID"]
        for field in fields:
            val = f["properties"][field]
            fval = lossy_folding(val)
            for n, fn in zip(names, fnames):
                if fn in fval:
                    LOG.info(
                        "Correspondance de %s à %s=%s (OBJECTID=%d)",
                        n,
                        field,
                        val,
                        objid,
                    )
                    objids.add(objid)
    if objids:
        objidstr = ",".join(str(x) for x in objids)
        # NOTE: Just assuming this is all WGS-84 since it's GeoJSON
        # NOTE2: outFields is necessary to get CMM data because of misconfiguration
        return [
            f"https://servicescarto.mern.gouv.qc.ca/pes/rest/services/Territoire/SDA_WMS/MapServer/{idx}/query?objectIds={objidstr}&f=geojson&outFields=OBJECTID"
        ]
    return []


def get_layer_collection(idx: int) -> dict:
    """Télécharger les metadonnées d'une couche du serveur MERN."""
    url = f"https://servicescarto.mern.gouv.qc.ca/pes/rest/services/Territoire/SDA_WMS/MapServer/{idx}/query?outFields=*&returnGeometry=false&f=geojson"
    LOG.info("Téléchargement des metadonnées GeoJSON de %s", url)
    with urlopen(url) as r:
        return json.loads(r.read())


if __name__ == "__main__":
    main()

# Microtiler: the world's smallest tile server

So small, that it is not actually a tile server, but a set of
instructions and scripts (soon to be a tiny CLI tool) for making
vector tiles that you can serve as static content in a geospatial
application that covers a small defined territory.

For example, [ZONALDA](https://zonalda.ecolingui.ca) is intended
to provide zoning information for a single municipality.  So you don't
even need a lot of tiles, and it makes sense to just serve them
statically like [OpenFreeMap](https://openfreemap.org/quick_start/)
does, except directly from your application/reverse proxy/whatever.

Why not just self-host OpenFreeMap?  Well, that's super cool if you
need tiles for large and/or arbitrary regions of the planet...

...which we've already established that you don't (otherwise, why are you
here?)

## Je suis impatient et francophone unilingue!

Pour télécharger et convertir les tuiles vectorielles pour la MRC des
Laurentides, et les visualiser dans votre navigateur:

    python microtiler/download_qc.py --mrc Laurentides -o mrc-lau.osm.pbf
    python microtiler/convert.py mrc-lau.osm.pbf mrc-lau-tiles
    python microtiler/serve.py mrc-lau-tiles > serve.log 2>&1 &
    open http://localhost:8000/

Pour les utiliser directement dans QGIS, nul besoin de partir un
serveur, simplement ajouter l'argument `--local`:

    python microtiler/download_qc.py --mrc Laurentides -o mrc-lau.osm.pbf
    python microtiler/convert.py --local mrc-lau.osm.pbf mrc-lau-tiles

Ceci vous retournera un URL du genre
`file:///home/user/tiles/mrc-lau-tiles/style.json` que vous pourrez
utiliser pour créer une connection de tuiles vectorielles, par exemple:

![QGIS Connection Vectorielle](./docs/qgis.png)

## Eating the world, one tile at a time

Say you want to serve tiles for the town of Sainte-Adèle ... and only
the town of Sainte-Adèle.  You can create these tiles from the
associated OpenStreetMap data, which you can easily get with [OSM by
the Slice](https://slice.openstreetmap.us/#11.24/45.9564/-74.1461),
either manually by drawing a rectangle or polygon around the town on
the map, or more precisely by obtaining the actual city limits from
[Données
Québec](https://www.donneesquebec.ca/recherche/dataset/decoupages-administratifs).
For your convenience, there's now [a
script](./microtiler/download_qc.py) here which will just do this for
you:

    python microtiler/download_qc.py --muni Sainte-Adèle -o data.osm.pbf

You can also get multiple municipalities:

    python microtiler/download_qc.py --muni Sainte-Adèle Prévost -o data.osm.pbf

Or MRCs:

    python microtiler/download_qc.py --mrc "Pays-d'en-Haut" "Rivière-du-Nord" -o data.osm.pbf

Or CMMs:

    python microtiler/download_qc.py --cmm Montréal -o data.osm.pbf

Or any combination of the above.  You can either specify them by name
(this is a partial case-insensitive string match, so if you pass
`--muni sainte-agathe` you will get both Sainte-Agathe-des-Monts and
Sainte-Agathe-de-Lotbinière).  It also does accent folding so you
could type "Prévost" or "Prevost".

You could also output a GeoJSON file with the `MultiPolygon` geometry
used in the download using the `-g` option.

## Layin' Tile

Now that you have some data, it's time to make some tiles!  Microtiler
uses [Planetiler](https://github.com/onthegomap/planetiler) to do this
as it's relatively fast and self-contained.  You just need... Java
(vade retro), so go ahead and install that:

    sudo apt install default-jre-headless
    
And then use this helpful script to automate everything for you (or you
can read below to find out what it does):

    python microtiler/convert.py data.osm.pbf tiles

This will make a directory of tiles, in `tiles`.  You can now also
view these tiles by serving them to yourself:

    python microtiler/serve.py tiles

And navigating to http://localhost:8000/

If you wish to edit a style with
[Maputnik](https://maplibre.org/maputnik/) using this as your data
source, you will need to add the `--origin` argument to allow it to
see your tiles:

    python microtiler/serve.py --origin https://maplibre.org tiles

## Deployment with nginx

The server script does a little bit of fancy stuff so that MapLibre GL
(which is annoyingly picky about its inputs and terrible at error
reporting) understands the tiles we serve it.  You can reproduce this
when using `nginx` as either a static server or reverse proxy:

    location ~ \.pbf$ {
             add_header Content-Type application/x-protobuf;
             add_header Content-Encoding gzip;
    }

However, if your actual application or map isn't at the same origin
(for example, you are serving maps from https://tiles.mydomain.org for
a map at https://awesome-map.com ), you will evidently need to add the
oft-misuderstood [CORS
headers](https://enable-cors.org/server_nginx.html), as we did above
with the `--origin` argument, for example:

    location / {
        add_header 'Access-Control-Allow-Origin' 'https://awesome-map.com' always;
    }

## Stylin' Tiles

While what this serves is called "tiles", unlike raster tiles, you
can't actually just look at them with an image viewer.  In fact, they
are utterly useless without a "style" which tells your mapping
application how to render them.

This uses a very basic style.  In the near future there will be some
instructions for making or using a better one.

# Various gory details

If you want to know how this works, or how to do it manually, ~ask
Mike from Rona~ read on!

Since downloading the entire Shapefile and digging around with QGIS is
a bit slow, if you know the "Code Géographique" for the city (hint:
it's 77022, but you can also find it by, well, digging around on [the
government's interactive
map](https://vgo.portailcartographique.gouv.qc.ca/mobile.aspx?gpz_point=-7508244.338760762,7234244.813232729&echelle=17471321&epsg=3857&gpz_nomMap=-%20Municipalit%C3%A9)
among other things), you can simply download its GeoJSON from the REST
API of the government's WMS server:

    curl -o 77022.geojson 'https://servicescarto.mern.gouv.qc.ca/pes/rest/services/Territoire/SDA_WMS/MapServer/2/query?text=77022&f=geojson'

Now let's munge this a bit to fit what the SliceOSM API expects, which
is a single polygon feature [floating in perfume, served in a man's
hat](https://www.youtube.com/watch?v=5FST5OvlbFc):

    jq '.features[0].geometry | {RegionType: "geojson", RegionData: .}' \
        77022.geojson | curl -X POST https://slice.openstreetmap.us/api/ --json @- \
        > 77022.jobid

Check its status to make sure it's complete (it should be!):

    curl https://slice.openstreetmap.us/api/$(cat 77022.jobid)

Now get the resulting `.osm.pbf` file:

    curl https://slice.openstreetmap.us/files/$(cat 77022.jobid).osm.pbf -o 77022.osm.pbf

### DIY tiles, part 2

To make tiles manually, download the latest release of Planetiler:

    wget https://github.com/onthegomap/planetiler/releases/latest/download/planetiler.jar

Now you can just make some tiles with it:

    java -Xmx1g -jar planetiler.jar --osm-path=77022.osm.pbf --output=77022/ --fetch-wikidata

The first time you run this it will download some fairly large files
(a bit less than a gigabyte) from some fairly slow servers, and put
them in `data/sources`.  Now that `microtiler` has a real tool for
nthis, it will try to put these in
`$HOME/.local/share/microtiler/data/sources` for you, but if you run
Planetiler manually, make sure to hold onto these files
(`lake_centerline.shp.zip`, `natural_earth_vector.sqlite.zip`, and
`water-polygons-split-3857.zip`) to avoid excessive network traffic.

The command above will creates the tile in the directory `77022`,
organized in a hierarchy of folders with the path `z/x/y.pbf`, where
`z` is the zoom level and `x/y` is the tile index in some derivative
of EPSG:3857 coordinates.  There is also a `metadata.json` file here.

You can also create them in MBTiles format by passing
`--output=77022.mbtiles` instead, which is actually a SQLite database
containing key/value and JSON metadata, some binary blobs (which are
actually gzip-compressed tiles in some mysterious protobuf format),
and a table mapping these binary blobs to `z,x,y` coordinates.  Or, in
PMTiles format (yes, with `--output=77022.pmtiles`), which is itself a
mysterious protobuf format, that you can subsequently view them with
the [PMTiles viewer](https://pmtiles.io/#map=12.8/45.93975/-74.11365).

## Vous êtes servis!

In an actual "planet" dump, a large number of these tiles are in the
middle of the ocean (where [Bobby doesn't know
anyone](https://youtu.be/D2Ka2nkIi2I?si=VGvAL0H7aLSxgKNT&t=112))
rather than, say, Toronto (where [he
does](https://youtu.be/D2Ka2nkIi2I?si=r5FXJbbFtNPpp10Z&t=142)) and are
therefore identical.  So the clever thing that [OpenFreeMap
does](https://github.com/hyperknot/openfreemap/blob/main/modules/tile_gen/scripts/extract_mbtiles.py)
is to:

1. Dump out all of the unique tiles
2. Hard-link them to the path `z/x/y.pbf` (which is the URL that a
   tileserver would serve them from)
3. Remove the unique tiles, leaving only the hard links

In combination with a filesystem optimized for accessing huge numbers
of small files, this makes serving these tiles extremely efficient.

Sainte-Adèle isn't in the middle of the ocean, and we don't care about
extreme efficiency.  So we won't even bother with OpenFreeMap's tools,
as cool as they are, and simply use the tiles and metadata that
Planetiler gives us.

And... we can just serve them with a static webserver, right?  Like
[`http.server`](https://docs.python.org/3/library/http.server.html) or
[`vite`](https://vite.dev) or whatever, right?  Well, almost...

## Give your JSON a massage

Unfortunately MBTiles metadata is not quite the same thing as
[TileJSON metadata](https://github.com/mapbox/tilejson-spec), and it's
this latter one that we need to be able to serve up to your
application for it to find your tiles.  This is pretty easy to do, and
while OpenFreeMap has [a
script](https://github.com/hyperknot/openfreemap/blob/main/modules/http_host/scripts/metadata_to_tilejson.py)
to do this, it ... doesn't work with the `metadata.json` that
Planetiler gives us.

In addition to converting the metadata, you also need to add a base
URL for the tile data, which for no apparent reason [must be
absolute](https://github.com/mapbox/tilejson-spec/tree/master/3.0.0#32-tiles).
You should also add an attribution, which again, for no apparent
reason, is [just raw
HTML](https://github.com/mapbox/tilejson-spec/tree/master/3.0.0#34-attribution)
with all the security issues that implies.

Here's [a script](./microtiler/convert_metadata.py) that can do that
for you (but you an also just use convert.py):

    python microtiler/convert_metadata.py --base-url http://localhost:8000 \
        77022/metadata.json 77022/tiles.json

Now you can serve tiles!  Almost!  For understandable reasons, the
tile files themselves are gzip-compressed, but client libraries like
[MapLibre GL](https://maplibre.org/projects/gl-js/) expect them
uncompressed.  While we could just decompress them in-place, this will
waste a bunch of disk space, and maybe bandwidth too, if our webserver
isn't configured to compress them.

The simplest and most efficient way around this is to simply send a
`Content-Encoding: gzip` header when serving the files, which we can
do with `http.server` by defining a custom request handler:

```python
class MyRequestHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        """Override end_headers to add Content-Encoding"""
        if ".pbf" in self.path:
            self.send_header("Content-Encoding", "gzip")
        super().end_headers()
```

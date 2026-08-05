wget -O microtiler/data/sda-layers.json 'https://servicescarto.mern.gouv.qc.ca/pes/rest/services/Territoire/SDA_WMS/MapServer/layers?f=pjson'
for idx in $(seq 0 5); do esri2geojson --no-geometry https://servicescarto.mern.gouv.qc.ca/pes/rest/services/Territoire/SDA_WMS/MapServer/$idx microtiler/data/layer-$idx.geojson; done

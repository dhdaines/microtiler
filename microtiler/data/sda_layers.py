"""Extraire la liste de couches et leurs URLs."""

from pathlib import Path
import json

DATADIR = Path(__file__).parent

def main():
    # TODO: Could also get it from the official URL
    with open(DATADIR / "sda-layers.json") as infh:
        layers = json.load(infh)
    reduced_layers = []
    for layer in layers["layers"]:
        reduced_layers.append({"id": layer["id"],
                               "name": layer["name"],
                               "fields": [field["name"] for field in layer["fields"]]})
    print(json.dumps(reduced_layers, indent=2, ensure_ascii=False))
    
if __name__ == '__main__':
    main()

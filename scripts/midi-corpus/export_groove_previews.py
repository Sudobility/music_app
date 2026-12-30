"""Export the shared editor audition metadata from the API catalogs."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("api_generation", type=Path)
args = parser.parse_args()
genres = defaultdict(list)
for name in ("corpus-grooves.json", "filename-grooves.json", "style-cells.json"):
    data = json.loads((args.api_generation / name).read_text())
    for style, values in data["genres"].items():
        for value in values:
            preview = {key: value[key] for key in ("name", "category", "anchors", "optional")}
            # A cell's audition sounds the instruments measured among the kits that use them.
            for role, layer in value.get("layers", {}).items():
                preview["anchors"] = preview["anchors"] | {
                    role: sorted({*preview["anchors"].get(role, ()), *layer["core"]})}
            genres[style].append(preview | {"meter": value.get("meter", "4/4")})
# Include the meter-specific recipes maintained by corpus-grooves.ts.
specialties = json.loads((args.api_generation / "extended-catalog.json").read_text())["specialties"]
for style, values in specialties.items():
    if "waltz" in values:
        genres[style].append(dict(
            name="Measured jazz waltz pulse" if style == "jazzWaltz" else "Measured waltz pulse",
            category="waltz", meter="3/4", anchors={"pulse": [0], "cymbal": [480, 960]},
            optional={"kick": [0], "ride": [320, 800, 1280]},
        ))
    if "compound" in values:
        genres[style].append(dict(
            name=f"Measured {style} six-eight pulse", category="compound", meter="6/8",
            anchors={"kick": [0], "secondPulse": [720]}, optional={"hat": [240, 480, 960, 1200]},
        ))
print(json.dumps(dict(sorted(genres.items())), separators=(",", ":")))

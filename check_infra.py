"""Offline schema checks using an inert, unpublished image reference."""

import json
from pathlib import Path

import kubernetes_validate
import yaml

for file in Path("infra").glob("*.yaml"):
    doc = yaml.safe_load(
        file.read_text().replace("${jsonencode(image)}", '"example.invalid/orbit:test"')
    )
    kubernetes_validate.validate(doc, "1.32.0", strict=True)
    print(file, "OK")
for path in [Path("compose.yaml"), *Path("ops").rglob("*.y*ml")]:
    yaml.safe_load(path.read_text())
assert len(json.loads(Path("ops/boards/orbit.json").read_text())["panels"]) == 4

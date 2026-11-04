"""Write the API contract to docs/openapi.json. Run from backend/."""

import json
from pathlib import Path

from app.main import app

path = Path(__file__).resolve().parents[2] / "docs" / "openapi.json"
with path.open("w", encoding="utf-8", newline="\n") as file:
    json.dump(app.openapi(), file, indent=2)
    file.write("\n")
print(f"Wrote {path}")

import runpy
from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_schema_document_matches_the_code():
    made = runpy.run_path(str(ROOT / "scripts/schema.py"))["text"]()
    assert (ROOT / "docs/SCHEMA.md").read_text(encoding="utf-8") == made, "Jalankan: python scripts/schema.py"

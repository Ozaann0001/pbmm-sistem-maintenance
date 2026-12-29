import pytest
from sqlalchemy import select

from pbmm.core import units
from pbmm.core.db import Unit


def test_import_units(s, tmp_path):
    f = tmp_path / "u.csv"
    f.write_text("unit,location\nDZ 95,Area B\nWL082,Area D\n")
    assert units.import_csv(s, f) == 2
    s.flush()
    assert s.get(Unit, "WL-82").location == "Area D" and s.get(Unit, "DZ-95").kind == "Bulldozer"
    assert len(s.scalars(select(Unit)).all()) == 4
    f.write_text("unit,location\nabc,Area B\n")
    with pytest.raises(ValueError, match="baris 2"):
        units.import_csv(s, f)

"""Perintah CLI maintenance."""

import json
from datetime import date
from pathlib import Path

from ..core import db


def _show(x) -> None:
    print(json.dumps(x, indent=2, ensure_ascii=False, default=str))


def _import(a) -> int:
    from . import importers as im

    with db.session() as s:
        r = {
            "import-draft-ps": lambda: im.draft_ps(s, a.file, a.year),
            "import-app": lambda: im.purchase_plan(s, a.file, a.year),
            "import-budget": lambda: im.budget_2024(s, a.file),
            "import": lambda: im.table(s, a.kind, a.file),
        }[a.cmd]()
    _show({"tersimpan": r.saved, "ditolak": r.rejected})
    return 1 if r.rejected else 0


def _train(a) -> None:
    from . import breakdown_model as m

    with db.session() as s:
        _show(m.train(m.synthetic() if a.synthetic else m.frames(s), a.out, "sintetis" if a.synthetic else "pbmm"))


def _rank(a) -> None:
    from . import breakdown_model as m

    with db.session() as s:
        _show(m.predict(s, a.model, date.today()))


def _cost_range(a) -> None:
    from . import cost_range

    with db.session() as s:
        _show(cost_range.forecast(s, a.year))


def _priority(_) -> None:
    from . import rbi

    with db.session() as s:
        _show(rbi.ranking(s))


def _atlas(a) -> None:
    from ..integrations import atlas

    with db.session() as s:
        _show(atlas.seed(s, atlas.connect(), a.pilot, a.licensed))


def add(sub) -> dict:
    for name, text in (("import-draft-ps", "Draft PS (xlsx)"), ("import-app", "Annual Purchase Plan (xlsx)")):
        c = sub.add_parser(name, help=text)
        c.add_argument("file", type=Path)
        c.add_argument("--year", type=int, required=True)
    c = sub.add_parser("import-budget", help="Budget Maintenance format 2024 (xlsx)")
    c.add_argument("file", type=Path)
    c = sub.add_parser("import", help="CSV atau Excel sesuai data/templates")
    c.add_argument("kind", choices=["hour_meter", "breakdown", "maintenance_order", "cost", "oil_sample"])
    c.add_argument("file", type=Path)
    c = sub.add_parser("train-breakdown", help="latih model breakdown")
    c.add_argument("--synthetic", action="store_true", help="uji alur dengan data buatan")
    c.add_argument("--out", type=Path, default=Path("models"))
    c = sub.add_parser("rank-units", help="urutan unit berdasarkan peluang breakdown")
    c.add_argument("--model", type=Path, default=Path("models/breakdown.joblib"))
    c = sub.add_parser("cost-range", help="cost range setahun dengan Monte Carlo")
    c.add_argument("--year", type=int, required=True)
    sub.add_parser("priority", help="urutan inspeksi menurut risiko (Bayesian)")
    c = sub.add_parser("seed-atlas", help="isi Atlas CMMS dengan unit PBMM")
    c.add_argument("--pilot", nargs="+", required=True, metavar="UNIT", help="kode unit pilot")
    c.add_argument("--licensed", action="store_true")
    imports = dict.fromkeys(("import-draft-ps", "import-app", "import-budget", "import"), _import)
    return imports | {"train-breakdown": _train, "rank-units": _rank, "cost-range": _cost_range, "priority": _priority, "seed-atlas": _atlas}

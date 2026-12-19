"""Rebuild the six frozen Barnard's Star tables from the public catalogs."""

import hashlib
from decimal import Decimal
from pathlib import Path
from urllib.request import urlopen

from .instrument import source_case as source

VIZIER = "https://vizier.idia.ac.za/viz-bin/asu-tsv?-source="
OPTICAL = VIZIER + "J/other/Nat/563.365/"
HPF = "https://content.cld.iop.org/journals/1538-3881/162/2/61/revision1/ajac0057t1_mrt.txt"
ESPRESSO = VIZIER + "J/A%2BA/690/A79/table5&-out.all&-out.max=9999"
CACHE = Path(".catalogs")


def fetch(name, url):
    path = CACHE / name
    if not path.exists():
        with urlopen(url, timeout=90) as response:
            path.write_bytes(response.read())
    return path.read_text().splitlines()


def tsv(name, url):
    for line in fetch(name, url):
        fields = [field.strip() for field in line.split("\t")]
        if not line.startswith("#") and len(fields) > 1 and fields[1][:1].isdigit():
            yield fields


def save(name, rows):
    header = "rv_mps,sigma_mps" if name.endswith("_rv.csv") else "index,sigma_index"
    rows.sort(key=lambda row: (Decimal(row[0]), row[1]))
    data = f"bjd,instrument,{header}\n" + "".join(",".join(row) + "\n" for row in rows)
    digest = hashlib.sha256(data.encode()).hexdigest()
    if not any(line.startswith(f"| `{name}` |") and digest in line
               for line in Path("barnard/DATA.md").read_text().splitlines()):
        raise ValueError(f"{name} differs from the frozen data ({digest}). Check {CACHE}.")
    (source.DATA / name).write_bytes(data.encode())


def prepare():
    CACHE.mkdir(exist_ok=True)
    source.DATA = CACHE / "data"
    source.DATA.mkdir(exist_ok=True)
    for table, name in zip(("gl699rv", "gl699ha", "gl699s"), source.OPTICAL):
        rows = tsv(table, OPTICAL + table + "&-out.max=9999")
        save(name, [(bjd, inst, value, error) for inst, bjd, value, error in rows])
    hpf = [line.split() for line in fetch("hpf", HPF) if line.startswith("2")]
    save(source.HPF, [(t, "HPF" + split.lower(), f"{float(v):.3f}", f"{float(e):.3f}")
                      for t, v, e, split in hpf])
    rows = list(tsv("table5", ESPRESSO))
    for name, i, precision in zip(source.ESPRESSO, (2, 4), (5, 6)):
        save(name, [(f"{Decimal(r[1])+2450000:.6f}", "ESPRESSO"+r[6][1:],
                     f"{float(r[i]):.{precision}f}", f"{float(r[i+1]):.6f}") for r in rows])


def opening(workspace):
    calendar = {}
    for name in (*source.OPTICAL, source.HPF, *source.ESPRESSO):
        if name in source.OPTICAL:
            (workspace / name).write_text(source.table(name, early=True))
        header, rows = source.read_table(name)
        calendar[name] = dict(columns=header, epochs=[r[:2] for r in rows if float(r[0]) >= source.CUTOFF])
    return calendar

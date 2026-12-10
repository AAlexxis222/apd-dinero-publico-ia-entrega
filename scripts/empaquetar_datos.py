"""Build the data packages that instalar.ps1 downloads from the GitHub release.

    python scripts/empaquetar_datos.py <out_dir>

Writes into <out_dir>:
  bdns_concesiones.zip                BDNS pages (datos/bdns), WITHOUT natural persons
  cordis-h2020projects-csv.zip        CORDIS snapshot as downloaded, except that organization.csv
  cordis-HORIZONprojects-csv.zip      drops Spanish participants whose VAT number is a personal NIF/NIE
  apd_dw.sql.gz                       mysqldump of the loaded warehouse (needs MySQL + .env)

Then publish them:  gh release upload <tag> <out_dir>/* --clobber

The raw pages on disk still hold 78 unmasked personal NIFs that slipped through the BDNS
API (the loader drops them). They are removed here too, so they never leave this machine.
"""
import csv
import gzip
import io
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from cargar_staging_bdns import PAGES, PERSONAL_NIF, ROOT, read_env

DATA = ROOT / "datos"
CORDIS_ZIPS = ("cordis-h2020projects-csv.zip", "cordis-HORIZONprojects-csv.zip")


def zip_bdns(out):
    dropped = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:   # pages are already gzip
        z.write(DATA / "bdns" / "conteos.json", "bdns/conteos.json")
        for marker in sorted(PAGES.glob("*/p*.json")):
            rel = marker.relative_to(DATA).as_posix()
            page = marker.with_suffix(".jsonl.gz")
            meta = json.loads(marker.read_text(encoding="utf-8"))
            if page.exists():
                with gzip.open(page, "rt", encoding="utf-8") as fh:
                    lines = fh.readlines()
                keep = [l for l in lines if not PERSONAL_NIF.match(json.loads(l).get("beneficiario") or "")]
                if len(keep) == len(lines):
                    z.write(page, rel[:-5] + ".jsonl.gz")
                else:
                    dropped += len(lines) - len(keep)
                    meta["guardadas"] = len(keep)
                    buf = io.BytesIO()
                    with gzip.open(buf, "wt", encoding="utf-8") as fh:
                        fh.writelines(keep)
                    z.writestr(rel[:-5] + ".jsonl.gz", buf.getvalue())
            z.writestr(rel, json.dumps(meta, ensure_ascii=False))
    print(f"{out.name}: {dropped} natural persons removed")


def zip_cordis(src, out):
    """Copy a CORDIS zip, removing natural persons (Spanish personal NIF/NIE as vatNumber)."""
    dropped = 0
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item)
            if item.filename == "organization.csv":
                text = data.decode("utf-8-sig")
                rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=";"))
                head, body = rows[0], rows[1:]
                vat, country = head.index("vatNumber"), head.index("country")
                keep = [r for r in body if not (r[country] == "ES" and PERSONAL_NIF.match(r[vat].removeprefix("ES")))]
                dropped = len(body) - len(keep)
                buf = io.StringIO(newline="")
                csv.writer(buf, delimiter=";", quoting=csv.QUOTE_ALL, lineterminator="\r\n" if "\r\n" in text[:5000] else "\n").writerows([head] + keep)
                data = buf.getvalue().encode("utf-8")
            zout.writestr(item, data)
    print(f"{out.name}: {dropped} natural persons removed")


def find_mysql_tool(name):
    hit = shutil.which(name) or next(iter(sorted(Path("C:/Program Files/MySQL").glob(
        f"MySQL Server */bin/{name}.exe"), reverse=True)), None)
    if not hit:
        sys.exit(f"{name} not found (install MySQL Server 8.4 or add its bin/ to PATH)")
    return str(hit)


def dump_dw(out):
    env = read_env()
    with tempfile.NamedTemporaryFile("w", suffix=".cnf", delete=False) as cnf:
        cnf.write(f"[client]\nhost={env['MYSQL_HOST']}\nport={env['MYSQL_PORT']}\n"
                  f"user={env['MYSQL_USER']}\npassword={env['MYSQL_PASSWORD']}\n")
    try:
        with gzip.open(out, "wb") as gz:
            p = subprocess.Popen([find_mysql_tool("mysqldump"), f"--defaults-extra-file={cnf.name}",
                                  "--single-transaction", "--no-tablespaces", "--set-gtid-purged=OFF",
                                  "--default-character-set=utf8mb4", "--databases", "apd_dw"],
                                 stdout=subprocess.PIPE)
            shutil.copyfileobj(p.stdout, gz)
        if p.wait():
            sys.exit("mysqldump failed")
    finally:
        Path(cnf.name).unlink()
    print(f"{out.name}: dumped")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    zip_bdns(out / "bdns_concesiones.zip")
    for name in CORDIS_ZIPS:
        zip_cordis(DATA / name, out / name)
    dump_dw(out / "apd_dw.sql.gz")


if __name__ == "__main__":
    main()

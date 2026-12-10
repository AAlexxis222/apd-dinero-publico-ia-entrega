#!/usr/bin/env python3
"""Download and inventory the project's raw data (BDNS + CORDIS).

    python descargar.py cordis              # CORDIS H2020 + Horizon Europe CSV zips
    python descargar.py bdns [--workers 6]  # BDNS concesiones 2022..yesterday, legal persons only
    python descargar.py inventario          # what is on disk -> datos/INVENTARIO.md
    python descargar.py selftest

Every step is memoized on disk: per-day totals in bdns/conteos.json and one
file per (day, page). A rerun skips whatever is already complete, so an
interrupted download resumes where it stopped and nothing is fetched twice.
See README.md next to this file for what the progress lines mean.
"""
import argparse
import csv
import datetime as dt
import gzip
import http.client
import json
import math
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections import deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, as_completed, wait
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "datos"
BDNS = DATA / "bdns"
COUNTS = BDNS / "conteos.json"
PAGES = BDNS / "concesiones"
LOG = BDNS / "descarga.log"
API = "https://www.infosubvenciones.es/bdnstrans/api/concesiones/busqueda"
PAGE = 10_000  # API maximum page size (tested 2026-10-02)
ATTEMPTS = 8  # backoff 5..300 s: a page is given up after ~15 min of failures
FIRST_DAY = dt.date(2022, 1, 1)  # BDNS withdraws concessions after 4 years: nothing earlier
CORDIS = {
    "h2020": "https://cordis.europa.eu/data/cordis-h2020projects-csv.zip",
    "horizon": "https://cordis.europa.eu/data/cordis-HORIZONprojects-csv.zip",
}

_log_lock = threading.Lock()


def log(msg):
    """Print to the terminal and append to datos/bdns/descarga.log."""
    line = f"[{dt.datetime.now():%d/%m %H:%M:%S}] {msg}"
    with _log_lock:
        print(line, flush=True)
        BDNS.mkdir(parents=True, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")


def num(x):
    return f"{x:,}".replace(",", ".")


def millions(x):
    return f"{x / 1e6:.2f}".replace(".", ",") + " M"


def duration(seconds):
    m = int(seconds // 60)
    return f"{m // 60} h {m % 60:02d} min" if m >= 60 else f"{m} min"


def atomic_write(path, text):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


# --- HTTP with a shared cooldown ---------------------------------------------
# ponytail: one global cooldown instead of a per-worker AIMD limiter. When the
# API pushes back (429, ERR_MANTENIMIENTO_BBDD, 5xx) every worker pauses together.
_lock = threading.Lock()
_cool_until = 0.0
STATS = {"bytes": 0, "retries": 0}


def _cooldown(seconds):
    global _cool_until
    with _lock:
        _cool_until = max(_cool_until, time.monotonic() + seconds)


def _explain(e):
    """Human-readable reason for a failed request."""
    if isinstance(e, urllib.error.HTTPError):
        return "el servidor pide ir más despacio (HTTP 429)" if e.code == 429 else f"error del servidor (HTTP {e.code})"
    if isinstance(e, ConnectionResetError):
        return "el servidor cortó la conexión"
    if isinstance(e, TimeoutError):
        return "sin respuesta en 180 s (conexión lenta o caída)"
    if isinstance(e, urllib.error.URLError):
        return f"no hay conexión con el servidor ({e.reason})"
    return repr(e)[:150]


def fetch(day, page, size):
    s = day.strftime("%d/%m/%Y")
    url = API + "?" + urllib.parse.urlencode(
        {"page": page, "pageSize": size, "fechaDesde": s, "fechaHasta": s})
    for i in range(ATTEMPTS):
        pause = _cool_until - time.monotonic()
        if pause > 0:
            time.sleep(pause)
        try:
            chunks = []
            with urllib.request.urlopen(url, timeout=180) as r:
                while chunk := r.read(1 << 16):  # count bytes as they arrive: live speed + stall detection
                    chunks.append(chunk)
                    with _lock:
                        STATS["bytes"] += len(chunk)
            body = json.loads(b"".join(chunks))
            if "content" in body:
                return body
            why = f"respuesta sin datos: {str(body)[:120]}"  # e.g. ERR_MANTENIMIENTO_BBDD
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise
            why = _explain(e)
        except (OSError, ValueError, http.client.HTTPException) as e:
            why = _explain(e)
        backoff = min(5 * 2 ** i, 300)
        _cooldown(backoff)
        with _lock:
            STATS["retries"] += 1
        log(f"  reintento {i + 1}/{ATTEMPTS} ({day} pág. {page}): {why} -> espera {backoff} s")
    raise RuntimeError(f"{ATTEMPTS} intentos fallidos")


# --- BDNS ---------------------------------------------------------------------
PERSONAL_NIF = re.compile(r"^\s*(\d{8}[A-Z]|[XYZ]\d{7}[A-Z])\b")


def is_natural_person(rec):
    # BDNS masks natural persons' NIF ("***4845** MIGUEL ...", "****6859* ...").
    # A few slip through unmasked (DNI "16090039K NAME", NIE "Y7465648T ..."): also dropped.
    # Legal notice: their data may not be reused undissociated, so they are never stored.
    benef = rec.get("beneficiario") or ""
    return "*" in benef.split(" ", 1)[0] or bool(PERSONAL_NIF.match(benef))


def n_pages(total):
    return math.ceil(total / PAGE)


def page_base(day, page):
    return PAGES / day.isoformat() / f"p{page:04d}"


def load_counts():
    return json.loads(COUNTS.read_text(encoding="utf-8")) if COUNTS.exists() else {}


def day_counts(days, workers):
    """Phase 1: total concessions per day, memoized in conteos.json."""
    counts = load_counts()
    todo = [d for d in days if d.isoformat() not in counts]
    log(f"Fase 1 (contar concesiones por día): {num(len(counts))} días ya contados, faltan {num(len(todo))}")
    if not todo:
        return counts
    with ThreadPoolExecutor(workers) as ex:
        futs = {ex.submit(fetch, d, 0, 1): d for d in todo}
        for n, f in enumerate(as_completed(futs), 1):
            try:
                counts[futs[f].isoformat()] = f.result()["totalElements"]
            except Exception as e:  # leave it uncounted; the next run retries it
                log(f"  ERROR contando {futs[f]}: {e}. Se reintentará al relanzar.")
            if n % 100 == 0 or n == len(todo):
                atomic_write(COUNTS, json.dumps(counts, sort_keys=True))
                log(f"  contados {num(n)}/{num(len(todo))} días")
    atomic_write(COUNTS, json.dumps(counts, sort_keys=True, indent=0))
    return counts


def download_page(day, page):
    """Phase 2: one page -> pXXXX.jsonl.gz (legal persons only) + pXXXX.json (meta = done marker)."""
    body = fetch(day, page, PAGE)
    rows = body["content"]
    kept = [r for r in rows if not is_natural_person(r)]
    base = page_base(day, page)
    base.parent.mkdir(parents=True, exist_ok=True)
    tmp = base.with_name(base.name + ".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in kept)
    os.replace(tmp, base.with_name(base.name + ".jsonl.gz"))
    meta = {"dia": day.isoformat(), "pagina": page, "filas": len(rows), "guardadas": len(kept),
            "total_dia": body["totalElements"], "extraido": dt.datetime.now().isoformat(timespec="seconds")}
    atomic_write(base.with_name(base.name + ".json"), json.dumps(meta))
    return meta


def cmd_bdns(a):
    days = [a.desde + dt.timedelta(i) for i in range((a.hasta - a.desde).days + 1)]
    log(f"===== Descarga BDNS {a.desde} -> {a.hasta} | {a.workers} hilos | log en {LOG} =====")
    counts = day_counts(days, a.workers)
    all_pages = [(d, p) for d in days for p in range(n_pages(counts.get(d.isoformat(), 0)))]
    tasks = [(d, p) for d, p in all_pages if not page_base(d, p).with_name(f"p{p:04d}.json").exists()]
    rows_todo = sum(min(PAGE, counts[d.isoformat()] - p * PAGE) for d, p in tasks)
    total_rows = sum(counts.get(d.isoformat(), 0) for d in days)
    log(f"Fase 2 (descargar páginas de {num(PAGE)} filas): {num(len(all_pages) - len(tasks))}/{num(len(all_pages))} "
        f"páginas ya en disco. Faltan {num(len(tasks))} páginas = {millions(rows_todo)} de {millions(total_rows)} filas.")
    if not tasks:
        log("Nada que descargar: la BDNS está completa. Siguiente paso: python descargar.py inventario")
        return
    log(f"Estado cada {a.cada} s. Ctrl+C para parar: lo descargado queda guardado y al relanzar sigue por donde iba.")

    ex = ThreadPoolExecutor(a.workers)
    pending = {ex.submit(download_page, d, p): (d, p) for d, p in tasks}
    t0 = last_data = last_report = time.monotonic()
    window = deque([(t0, 0, 0)], maxlen=10)  # speed over the last ~10 reports, not the whole run
    seen = kept = done = failed = 0
    try:
        while pending:
            finished, _ = wait(pending, timeout=1, return_when=FIRST_COMPLETED)  # timeout keeps Ctrl+C responsive
            for f in finished:
                d, p = pending.pop(f)
                try:
                    m = f.result()
                    seen, kept, done = seen + m["filas"], kept + m["guardadas"], done + 1
                except Exception as e:
                    failed += 1
                    log(f"  ERROR: página {d} pág. {p} abandonada ({e}). Se reintentará al relanzar.")
            now = time.monotonic()
            if now - last_report < a.cada and pending:
                continue
            last_report = now
            if STATS["bytes"] > window[-1][2]:
                last_data = now
            window.append((now, seen, STATS["bytes"]))
            t_old, seen_old, bytes_old = window[0]
            span = max(now - t_old, 1e-9)
            rate, mbit = (seen - seen_old) / span, (STATS["bytes"] - bytes_old) * 8 / 1e6 / span
            eta = f"quedan ~{duration((rows_todo - seen) / rate)}" if rate > 0 else "quedan ? (aún midiendo)"
            idle, pause = now - last_data, _cool_until - now
            if pause > 0:
                state = f"PAUSA: el servidor pidió frenar, se reanuda en {pause:.0f} s"
            elif idle > a.cuelgue:
                state = (f"AVISO: no llega ningún dato desde hace {duration(idle)}. ¿Se ha caído internet? "
                         "Se reintenta solo; si sigue así 15 min más, Ctrl+C y relanza")
            elif now - t0 < 60:
                state = "arrancando (las primeras páginas tardan en llegar)"
            elif mbit < a.lento:
                state = f"LENTO: la red va a {mbit:.0f} Mbit/s"
            else:
                state = "OK"
            log(f"{num(len(all_pages) - len(tasks) + done)}/{num(len(all_pages))} pág. | "
                f"filas {millions(seen)}/{millions(rows_todo)} ({100 * seen / rows_todo:.0f}%) | "
                f"guardadas {millions(kept)} | {num(round(rate))} filas/s, {mbit:.0f} Mbit/s | {eta} | "
                f"reintentos {STATS['retries']} | {state}")
    except KeyboardInterrupt:
        log(f"Parado con Ctrl+C. Guardadas {num(done)} páginas en esta sesión; relanza el mismo comando para seguir.")
        ex.shutdown(wait=False, cancel_futures=True)
        os._exit(130)  # don't wait for in-flight requests; their pages simply aren't marked done
    ex.shutdown()
    log(f"===== Fin de la sesión ({duration(time.monotonic() - t0)}): {num(done)} páginas nuevas, "
        f"{millions(seen)} filas recorridas, {millions(kept)} guardadas, {num(failed)} páginas fallidas =====")
    log("Faltan páginas: relanza el mismo comando para reintentarlas." if failed else
        "BDNS completa. Siguiente paso: python descargar.py inventario")


def bdns_status():
    counts = load_counts()
    metas = [json.loads(p.read_text(encoding="utf-8")) for p in PAGES.glob("*/p*.json")]
    by_year = {}
    for d, c in counts.items():
        y = by_year.setdefault(d[:4], {"total": 0, "pag_esp": 0, "pag": 0, "vistas": 0, "guardadas": 0})
        y["total"] += c
        y["pag_esp"] += n_pages(c)
    for m in metas:
        y = by_year[m["dia"][:4]]
        y["pag"] += 1
        y["vistas"] += m["filas"]
        y["guardadas"] += m["guardadas"]
    size = sum(p.stat().st_size for p in PAGES.glob("*/*.jsonl.gz"))
    return {"dias_contados": len(counts), "por_anio": dict(sorted(by_year.items())), "bytes": size}


# --- CORDIS -------------------------------------------------------------------
def cmd_cordis(_a):
    for name, url in CORDIS.items():
        out = DATA / f"cordis_{name}"
        if (out / "project.csv").exists():
            log(f"CORDIS {name}: ya está en disco")
            continue
        zpath = DATA / Path(urllib.parse.urlparse(url).path).name
        if not zpath.exists():
            log(f"descargando {url}")
            urllib.request.urlretrieve(url, zpath)
        with zipfile.ZipFile(zpath) as z:
            z.extractall(out)
        log(f"CORDIS {name}: descomprimido en {out}")


def csv_rows(path):
    csv.field_size_limit(2**31 - 1)
    with open(path, encoding="utf-8", newline="") as f:
        return sum(1 for _ in csv.reader(f, delimiter=";")) - 1  # minus header


# --- Inventory ----------------------------------------------------------------
def cmd_inventario(_a):
    lines = [f"# Inventario de datos", "",
             f"Generado por `scripts/descargar.py inventario` el {dt.datetime.now():%d/%m/%Y %H:%M}.", "",
             "## CORDIS (ficheros CSV, separador `;`)", "",
             "| Tabla | H2020 | Horizon Europe | Total |", "|---|---:|---:|---:|"]
    tables = sorted({p.name for d in CORDIS for p in (DATA / f"cordis_{d}").glob("*.csv")})
    grand = {"h2020": 0, "horizon": 0}
    for t in tables:
        n = {d: csv_rows(DATA / f"cordis_{d}" / t) if (DATA / f"cordis_{d}" / t).exists() else 0 for d in CORDIS}
        for d in grand:
            grand[d] += n[d]
        lines.append(f"| `{t}` | {num(n['h2020'])} | {num(n['horizon'])} | {num(sum(n.values()))} |")
    lines.append(f"| **Total** | **{num(grand['h2020'])}** | **{num(grand['horizon'])}** | **{num(sum(grand.values()))}** |")

    s = bdns_status()
    lines += ["", "## BDNS (API REST, concesiones; solo personas jurídicas)", "",
              f"Días contados: {num(s['dias_contados'])}. Datos guardados: {num(round(s['bytes'] / 1e6))} MB (JSONL gzip).", "",
              "| Año | Concesiones en la API | Páginas descargadas | Filas recorridas | Guardadas (jurídicas) | Descartadas (físicas) |",
              "|---|---:|---:|---:|---:|---:|"]
    tot = {"total": 0, "pag": 0, "pag_esp": 0, "vistas": 0, "guardadas": 0}
    for y, v in s["por_anio"].items():
        for k in tot:
            tot[k] += v[k]
        lines.append(f"| {y} | {num(v['total'])} | {num(v['pag'])} / {num(v['pag_esp'])} | {num(v['vistas'])} | "
                     f"{num(v['guardadas'])} | {num(v['vistas'] - v['guardadas'])} |")
    lines.append(f"| **Total** | **{num(tot['total'])}** | **{num(tot['pag'])} / {num(tot['pag_esp'])}** | **{num(tot['vistas'])}** | "
                 f"**{num(tot['guardadas'])}** | **{num(tot['vistas'] - tot['guardadas'])}** |")
    lines += ["", "Origen de los datos BDNS: Intervención General de la Administración del Estado. "
              "Las concesiones a personas físicas se descartan en memoria al extraerlas y no se guardan (disociación)."]
    text = "\n".join(lines) + "\n"
    atomic_write(DATA / "INVENTARIO.md", text)
    print(text)


def cmd_selftest(_a):
    assert is_natural_person({"beneficiario": "***4845** MIGUEL RODRIGUEZ MARTINEZ"})
    assert is_natural_person({"beneficiario": "****6859* ANA"})
    assert not is_natural_person({"beneficiario": "B40130551 HERFRUIT SL"})
    assert not is_natural_person({"beneficiario": None})
    print("PASS: natural persons detected by masked NIF, legal persons kept")
    assert (n_pages(0), n_pages(1), n_pages(10_000), n_pages(10_001), n_pages(542_479)) == (0, 1, 1, 2, 55)
    print("PASS: page plan covers every row exactly")


def main():
    sys.stdout.reconfigure(errors="replace")  # never crash on a console that can't print an accent
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("bdns")
    b.add_argument("--desde", type=dt.date.fromisoformat, default=FIRST_DAY)
    # yesterday: today's total still grows while we download
    b.add_argument("--hasta", type=dt.date.fromisoformat, default=dt.date.today() - dt.timedelta(1))
    b.add_argument("--workers", type=int, default=6, help="peticiones en paralelo (con 8 la API devuelve 429)")
    b.add_argument("--cada", type=int, default=30, help="segundos entre líneas de estado")
    b.add_argument("--cuelgue", type=int, default=120, help="segundos sin recibir ningún dato para avisar")
    b.add_argument("--lento", type=float, default=10, help="Mbit/s por debajo de los cuales avisa de red lenta")
    for name in ("cordis", "inventario", "selftest"):
        sub.add_parser(name)
    a = ap.parse_args()
    {"bdns": cmd_bdns, "cordis": cmd_cordis, "inventario": cmd_inventario, "selftest": cmd_selftest}[a.cmd](a)


if __name__ == "__main__":
    main()

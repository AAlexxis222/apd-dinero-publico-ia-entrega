"""Draws the RDF model of tripletas/dinero_publico_ia_cv.ttl in the notation of Tema 8 (p.12 and p.31):
class (lilac), its literal properties (pink), its owl:sameAs link to Wikidata (green) and arrows named
after the object property that joins two classes.

    python tripletas/diagrama_modelo.py      -> tripletas/modelo_rdf.png
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

OUT = Path(__file__).with_name("modelo_rdf.png")
W, LINE = 250, 15
COLS = [40, 370, 700, 1030, 1360]
ROWS = [70, 380, 690]

# id: (class lines, literal properties, owl:sameAs target or "", column, row)
NODES = {
    "termset": (["schema:DefinedTermSet", "(EuroSciVoc)"], ["name"], "", 0, 0),
    "term": (["schema:DefinedTerm", "(área científica)"], ["name", "termCode"], "wd:Q11660 (IA)", 1, 0),
    "project": (["schema:ResearchProject"], ["identifier", "name", "alternateName (acrónimo)", "url (ficha CORDIS)"],
                "wd:… (P3400, id CORDIS)", 2, 0),
    "role": (["schema:OrganizationRole", "(nodo en blanco)"], ["roleName (coordinator…)"], "", 3, 0),
    "geo": (["schema:GeoCoordinates", "(nodo en blanco)"], ["latitude", "longitude"], "", 4, 0),
    "organo": (["schema:GovernmentOrganization", "(órgano que concede)"], ["name", "keywords (nivel1)"],
               "wd:Q8880 (Comisión Europea)", 1, 1),
    "grant": (["schema:MonetaryGrant", "(una concesión o una participación)"], ["identifier", "name"], "", 2, 1),
    "org": (["schema:Organization", "(o CollegeOrUniversity, EducationalOrg.,", "GovernmentOrganization)"],
            ["name", "taxID (NIF de persona jurídica)", 'identifier "PIC:…"'], "wd:… (P5785, PIC)", 3, 1),
    "prov": (["schema:AdministrativeArea", "(provincia)"], ["identifier (código INE)", "name"], "wd:… (P772, INE)", 4, 1),
    "amount": (["schema:MonetaryAmount", "(nodo en blanco)"], ["value (xsd:decimal)", 'currency "EUR"',
                                                               "validFrom (fecha)"], "", 2, 2),
    "dataset": (["schema:Dataset", "(BDNS, CORDIS)"], ["name, url, license", "creditText (cita)",
                                                      "dateModified (extracción)"], "", 3, 2),
    "ccaa": (["schema:AdministrativeArea", "(comunidad autónoma)"], ["identifier (NUTS2)", "name"],
             "wd:… (P605, NUTS)", 4, 2),
}
EDGES = [("project", "term", "keywords"), ("term", "termset", "inDefinedTermSet"), ("project", "grant", "funding"),
         ("project", "role", "member"), ("role", "org", "member"), ("grant", "organo", "funder"),
         ("grant", "org", "fundedItem"), ("grant", "amount", "amount"), ("grant", "dataset", "subjectOf"),
         ("organo", "organo", "parentOrganization"), ("org", "prov", "location"), ("prov", "geo", "geo"),
         ("prov", "ccaa", "containedInPlace"), ("dataset", "organo", "publisher")]


LABEL_AT = {"publisher": 0.72, "amount": 0.35}  # where the label sits along the arrow (0 = start)


def geometry(node):
    cls, lits, same, c, r = node
    hc, hl, hs = LINE * len(cls) + 10, LINE * len(lits) + 8, (LINE + 8 if same else 0)
    return COLS[c], ROWS[r], hc, hl, hs, hc + hl + hs


def border(x, y, h, tx, ty):
    """Point where the segment from the box centre towards (tx, ty) leaves the box."""
    cx, cy = x + W / 2, y + h / 2
    dx, dy = tx - cx, ty - cy
    t = min((W / 2) / abs(dx) if dx else 1e9, (h / 2) / abs(dy) if dy else 1e9, 1)
    return cx + dx * t, cy + dy * t


def main():
    fig = plt.figure(figsize=(16.6, 9.6), dpi=130)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 1660); ax.set_ylim(960, 0); ax.axis("off")
    ax.text(20, 28, "Proyecto APD · Modelo RDF de las ayudas de IA de la Comunitat Valenciana (schema.org + Wikidata)",
            fontsize=13, fontweight="bold", va="center")
    geo = {k: geometry(v) for k, v in NODES.items()}
    for a, b, label in EDGES:
        xa, ya, *_, ha = geo[a]
        xb, yb, *_, hb = geo[b]
        if a == b:  # self loop on the left side (an organ points to its parent organ)
            ax.annotate("", xy=(xa, ya + 15), xytext=(xa, ya + ha - 15),
                        arrowprops=dict(arrowstyle="-|>", color="#555555", lw=1, connectionstyle="arc3,rad=-0.6"))
            ax.text(xa - 50, ya + ha / 2, label, fontsize=7.5, style="italic", ha="right", va="center",
                    bbox=dict(fc="white", ec="none", pad=0.6))
            continue
        p = border(xa, ya, ha, xb + W / 2, yb + hb / 2)
        q = border(xb, yb, hb, xa + W / 2, ya + ha / 2)
        ax.annotate("", xy=q, xytext=p, arrowprops=dict(arrowstyle="-|>", color="#555555", lw=1, mutation_scale=11))
        t = LABEL_AT.get(label, 0.5)
        ax.text(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, label, fontsize=7.5, style="italic", ha="center", va="center",
                bbox=dict(fc="white", ec="none", pad=0.6), zorder=3)
    for k, (cls, lits, same, _, _) in NODES.items():
        x, y, hc, hl, hs, _ = geo[k]
        for top, h, (fc, ec) in [(y, hc, ("#e1d5e7", "#9673a6")), (y + hc, hl, ("#fde4ec", "#c2185b")),
                                 (y + hc + hl, hs, ("#d5e8d4", "#82b366"))]:
            if h:
                ax.add_patch(Rectangle((x, top), W, h, fc=fc, ec=ec, lw=1.1, zorder=2))
        for i, t in enumerate(cls):
            ax.text(x + W / 2, y + 12 + i * LINE, t, fontsize=8.5 if i == 0 else 7.5, ha="center", va="center",
                    fontweight="bold" if i == 0 else "normal", zorder=4)
        for i, t in enumerate(lits):
            ax.text(x + 6, y + hc + 11 + i * LINE, t, fontsize=7.5, va="center", zorder=4)
        if same:
            ax.text(x + 6, y + hc + hl + 12, "owl:sameAs → " + same, fontsize=7.5, va="center", zorder=4)
    legend = ("Notación (Tema 8, p.12 y p.31): caja lila = clase (rdf:type) · caja rosa = propiedades con valor literal · "
              "caja verde = enlace owl:sameAs a Wikidata · flecha = propiedad que une dos recursos (sujeto → objeto).\n"
              "Prefijos: schema: = https://schema.org/ · wd: = http://www.wikidata.org/entity/ · "
              "13 clases y 30 propiedades distintas, 9.465 tripletas (docs/apartado5_tripletas.md).")
    ax.add_patch(Rectangle((40, 880), 1570, 50, fc="#fff2cc", ec="#d6b656", zorder=2))
    ax.text(50, 905, legend, fontsize=7.8, va="center", zorder=4)
    fig.savefig(OUT, dpi=130)
    plt.close(fig)
    print("written", OUT.name)


if __name__ == "__main__":
    main()

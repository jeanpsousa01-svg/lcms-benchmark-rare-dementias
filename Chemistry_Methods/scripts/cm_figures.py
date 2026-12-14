"""Figuras e graphical abstract da review Chemistry-Methods (Task 12).

Paleta (skill dataviz, validada com validate_palette.py):
- magnitude (escore, fracao): rampa sequencial azul, passos 100 -> 700 (heatmaps);
- identidade (camada omica): categorico slots 2, 3 e 7 (laranja, aqua, violeta), validado
  all-pairs (CVD dE 12.6, visao normal dE 28.1); contraste < 3:1 sobre branco em laranja e aqua,
  entao ha legenda visivel, borda escura e forma de marcador distinta por camada;
- tinta #191919 / #666666, grade #d9d9d9. Nenhum numero e escrito no codigo: tudo vem dos CSVs.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, to_rgb  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

import cm_data  # noqa: E402
import cm_reextraction  # noqa: E402
import cm_scoring  # noqa: E402
import cm_workflows  # noqa: E402

CM_TO_IN = 1 / 2.54
WIDTH_CM = {"single": 8.4, "double": 17.8}
DPI = 300
SEED = 20261208
JITTER = 0.15
DADOS = cm_data.CM / "dados"
OUT_DIR = cm_data.CM / "figuras"

INK, INK2, GRID, EDGE = "#191919", "#666666", "#d9d9d9", "#8c8c8c"
SEQ = ["#cce3fd", "#b6d5f8", "#9dc8f7", "#84b9f3", "#6aabf1", "#519ced", "#338ced",
       "#257de0", "#2370cd", "#1b64be", "#1757ac", "#0f4a96", "#0e3d7e"]
CMAP = LinearSegmentedColormap.from_list("cm_seq_blue", SEQ)
# rampa neutra (cinza, ponto medio neutro #efefef da skill) so para "fracao nao relatada": azul = escore
GREY = ["#efefef", "#d9d9d9", "#c0c0c0", "#a3a3a3", "#858585", "#666666", "#4a4a4a", "#303030"]
CMAP_MISS = LinearSegmentedColormap.from_list("cm_seq_grey", GREY)
LAYER_COLOR = {"metabolomica": "#f47230", "lipidomica": "#00b894", "proteomica": "#6a4ce2"}
LAYER_MARKER = {"metabolomica": "o", "lipidomica": "s", "proteomica": "^"}
LAYER_LABEL = {"metabolomica": "Metabolomics", "lipidomica": "Lipidomics", "proteomica": "Proteomics"}
METRIC_LABEL = {
    "cobertura": "Coverage", "identificacao": "Identification", "rigor_quant": "Quantitative rigor",
    "precisao_qc": "QC precision", "economia_amostra": "Sample economy", "transferibilidade": "Transferability",
}
METRIC_WRAP = {k: v.replace(" ", "\n", 1) if " " in v else v for k, v in METRIC_LABEL.items()}
TIPO_ORDER = ("M-UNT", "M-TGT", "K-KIT", "L-UNT", "L-CLS", "O-ORT", "P-DDA", "P-DIA", "P-TGT")
FIELD_LABEL = {"separacao": "Separation", "ionizacao": "Ion source/\npolarity", "aquisicao": "Acquisition", "qc": "QC"}


def apply_style() -> None:
    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"], "font.size": 7,
        "axes.titlesize": 8, "axes.labelsize": 7, "xtick.labelsize": 7, "ytick.labelsize": 7,
        "legend.fontsize": 7, "savefig.dpi": DPI, "figure.dpi": DPI, "axes.edgecolor": INK2,
        "axes.labelcolor": INK, "text.color": INK, "xtick.color": INK, "ytick.color": INK,
        "hatch.linewidth": 0.6, "axes.linewidth": 0.6,
    })


def _read(name: str) -> pd.DataFrame:
    return pd.read_csv(DADOS / name, sep=";", encoding="utf-8-sig", dtype=str)


def _fig(kind: str, height_cm: float):
    apply_style()
    w = WIDTH_CM[kind] * CM_TO_IN
    return plt.figure(figsize=(w, height_cm * CM_TO_IN), facecolor="white")


def _save(fig, out) -> None:
    # figsize exato + bbox_inches=None: a largura em pixels bate com a largura em cm
    fig.savefig(out, dpi=DPI, bbox_inches=None, facecolor="white")


def _ink_on(rgb, thr: float = 0.45) -> str:
    r, g, b = to_rgb(rgb)
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return "#ffffff" if lum < thr else INK


def _fmt_med(x: float) -> str:
    return f"{x:.0f}" if float(x).is_integer() else f"{x:.1f}"


def _tipos(vals) -> list[str]:
    vals = list(dict.fromkeys(vals))
    return [t for t in TIPO_ORDER if t in vals] + sorted(t for t in vals if t not in TIPO_ORDER)


# ------------------------------------------------------------------ heatmap (Fig. 3 e GA)
def _cells(agg: pd.DataFrame) -> tuple[list[str], dict]:
    a = agg.copy()
    for c in ("mediana", "n_pontuados", "n_nr", "n_fi", "frac_nr"):
        a[c] = pd.to_numeric(a[c], errors="coerce")
    cells = {}
    for r in a.itertuples():
        cells[(r.tipo, r.metrica)] = dict(
            med=r.mediana, n=0 if pd.isna(r.n_pontuados) else int(r.n_pontuados),
            nr=0 if pd.isna(r.n_nr) else int(r.n_nr), fi=0 if pd.isna(r.n_fi) else int(r.n_fi),
            frac=0.0 if pd.isna(r.frac_nr) else float(r.frac_nr))
    return _tipos(a["tipo"]), cells


def _draw_heat(ax, tipos, cells, metrics, annotate: bool, strip: float = 0.14, hatch_color: str = EDGE,
               hatch: str = "////") -> None:
    ax.set_xlim(0, len(metrics))
    ax.set_ylim(len(tipos), 0)
    for i, t in enumerate(tipos):
        for j, m in enumerate(metrics):
            c = cells.get((t, m))
            if c is None:
                continue
            empty = c["n"] == 0 or pd.isna(c["med"])
            face = "white" if empty else CMAP(float(np.clip(c["med"] / 3.0, 0, 1)))
            ax.add_patch(Rectangle((j, i), 1, 1, facecolor=face, edgecolor="white", linewidth=1.0))
            if empty:
                ax.add_patch(Rectangle((j, i), 1, 1, fill=False, hatch=hatch, edgecolor=hatch_color, linewidth=0))
            elif c["frac"] > 0:
                ax.add_patch(Rectangle((j, i), strip, 1, fill=False, hatch=hatch, edgecolor=hatch_color, linewidth=0))
            if not annotate:
                continue
            lines = ["–" if empty else _fmt_med(c["med"]), f"n={c['n']} · NR {c['frac'] * 100:.0f}%"]
            if c["fi"] > 0:
                lines.append(f"FI {c['fi']}")
            ink = INK if empty else _ink_on(face)
            ax.text(j + 0.5 + (0 if empty else strip / 2), i + 0.5, "\n".join(lines), ha="center", va="center",
                    fontsize=7, color=ink, linespacing=1.15)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)


def fig3_heatmap(out, agg: pd.DataFrame | None = None):
    agg = _read("agregado.csv") if agg is None else agg
    tipos, cells = _cells(agg)
    metrics = [m for m in cm_scoring.METRICS if any((t, m) in cells for t in tipos)]
    fig = _fig("double", 14.2)
    ax = fig.add_axes([0.085, 0.17, 0.80, 0.745])
    _draw_heat(ax, tipos, cells, metrics, annotate=True)
    for j, m in enumerate(metrics):
        ax.text(j + 0.5, -0.12, METRIC_WRAP[m], ha="center", va="bottom", fontsize=7)
    for i, t in enumerate(tipos):
        ax.text(-0.08, i + 0.5, t, ha="right", va="center", fontsize=7)
    cax = fig.add_axes([0.905, 0.17, 0.014, 0.745])
    sm = plt.cm.ScalarMappable(cmap=CMAP, norm=plt.Normalize(0, 3))
    cb = fig.colorbar(sm, cax=cax, ticks=[0, 1, 2, 3])
    cb.set_label("Median score (0–3)", fontsize=7)
    cb.outline.set_linewidth(0.4)
    cb.ax.tick_params(labelsize=7, length=2)
    # chave
    k = fig.add_axes([0.085, 0.01, 0.89, 0.13])
    k.set_xlim(0, 89 * 2)
    k.set_ylim(0, 13)
    k.axis("off")
    k.add_patch(Rectangle((0, 8), 3, 3.6, facecolor=CMAP(0.6), edgecolor="white"))
    k.add_patch(Rectangle((0, 8), 0.8, 3.6, fill=False, hatch="////", edgecolor=EDGE, linewidth=0))
    k.text(4.5, 9.8, "Left hatched strip: some workflows are NR (not reported).", va="center", fontsize=7)
    k.add_patch(Rectangle((84, 8), 3, 3.6, facecolor="white", edgecolor=EDGE, hatch="////", linewidth=0.4))
    k.text(88.5, 9.8, "Fully hatched: no scored workflow.", va="center", fontsize=7)
    k.text(0, 5.8, "n = workflows with a numeric score; NR x% = NR share of workflows with a numeric or NR score.", va="center", fontsize=7)
    k.text(0, 3.2, "FI k = k workflows with source unavailable (counted apart from NR).", va="center", fontsize=7)
    _save(fig, out)
    return fig


# ------------------------------------------------------------------ Fig. 2
def completeness_table(tipos: pd.DataFrame, biofluid: pd.DataFrame, rx: pd.DataFrame | None = None) -> pd.DataFrame:
    """Fracao de campos nao relatados por tipo x campo (fonte unica: cm_scoring.completeness_flags).
    Com `rx`, o QC usa a mesma fonte/precedencia da precisao (tipo_qc da reextracao primeiro); FI fica fora.
    Colunas n_<campo> = workflows com o campo avaliavel (nao FI); n = workflows do tipo."""
    fields = list(cm_scoring.COMPLETUDE_FIELDS)
    flags = cm_scoring.completeness_flags(tipos.reset_index(drop=True), biofluid, rx)
    flags["tipo"] = tipos["tipo"].values
    g = flags.groupby("tipo")
    res = g[fields].mean()
    for f in fields:
        res[f"n_{f}"] = g[f].count()
    res["n"] = g.size()
    return res.loc[_tipos(res.index)]


def fig2_completeness(out, tipos: pd.DataFrame | None = None, biofluid: pd.DataFrame | None = None,
                      rx: pd.DataFrame | None = None):
    if tipos is None:  # dados reais: QC com a precedencia da precisao (reextracao primeiro)
        tipos = _read("tipos_workflow.csv")
        rx = cm_reextraction.load_wide(cm_scoring.REEX_PATH, notes=("tipo_qc",)) if rx is None else rx
    biofluid = cm_data.load_biofluid() if biofluid is None else biofluid
    t = completeness_table(tipos, biofluid, rx)
    fields = list(cm_scoring.COMPLETUDE_FIELDS)
    fig = _fig("double", 9.6)
    ax = fig.add_axes([0.085, 0.07, 0.80, 0.78])
    ax.set_xlim(0, len(fields))
    ax.set_ylim(len(t), 0)
    for i, (tipo, r) in enumerate(t.iterrows()):
        for j, f in enumerate(fields):
            face = CMAP_MISS(float(r[f]))
            ax.add_patch(Rectangle((j, i), 1, 1, facecolor=face, edgecolor="white", linewidth=1.0))
            ax.text(j + 0.5, i + 0.5, f"{r[f] * 100:.0f}% (n={int(r['n_' + f])})", ha="center", va="center",
                    fontsize=7, color=_ink_on(face, 0.55))
        ax.text(-0.04, i + 0.5, tipo, ha="right", va="center", fontsize=7)
    for j, f in enumerate(fields):
        ax.text(j + 0.5, -0.12, FIELD_LABEL[f], ha="center", va="bottom", fontsize=7)
    ax.axis("off")
    cax = fig.add_axes([0.905, 0.07, 0.014, 0.78])
    cb = fig.colorbar(plt.cm.ScalarMappable(cmap=CMAP_MISS, norm=plt.Normalize(0, 1)), cax=cax, ticks=[0, 0.5, 1])
    cb.ax.set_yticklabels(["0%", "50%", "100%"])
    cb.set_label("Not reported (share of workflows)", fontsize=7)
    cb.outline.set_linewidth(0.4)
    cb.ax.tick_params(labelsize=7, length=2)
    _save(fig, out)
    return fig


# ------------------------------------------------------------------ Fig. 4
def fig4_quant_vs_transfer(out, escores: pd.DataFrame | None = None, tipos: pd.DataFrame | None = None):
    escores = _read("escores.csv") if escores is None else escores
    tipos = _read("tipos_workflow.csv") if tipos is None else tipos
    d = escores[["wf_id", "rigor_quant", "transferibilidade"]].merge(tipos[["wf_id", "camada"]], on="wf_id")
    x = pd.to_numeric(d["rigor_quant"], errors="coerce")
    y = pd.to_numeric(d["transferibilidade"], errors="coerce")
    ok = x.notna() & y.notna()
    bad = d[~ok]
    both = bad[["rigor_quant", "transferibilidade"]]
    is_fi = (both == "FI").any(axis=1)  # FI tem precedencia; NR nunca absorve FI
    is_nr = (both == "NR").any(axis=1) & ~is_fi
    other = len(bad) - int(is_fi.sum()) - int(is_nr.sum())
    rng = np.random.default_rng(SEED)
    jx = rng.uniform(-JITTER, JITTER, len(d))
    jy = rng.uniform(-JITTER, JITTER, len(d))
    fig = _fig("single", 10.8)
    ax = fig.add_axes([0.15, 0.39, 0.80, 0.58])
    for cam in LAYER_COLOR:
        s = ok & (d["camada"] == cam)
        ax.scatter((x + jx)[s], (y + jy)[s], s=20, marker=LAYER_MARKER[cam], c=LAYER_COLOR[cam], edgecolors=INK,
                   linewidths=0.5, alpha=0.9, label=f"{LAYER_LABEL[cam]} (n={int(s.sum())})", zorder=3)
    ax.set_xlim(-0.5, 3.5)
    ax.set_ylim(-0.5, 3.5)
    ax.set_xticks(range(4))
    ax.set_yticks(range(4))
    ax.set_xlabel("Quantitative rigor (0–3)")
    ax.set_ylabel("Transferability (0–3)")
    ax.grid(color=GRID, linewidth=0.5, zorder=0)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.19), ncol=1, frameon=False, handletextpad=0.3)
    note = f"{int(ok.sum())} plotted; {len(bad)} excluded (NR {int(is_nr.sum())}, FI {int(is_fi.sum())}"
    note += f", other {other})" if other else ")"
    ax.text(0, -0.52, note + f"\nJitter ±{JITTER}, seed {SEED}.", transform=ax.transAxes, va="top", fontsize=7,
            color=INK2)
    _save(fig, out)
    return fig


# ------------------------------------------------------------------ diagramas
def _canvas(height_cm: float):
    fig = _fig("double", height_cm)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, WIDTH_CM["double"] * 10)
    ax.set_ylim(0, height_cm * 10)
    ax.axis("off")
    return fig, ax


def _box(ax, x, y, w, h, title, fc="#f4f7fb"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=2", facecolor=fc,
                                edgecolor=INK2, linewidth=0.7))
    ax.text(x + w / 2, y + h - 2.5, title, ha="center", va="top", fontsize=8, fontweight="bold")


def _arrow(ax, x0, x1, y):
    ax.add_patch(FancyArrowPatch((x0, y), (x1, y), arrowstyle="-|>", mutation_scale=9, color=INK, linewidth=1.0))


COLS = [1 + i * 46 for i in range(4)]
COLW = 38


def fig1_label(biofluid) -> str:
    """Rotulo exato da coluna 1: so parte dos estudos tem demencia rara como grupo principal."""
    if "alvo_principal" not in biofluid:
        return "biofluid MS studies,\nre-read in full\n(SI where obtained)"
    return f"biofluid MS studies\n({int(biofluid['alvo_principal'].sum())} rare-dementia core),\nre-read in full (SI where obtained)"


def fig1_scheme(out, biofluid=None, tipos=None, escores=None, agg=None):
    biofluid = cm_data.load_biofluid() if biofluid is None else biofluid
    tipos = _read("tipos_workflow.csv") if tipos is None else tipos
    escores = _read("escores.csv") if escores is None else escores
    agg = _read("agregado.csv") if agg is None else agg
    fig, ax = _canvas(6.6)
    y0, h = 4, 58
    titles = ["1 · Studies", "2 · Workflows", "3 · Metrics", "4 · Verdict"]
    for x, t in zip(COLS, titles):
        _box(ax, x, y0, COLW, h, t)
    for a, b in zip(COLS[:-1], COLS[1:]):
        _arrow(ax, a + COLW + 1, b - 1, y0 + h / 2)
    cx = [x + COLW / 2 for x in COLS]
    ax.text(cx[0], 44, f"{len(biofluid)}", ha="center", va="center", fontsize=16, fontweight="bold")
    ax.text(cx[0], 32, fig1_label(biofluid), ha="center",
            va="center", fontsize=7, linespacing=1.3)
    ax.text(cx[1], 47, f"{len(escores)}", ha="center", va="center", fontsize=16, fontweight="bold")
    ax.text(cx[1], 38.5, f"in {tipos['tipo'].nunique()} workflow types", ha="center", va="center", fontsize=7)
    counts = tipos["camada"].value_counts()
    for k, cam in enumerate(LAYER_COLOR):
        yy = 28 - k * 7
        ax.add_patch(Rectangle((COLS[1] + 4, yy - 1.6), 3.2, 3.2, facecolor=LAYER_COLOR[cam], edgecolor=INK,
                               linewidth=0.5))
        ax.text(COLS[1] + 9, yy, f"{LAYER_LABEL[cam]}  {int(counts.get(cam, 0))}", va="center", fontsize=7)
    ax.text(cx[2], 47, f"{len(cm_scoring.METRICS)}", ha="center", va="center", fontsize=16, fontweight="bold")
    for k, m in enumerate(cm_scoring.METRICS):
        ax.text(COLS[2] + 4, 39 - k * 4.2, METRIC_LABEL[m], va="center", fontsize=7)
    ax.text(cx[2], 10, "scored 0–3, NR or FI", ha="center", va="center", fontsize=7, color=INK2)
    tp, cells = _cells(agg)
    sub = ax.inset_axes([COLS[3] + 4, 22, COLW - 8, 31], transform=ax.transData)
    _draw_heat(sub, tp, cells, list(cm_scoring.METRICS), annotate=False, strip=0.2)
    ax.text(cx[3], 16, "Heatmap of medians\nper type × metric", ha="center", va="center", fontsize=7,
            linespacing=1.3)
    ax.text(cx[3], 8, "+ minimum criteria", ha="center", va="center", fontsize=7, fontweight="bold")
    _save(fig, out)
    return fig


def fig5_roadmap(out):
    fig, ax = _canvas(7.2)
    y0, h = 18, 48
    titles = ["1 · Reference\nmaterials", "2 · Interlaboratory\nring trial", "3 · Minimum\ncriteria",
              "4 · Reporting and\ndeposition"]
    for x, t in zip(COLS, titles):
        _box(ax, x, y0, COLW, h, t)
    for a, b in zip(COLS[:-1], COLS[1:]):
        _arrow(ax, a + COLW + 1, b - 1, y0 + h / 2)
    body = [
        "Plasma SRM\nCSF pools\n\ncommon aliquots\nshared with every\nlaboratory",
        "each laboratory runs\nits own workflow\non the shared\nmaterials\n\nscored with the same\nsix metrics",
        "\n".join(["one threshold per metric:", ""] + [METRIC_LABEL[m] for m in cm_scoring.METRICS]),
        "reporting checklist\nin the methods\n\nraw and processed\ndata in public\nrepositories\n\n"
        "NR and FI stated,\nnever silent",
    ]
    for x, t in zip(COLS, body):
        ax.text(x + COLW / 2, y0 + h - 13, t, ha="center", va="top", fontsize=7, linespacing=1.35)
    ax.add_patch(FancyArrowPatch((COLS[3] + COLW / 2, y0 - 2), (COLS[0] + COLW / 2, y0 - 2), arrowstyle="-|>",
                                 mutation_scale=9, color=INK2, linewidth=0.9, connectionstyle="arc3,rad=-0.12"))
    ax.text(89, 4.0, "criteria revised after each round", ha="center", va="center", fontsize=7, color=INK2)
    _save(fig, out)
    return fig


# ------------------------------------------------------------------ graphical abstract
def graphical_abstract(out, agg: pd.DataFrame | None = None):
    agg = _read("agregado.csv") if agg is None else agg
    apply_style()
    fig = plt.figure(figsize=(5.5 * CM_TO_IN, 5.0 * CM_TO_IN), facecolor="white")
    tipos, cells = _cells(agg)
    metrics = list(cm_scoring.METRICS)
    short = {"cobertura": "Cover.", "identificacao": "ID", "rigor_quant": "Quant.", "precisao_qc": "QC",
             "economia_amostra": "Sample", "transferibilidade": "Transf."}
    ax = fig.add_axes([0.20, 0.17, 0.77, 0.50])
    _draw_heat(ax, tipos, cells, metrics, annotate=False, strip=0.34, hatch_color=INK, hatch="////////")
    for j, m in enumerate(metrics):
        ax.text(j + 0.5, -0.15, short[m], rotation=90, ha="center", va="bottom", fontsize=7)
    for i, t in enumerate(tipos):
        ax.text(-0.1, i + 0.5, t, ha="right", va="center", fontsize=7)
    fig.text(0.02, 0.965, "MS workflows, rare dementias\nand related conditions", ha="left", va="top", fontsize=7, fontweight="bold")
    fig.text(0.02, 0.085, "Darker = higher median score", ha="left", va="center", fontsize=7)
    fig.text(0.02, 0.025, "Hatched strip = some workflows NR", ha="left", va="center", fontsize=7)
    _save(fig, out)
    return fig


def main(outdir=None) -> None:
    outdir = Path(outdir) if outdir else OUT_DIR
    outdir.mkdir(parents=True, exist_ok=True)
    jobs = [(fig1_scheme, "Fig1_benchmark_scheme.png"), (fig2_completeness, "Fig2_completeness.png"),
            (fig3_heatmap, "Fig3_heatmap.png"), (fig4_quant_vs_transfer, "Fig4_quant_vs_transfer.png"),
            (fig5_roadmap, "Fig5_roadmap.png"), (graphical_abstract, "GA.png")]
    for fn, name in jobs:
        plt.close(fn(outdir / name))
        print("ok", outdir / name)


if __name__ == "__main__":
    main()

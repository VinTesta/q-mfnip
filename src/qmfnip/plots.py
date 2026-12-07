from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from cycler import cycler
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedFormatter, FixedLocator, LogFormatterSciNotation, NullLocator

PALETTE = ("#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948")
MARKERS = ("o", "s", "^", "D", "v", "P", "X", "*")
PAPER_STYLE = {
    "axes.prop_cycle": cycler(color=PALETTE),
    "font.size": 9,
    "axes.titlesize": 9,
    "axes.labelsize": 9,
    "legend.fontsize": 7.5,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "grid.color": "#d9d9d6",
    "lines.linewidth": 1.5,
    "pdf.fonttype": 42,
    "svg.hashsalt": "qmfnip",
}


def plot_metric(
    summary: pd.DataFrame,
    metric: str,
    facet: str | None = "budget_fraction",
    log_x: bool = True,
    log_y: bool = False,
    ylabel: str | None = None,
    path: Path | str | None = None,
) -> plt.Figure:
    facet_values = sorted(summary[facet].dropna().unique()) if facet else [None]
    figure, axes = plt.subplots(
        1, len(facet_values), figsize=(5 * len(facet_values), 4), sharey=True, squeeze=False
    )
    for axis, value in zip(axes[0], facet_values):
        subset = summary if value is None else summary[summary[facet] == value]
        for (solver, family), group in subset.groupby(["solver", "family"]):
            group = group.sort_values("n_nodes")
            axis.plot(group["n_nodes"], group[metric], marker="o", label=f"{solver} ({family})")
        axis.set_title(metric if value is None else f"{facet} = {value}")
        axis.set_xlabel("nodes")
        if log_x:
            axis.set_xscale("log")
            sizes = sorted(subset["n_nodes"].dropna().unique())
            axis.xaxis.set_minor_locator(NullLocator())
            axis.set_xticks(sizes)
            axis.set_xticklabels([f"{size:g}" for size in sizes], rotation=45 if len(sizes) > 6 else 0)
        if log_y:
            axis.set_yscale("log")
        axis.grid(alpha=0.3)
    axes[0][0].set_ylabel(ylabel or metric)
    axes[0][-1].legend()
    figure.tight_layout()
    if path is not None:
        figure.savefig(path, dpi=150)
    return figure


def plot_frontier(frontier_table: pd.DataFrame, path: Path | str | None = None) -> plt.Figure:
    data = frontier_table.copy()
    data["scenario"] = data["family"] + " | b=" + data["budget_fraction"].astype(str)
    scenarios = list(dict.fromkeys(data["scenario"]))
    solvers = list(dict.fromkeys(data["solver"]))
    width = 0.8 / max(len(solvers), 1)
    positions = np.arange(len(scenarios))
    figure, axis = plt.subplots(figsize=(max(6, 1.6 * len(scenarios)), 4))
    for index, solver in enumerate(solvers):
        solver_rows = data[data["solver"] == solver].set_index("scenario").reindex(scenarios)
        heights = pd.to_numeric(solver_rows["n_star_nodes"], errors="coerce").fillna(0).to_numpy()
        bars = axis.bar(positions + index * width, heights, width, label=solver)
        for bar, reached in zip(bars, solver_rows["reached_largest"].fillna(False)):
            if reached:
                bar.set_hatch("//")
    axis.set_xticks(positions + width * (len(solvers) - 1) / 2)
    axis.set_xticklabels(scenarios, rotation=20, ha="right")
    axis.set_ylabel("n* (nodes)")
    axis.set_title("Frontier n* per solver (hatched: lower bound, largest size tested still passed)")
    axis.legend()
    figure.tight_layout()
    if path is not None:
        figure.savefig(path, dpi=150)
    return figure


def plot_scaling(
    frame: pd.DataFrame,
    x: str,
    y: str,
    fits: pd.DataFrame | None = None,
    by: str = "solver",
    labels: dict | None = None,
    xlabel: str | None = None,
    ylabel: str | None = None,
    path: Path | str | None = None,
) -> plt.Figure:
    labels = labels or {}
    figure, axis = plt.subplots(figsize=(6, 4.2))
    span = np.logspace(np.log10(frame[x].min()), np.log10(frame[x].max()), 50)
    for index, (key, group) in enumerate(frame.groupby(by, sort=False)):
        color = f"C{index}"
        axis.scatter(
            group[x], group[y], s=22, color=color, marker=MARKERS[index % len(MARKERS)], alpha=0.85,
            edgecolors="white", linewidths=0.6, label=labels.get(key, key),
        )
        if fits is not None and key in set(fits[by]):
            fit = fits[fits[by] == key].iloc[0]
            axis.plot(
                span, 10 ** fit["intercept"] * span ** fit["beta"], color=color, lw=1.2,
                label=f"fit: $\\beta$ = {fit['beta']:.3f} [{fit['ci_low']:.3f}, {fit['ci_high']:.3f}]",
            )
    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.set_xlabel(xlabel or x)
    axis.set_ylabel(ylabel or y)
    axis.grid(alpha=0.3, which="both", lw=0.4)
    axis.legend(fontsize=8)
    figure.tight_layout()
    if path is not None:
        figure.savefig(path, bbox_inches="tight")
    return figure


def plot_amplification(
    frame: pd.DataFrame,
    theory: pd.DataFrame,
    shots: int,
    titles: dict | None = None,
    path: Path | str | None = None,
) -> plt.Figure:
    titles = titles or {}
    variants = list(dict.fromkeys(theory["variant"]))
    environments = list(dict.fromkeys(frame["environment"]))
    figure, axes = plt.subplots(1, len(variants), figsize=(5.2 * len(variants), 3.8), sharey=True, squeeze=False)
    markers = ("o", "s", "^", "D")
    for axis, variant in zip(axes[0], variants):
        expected = theory[theory["variant"] == variant].sort_values("iterations")
        axis.plot(expected["iterations"], expected["probability"], color="black", lw=1, ls="--", marker="x", label="theory")
        for index, environment in enumerate(environments):
            data = frame[(frame["variant"] == variant) & (frame["environment"] == environment)].sort_values("iterations")
            error = np.sqrt(data["frequency"] * (1 - data["frequency"]) / shots)
            offset = (index - (len(environments) - 1) / 2) * 0.08
            axis.errorbar(
                data["iterations"] + offset, data["frequency"], yerr=1.96 * error, fmt=markers[index % len(markers)],
                color=f"C{index}", ms=5, capsize=2, label=environment,
            )
        uniform = float(expected["uniform"].iloc[0])
        axis.axhline(uniform, color="grey", lw=0.8, ls=":", label="uniform baseline 1/N")
        axis.set_title(titles.get(variant, variant))
        axis.set_xlabel("Grover iterations")
        axis.set_xticks(sorted(expected["iterations"].unique()))
        axis.set_ylim(0, 1.05)
        axis.grid(alpha=0.3)
    axes[0][0].set_ylabel("probability of measuring the optimum")
    handles, labels = axes[0][-1].get_legend_handles_labels()
    figure.legend(handles, labels, fontsize=8, loc="lower center", ncol=len(labels), frameon=False, bbox_to_anchor=(0.5, -0.02))
    figure.tight_layout(rect=(0, 0.07, 1, 1))
    if path is not None:
        figure.savefig(path, bbox_inches="tight")
    return figure


def plot_counts(
    frame: pd.DataFrame,
    optimum: str,
    feasible: set[str] | None = None,
    titles: dict | None = None,
    path: Path | str | None = None,
) -> plt.Figure:
    titles = titles or {}
    panels = list(dict.fromkeys(frame["panel"]))
    environments = list(dict.fromkeys(frame["environment"]))
    figure, axes = plt.subplots(1, len(panels), figsize=(5.2 * len(panels), 3.8), sharey=True, squeeze=False)
    width = 0.8 / max(len(environments), 1)
    for axis, panel in zip(axes[0], panels):
        data = frame[frame["panel"] == panel]
        states = sorted(data["state"].unique(), key=lambda state: (state.count("1"), state))
        positions = np.arange(len(states))
        for index, environment in enumerate(environments):
            values = data[data["environment"] == environment].set_index("state").reindex(states)["frequency"].fillna(0)
            bars = axis.bar(positions + index * width, values, width, color=f"C{index}", label=environment)
            for bar, state in zip(bars, states):
                if feasible is not None and state not in feasible:
                    bar.set_hatch("//")
        axis.set_xticks(positions + width * (len(environments) - 1) / 2)
        axis.set_xticklabels([f"{state}*" if state == optimum else state for state in states], rotation=45)
        axis.set_title(titles.get(panel, panel))
        axis.set_xlabel("measured interdiction x (arc order; * optimum)")
        axis.grid(alpha=0.3, axis="y")
    axes[0][0].set_ylabel("relative frequency")
    axes[0][-1].legend(fontsize=8)
    figure.tight_layout()
    if path is not None:
        figure.savefig(path, bbox_inches="tight")
    return figure


def layered_positions(instance, end_gap: float = 1.0) -> dict:
    width = instance.generator_params.get("width")
    layers = instance.generator_params.get("layers")
    middle = (width - 1) / 2
    positions = {instance.s: (1.0 - end_gap, middle), instance.t: (layers + end_gap, middle)}
    for node in range(1, instance.n - 1):
        layer, slot = divmod(node - 1, width)
        positions[node] = (layer + 1.0, float(width - 1 - slot))
    return positions


def network_label_fractions(
    instance, positions: dict, label_pos: float = 0.3, steep_label_pos: float = 0.2, steep_rise: float = 2.0
) -> list[float]:
    fractions = []
    for i, j in instance.arcs.tolist():
        if i == instance.s or j == instance.t:
            fractions.append(0.5)
        elif abs(positions[j][1] - positions[i][1]) >= steep_rise:
            fractions.append(steep_label_pos)
        else:
            fractions.append(label_pos)
    return fractions


def network_label_positions(instance, positions: dict, **fractions) -> list[tuple[float, float]]:
    points = []
    for (i, j), fraction in zip(instance.arcs.tolist(), network_label_fractions(instance, positions, **fractions)):
        (x0, y0), (x1, y1) = positions[i], positions[j]
        points.append((x0 + fraction * (x1 - x0), y0 + fraction * (y1 - y0)))
    return points


def write_network_tikz(
    instance,
    interdicted: np.ndarray | None = None,
    path: Path | str | None = None,
    positions: dict | None = None,
    x_scale: float = 2.4,
    y_scale: float = 1.9,
    label_pos: float = 0.3,
    steep_label_pos: float = 0.2,
) -> str:
    if positions is None:
        positions = layered_positions(instance, end_gap=0.65)
    interdicted = np.zeros(instance.m, dtype=bool) if interdicted is None else np.asarray(interdicted, dtype=bool)
    names = {node: "s" if node == instance.s else ("t" if node == instance.t else f"v{node}") for node in positions}
    texts = {node: "$s$" if node == instance.s else ("$t$" if node == instance.t else str(node)) for node in positions}
    lines = [
        "\\begin{tikzpicture}[",
        "  font=\\footnotesize,",
        "  vertex/.style={circle, draw=black, line width=0.4pt, fill=white, inner sep=0pt, minimum size=4.4mm},",
        "  arc/.style={draw=black, line width=0.45pt, -{Stealth[length=1.6mm, width=1.1mm]}},",
        "  removed/.style={arc, draw=qaccent, line width=0.8pt, dash pattern=on 3pt off 1.5pt},",
        "  capacity/.style={fill=white, inner sep=0.6pt, font=\\scriptsize},",
        "]",
    ]
    for node in sorted(positions):
        x, y = positions[node]
        lines.append(f"\\node[vertex] ({names[node]}) at ({x * x_scale:.3f},{y * y_scale:.3f}) {{{texts[node]}}};")
    fractions = network_label_fractions(instance, positions, label_pos=label_pos, steep_label_pos=steep_label_pos)
    for (i, j), capacity, removed, fraction in zip(
        instance.arcs.tolist(), instance.capacity.tolist(), interdicted.tolist(), fractions
    ):
        style = "capacity, text=qaccent" if removed else "capacity"
        lines.append(
            f"\\draw[{'removed' if removed else 'arc'}] ({names[i]}) -- "
            f"node[{style}, pos={fraction:g}] {{{capacity}}} ({names[j]});"
        )
    lines.append("\\end{tikzpicture}")
    text = "\n".join(lines) + "\n"
    if path is not None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(text)
    return text


# Figures of the paper (Figs. 2 to 4). They are drawn at their printed size, the column (252 pt) or the text
# width (516 pt) of IEEEtran, with 8 pt text (\footnotesize), so LaTeX includes them without scaling. The serif
# and monospace fonts ship with matplotlib, which keeps the PDFs identical across machines.
POINT = 1 / 72.27
COLUMN_WIDTH = 252 * POINT
TEXT_WIDTH = 516 * POINT
ACCENT = "#1F4E79"
GRAY = (0.55, 0.55, 0.55)
DOTTED = (0, (1, 1.5))
DASHED = (0, (3, 2))
ARTICLE_STYLE = {
    "font.family": "serif",
    "font.serif": ["STIXGeneral"],
    "font.monospace": ["DejaVu Sans Mono"],
    "mathtext.fontset": "stix",
    "font.size": 8,
    "axes.titlesize": 8,
    "axes.labelsize": 8,
    "legend.fontsize": 8,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "axes.linewidth": 0.4,
    "axes.labelpad": 3,
    "axes.titlepad": 3,
    "xtick.major.width": 0.4,
    "ytick.major.width": 0.4,
    "xtick.major.size": 2.5,
    "ytick.major.size": 2.5,
    "xtick.major.pad": 2.5,
    "ytick.major.pad": 2.5,
    "xtick.direction": "out",
    "ytick.direction": "out",
    "lines.linewidth": 0.6,
    "lines.markeredgewidth": 0.5,
    "errorbar.capsize": 1.2,
    "pdf.fonttype": 42,
    "svg.fonttype": "path",
    "svg.hashsalt": "qmfnip",
}


def _mark(marker: str, size: float, color, fill) -> dict:
    return {"marker": marker, "markersize": size, "markeredgecolor": color, "markerfacecolor": fill}


SCALING_SERIES = {
    "random_order": {"label": "random-order search", "color": "black", "mark": _mark("s", 2.6, "black", "white")},
    "durr_hoyer": {"label": "minimum finding", "color": ACCENT, "mark": _mark("o", 2.6, ACCENT, ACCENT)},
}
RESOURCE_SERIES = {
    "arithmetic_oracle": {"label": "arithmetic oracle", "color": ACCENT, "mark": _mark("o", 2.6, ACCENT, ACCENT)},
    "truth_table_oracle": {"label": "truth table", "color": "black", "mark": _mark("s", 2.6, "black", "white")},
    "dicke_preparation": {"label": "$A_k$", "color": GRAY, "mark": _mark("^", 3.2, GRAY, "none")},
}
RESOURCE_LABEL_POSITION = {"arithmetic_oracle": 0.45, "truth_table_oracle": 0.27}
AMPLIFICATION_SERIES = {
    "ideal": {"label": "ideal simulator", "color": GRAY, "mark": _mark("o", 3.2, GRAY, "white"), "shift": -0.15},
    "fake_fez": {"label": "FakeFez", "color": "black", "mark": _mark("s", 3.0, "black", "white"), "shift": 0.0},
    "ibm": {"label": "ibm_fez", "color": ACCENT, "mark": _mark("^", 4.0, ACCENT, ACCENT), "shift": 0.15},
}
MONOSPACE_LABELS = {"FakeFez", "ibm_fez"}


def _article_axes(figure: plt.Figure, left: float, bottom: float, width: float, height: float) -> plt.Axes:
    """Axes placed in inches, so the drawing area does not depend on the length of the tick labels."""
    figure_width, figure_height = figure.get_size_inches()
    axis = figure.add_axes((left / figure_width, bottom / figure_height, width / figure_width, height / figure_height))
    axis.tick_params(which="both", top=False, right=False)
    axis.xaxis.set_minor_locator(NullLocator())
    axis.yaxis.set_minor_locator(NullLocator())
    return axis


def _decades(axis: plt.Axes, which: str, first: int, last: int) -> None:
    target = axis.xaxis if which == "x" else axis.yaxis
    target.set_major_locator(FixedLocator([10.0**power for power in range(first, last + 1)]))
    target.set_major_formatter(LogFormatterSciNotation())
    target.set_minor_locator(NullLocator())


def _label_on_line(axis: plt.Axes, start, end, fraction: float, text: str, above: bool, gap: float, color) -> None:
    """Writes text parallel to the segment start-end, which is straight on the axes' scales, at a fraction of its
    length and gap points above or below it, as pgfplots does with node[pos, sloped]."""
    a, b = axis.transData.transform(start), axis.transData.transform(end)
    point = axis.transData.inverted().transform(a + fraction * (b - a))
    angle = np.arctan2(*(b - a)[::-1])
    offset = (1 if above else -1) * gap * np.array([-np.sin(angle), np.cos(angle)])
    axis.annotate(
        text, point, xytext=offset, textcoords="offset points", rotation=np.degrees(angle), rotation_mode="anchor",
        ha="center", va="bottom" if above else "top", color=color,
    )


def _power_law(fit, span: np.ndarray) -> np.ndarray:
    return 10 ** fit["intercept"] * span ** fit["beta"]


def _save_article_figure(figure: plt.Figure, path: Path | str | None) -> None:
    """Saves without the creation date, so that re-running the notebook rewrites identical files."""
    if path is None:
        return
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    metadata = {".pdf": {"CreationDate": None}, ".svg": {"Date": None}}.get(path.suffix)
    figure.savefig(path, metadata=metadata)


def figure_scaling(
    frame: pd.DataFrame,
    fits: pd.DataFrame,
    path: Path | str | None = None,
    x: str = "N",
    y: str = "mean_cost",
    by: str = "solver",
) -> plt.Figure:
    """Fig. 2: mean cost to the optimum per instance against N, with the least-squares fits and the line N."""
    with plt.rc_context(ARTICLE_STYLE):
        figure = plt.figure(figsize=(COLUMN_WIDTH, 2.09))
        axis = _article_axes(figure, left=0.52, bottom=0.43, width=2.73, height=1.6)
        axis.set_xscale("log")
        axis.set_yscale("log")
        axis.set_xlim(5, 2.5e6)
        axis.set_ylim(1, 2.5e6)
        _decades(axis, "x", 1, 6)
        _decades(axis, "y", 0, 6)
        span = np.array([frame[x].min(), frame[x].max()], dtype=float)
        axis.plot(span, span, color=GRAY, linestyle=DOTTED, label="N")
        axis.annotate("$N$", (span[-1], span[-1]), xytext=(2.5, 0), textcoords="offset points", va="center", color=GRAY)
        for solver, style in SCALING_SERIES.items():
            line = _power_law(fits[fits[by] == solver].iloc[0], span)
            axis.plot(span, line, color=style["color"], label=f"fit {solver}")
            ends = (span[0], line[0]), (span[1], line[1])
            _label_on_line(axis, *ends, 0.8, style["label"], above=False, gap=3.5, color=style["color"])
        for solver, style in SCALING_SERIES.items():
            points = frame[frame[by] == solver].sort_values(x)
            axis.plot(points[x], points[y], linestyle="none", label=solver, **style["mark"])
        axis.set_xlabel("Number of feasible plans $N$")
        axis.set_ylabel("Mean cost to the optimum")
        _save_article_figure(figure, path)
    return figure


def figure_resources(
    frame: pd.DataFrame, fits: pd.DataFrame, path: Path | str | None = None, x: str = "m", y: str = "two_qubit_gates"
) -> plt.Figure:
    """Fig. 3: logical two-qubit gates of the preparation and the two oracles against m, with the power-law fits
    of the oracles drawn over the range of m that each fit used."""
    with plt.rc_context(ARTICLE_STYLE):
        figure = plt.figure(figsize=(COLUMN_WIDTH, 2.09))
        axis = _article_axes(figure, left=0.52, bottom=0.43, width=2.73, height=1.6)
        axis.set_xscale("log")
        axis.set_yscale("log")
        axis.set_xlim(2.5, 110)
        axis.set_ylim(3, 1.5e5)
        axis.xaxis.set_major_locator(FixedLocator([3, 10, 30, 70]))
        axis.xaxis.set_major_formatter(FixedFormatter(["3", "10", "30", "70"]))
        axis.xaxis.set_minor_locator(NullLocator())
        _decades(axis, "y", 1, 5)
        for series, position in RESOURCE_LABEL_POSITION.items():
            style = RESOURCE_SERIES[series]
            fit = fits[(fits["series"] == series) & (fits["y"] == y)].iloc[0]
            span = np.array([fit[f"{x}_min"], fit[f"{x}_max"]], dtype=float)
            line = _power_law(fit, span)
            axis.plot(span, line, color=style["color"], label=f"fit {series}")
            ends = (span[0], line[0]), (span[1], line[1])
            _label_on_line(axis, *ends, position, style["label"], above=True, gap=2.5, color=style["color"])
        for series, style in RESOURCE_SERIES.items():
            points = frame[frame["circuit"] == series].sort_values([x, "k"])
            axis.plot(points[x], points[y], linestyle="none", label=series, **style["mark"])
        dicke = frame[frame["circuit"] == "dicke_preparation"].sort_values([x, "k"]).iloc[-1]
        label = RESOURCE_SERIES["dicke_preparation"]["label"]
        axis.annotate(label, (dicke[x], dicke[y]), xytext=(4, 0), textcoords="offset points", va="center", color=GRAY)
        axis.set_xlabel("Number of arcs $m$")
        axis.set_ylabel("Two-qubit gates (logical)")
        _save_article_figure(figure, path)
    return figure


def figure_amplification(
    frame: pd.DataFrame, uniform: dict, titles: dict, path: Path | str | None = None
) -> plt.Figure:
    """Fig. 4: frequency of the optimal plan against the Grover iterations, one panel per variant (the keys of
    titles), with the theory, the three environments (95% Wilson intervals) and the uniform baseline 1/N."""
    theory_style = {"color": "black", "linestyle": DASHED, "marker": "x", "markersize": 3.6, "markeredgewidth": 0.6}
    with plt.rc_context(ARTICLE_STYLE):
        figure = plt.figure(figsize=(TEXT_WIDTH, 2.08))
        width, gap, left = 3.12, 0.33, 0.52
        axes = [_article_axes(figure, left + i * (width + gap), 0.43, width, 1.27) for i in range(len(titles))]
        for axis, (variant, title) in zip(axes, titles.items()):
            data = frame[frame["variant"] == variant]
            theory = data.drop_duplicates("iterations").sort_values("iterations")
            axis.set_xlim(-0.4, 3.4)
            axis.set_ylim(0, 1.05)
            axis.set_xticks(theory["iterations"].tolist())
            axis.set_yticks([0, 0.25, 0.5, 0.75, 1])
            axis.set_yticklabels(["0", "0.25", "0.5", "0.75", "1"] if axis is axes[0] else [])
            axis.axhline(uniform[variant], color=GRAY, linewidth=0.5, linestyle=DOTTED, label="1/N")
            axis.plot(theory["iterations"], theory["theory"], label="theory", **theory_style)
            for environment, style in AMPLIFICATION_SERIES.items():
                rows = data[data["environment"] == environment].sort_values("iterations")
                low, high = rows["frequency"] - rows["wilson_low"], rows["wilson_high"] - rows["frequency"]
                axis.errorbar(
                    rows["iterations"] + style["shift"], rows["frequency"], yerr=np.vstack([low, high]).clip(min=0),
                    linestyle="none", color=style["color"], elinewidth=0.4, capthick=0.4, label=environment,
                    **style["mark"],
                )
            axis.set_title(title)
            axis.set_xlabel("Grover iterations $j$")
        axes[0].set_ylabel("Frequency of the optimum")
        handles = [Line2D([], [], **theory_style)]
        handles += [Line2D([], [], linestyle="none", **style["mark"]) for style in AMPLIFICATION_SERIES.values()]
        handles += [Line2D([], [], color=GRAY, linewidth=0.5, linestyle=DOTTED)]
        labels = ["theory", *(style["label"] for style in AMPLIFICATION_SERIES.values()), "$1/N$"]
        legend = figure.legend(
            handles, labels, loc="upper center", bbox_to_anchor=(0.5, 1.0), ncol=len(labels), frameon=False,
            handlelength=2.2, handletextpad=0.5, columnspacing=1.6, borderaxespad=0.2,
        )
        for text in legend.get_texts():
            if text.get_text() in MONOSPACE_LABELS:
                text.set_fontfamily("monospace")
                text.set_fontsize(7)
        _save_article_figure(figure, path)
    return figure

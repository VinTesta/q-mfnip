import itertools
import math

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from qmfnip.grover import search_space
from qmfnip.instances import generate_layered
from qmfnip.plots import (
    COLUMN_WIDTH,
    TEXT_WIDTH,
    figure_amplification,
    figure_resources,
    figure_scaling,
    layered_positions,
    network_label_positions,
    write_network_tikz,
)


def test_network_tikz_draws_every_arc_and_separates_labels(tmp_path):
    instance = generate_layered(3, 0, budget=2, cost_range=(1, 1))
    space = search_space(instance)
    plan = space.interdictions[space.optimal_indices[0]]
    path = tmp_path / "network.tex"
    text = write_network_tikz(instance, plan, path)
    assert path.read_text() == text
    assert text.startswith("\\begin{tikzpicture}") and text.rstrip().endswith("\\end{tikzpicture}")
    assert text.count("\\draw[arc]") + text.count("\\draw[removed]") == instance.m
    assert text.count("\\draw[removed]") == int(plan.sum())
    assert text.count("text=qaccent") == int(plan.sum())
    assert text.count("node[capacity") == instance.m
    points = np.array(network_label_positions(instance, layered_positions(instance, end_gap=0.65))) * (2.4, 1.9)
    assert min(math.dist(a, b) for a, b in itertools.combinations(points, 2)) >= 0.3


def _lines(axis) -> dict:
    return {
        line.get_label(): (np.asarray(line.get_xdata(), float), np.asarray(line.get_ydata(), float))
        for line in axis.get_lines()
    }


def test_figure_scaling_draws_points_fits_and_reference_line_at_column_width(tmp_path):
    frame = pd.DataFrame(
        {
            "solver": ["durr_hoyer", "random_order", "enumeration"] * 2,
            "N": [10, 10, 10, 1000, 1000, 1000],
            "mean_cost": [3.0, 6.0, 10.0, 30.0, 600.0, 1000.0],
        }
    )
    fits = pd.DataFrame({"solver": ["durr_hoyer", "random_order"], "beta": [0.5, 1.0], "intercept": [0.0, -0.2]})
    path = tmp_path / "fig_scaling.pdf"
    figure = figure_scaling(frame, fits, path)
    (axis,) = figure.axes
    lines = _lines(axis)
    assert axis.get_xscale() == axis.get_yscale() == "log"
    assert lines["durr_hoyer"][1].tolist() == [3.0, 30.0]
    assert lines["random_order"][1].tolist() == [6.0, 600.0]
    assert "enumeration" not in lines
    assert np.allclose(lines["fit durr_hoyer"][1], [10**0.5, 10**1.5])
    assert np.allclose(lines["fit random_order"][1], 10**-0.2 * np.array([10, 1000]))
    assert lines["N"][1].tolist() == [10, 1000]
    assert np.allclose(figure.get_size_inches()[0], COLUMN_WIDTH)
    assert path.read_bytes().startswith(b"%PDF")
    plt.close(figure)


def test_figure_resources_draws_fits_over_their_own_range():
    frame = pd.DataFrame(
        {
            "circuit": ["arithmetic_oracle", "truth_table_oracle", "dicke_preparation"] * 2,
            "m": [3, 3, 3, 40, 40, 40],
            "k": [1] * 6,
            "two_qubit_gates": [700, 6, 8, 16000, 9000, 156],
        }
    )
    fits = pd.DataFrame(
        {
            "series": ["arithmetic_oracle", "truth_table_oracle", "arithmetic_oracle"],
            "y": ["two_qubit_gates", "two_qubit_gates", "logical_qubits"],
            "beta": [1.2, 2.8, 0.8],
            "intercept": [2.2, -0.4, 0.8],
            "m_min": [3, 3, 3],
            "m_max": [70, 40, 70],
        }
    )
    figure = figure_resources(frame, fits)
    lines = _lines(figure.axes[0])
    assert lines["fit arithmetic_oracle"][0].tolist() == [3, 70]
    assert np.allclose(lines["fit arithmetic_oracle"][1], 10**2.2 * np.array([3, 70]) ** 1.2)
    assert lines["fit truth_table_oracle"][0].tolist() == [3, 40]
    assert lines["dicke_preparation"][1].tolist() == [8, 156]
    plt.close(figure)


def test_figure_amplification_has_one_panel_per_variant_with_wilson_error_bars():
    rows = []
    for variant, theory in (("interface", [0.25, 1.0]), ("hypercube", [0.125, 0.78])):
        for environment, factor in (("ideal", 1.0), ("fake_fez", 0.9), ("ibm", 0.8)):
            for iterations, probability in enumerate(theory):
                frequency = probability * factor
                rows.append(
                    {
                        "environment": environment, "variant": variant, "iterations": iterations, "theory": probability,
                        "frequency": frequency, "wilson_low": frequency - 0.01, "wilson_high": frequency + 0.02,
                    }
                )
    frame = pd.DataFrame(rows)
    titles = {"interface": "interface", "hypercube": "hypercube"}
    figure = figure_amplification(frame, {"interface": 0.25, "hypercube": 0.125}, titles)
    assert [axis.get_title() for axis in figure.axes] == ["interface", "hypercube"]
    assert np.allclose(figure.get_size_inches()[0], TEXT_WIDTH)
    hypercube = figure.axes[1]
    assert _lines(hypercube)["theory"][1].tolist() == [0.125, 0.78]
    assert _lines(hypercube)["1/N"][1].tolist() == [0.125, 0.125]
    containers = {container.get_label(): container for container in hypercube.containers}
    assert set(containers) == {"ideal", "fake_fez", "ibm"}
    ibm = containers["ibm"]
    assert np.allclose(ibm.lines[0].get_xdata(), [0.15, 1.15])
    low, high = (np.array([segment[end][1] for segment in ibm.lines[2][0].get_segments()]) for end in (0, 1))
    assert np.allclose(low, [0.1 - 0.01, 0.624 - 0.01]) and np.allclose(high, [0.1 + 0.02, 0.624 + 0.02])
    legend = [text.get_text() for text in figure.legends[0].get_texts()]
    assert legend == ["theory", "ideal simulator", "FakeFez", "ibm_fez", "$1/N$"]
    plt.close(figure)


def test_article_figures_are_byte_identical_across_runs(tmp_path):
    frame = pd.DataFrame(
        {"solver": ["durr_hoyer", "random_order"] * 2, "N": [10, 10, 1000, 1000], "mean_cost": [3.0, 6.0, 30.0, 600.0]}
    )
    fits = pd.DataFrame({"solver": ["durr_hoyer", "random_order"], "beta": [0.5, 1.0], "intercept": [0.0, -0.2]})
    for name in ("a.pdf", "b.pdf"):
        plt.close(figure_scaling(frame, fits, tmp_path / name))
    assert (tmp_path / "a.pdf").read_bytes() == (tmp_path / "b.pdf").read_bytes()

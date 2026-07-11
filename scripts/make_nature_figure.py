from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.sans-serif"] = ["Arial", "DejaVu Sans", "Liberation Sans"]
plt.rcParams["svg.fonttype"] = "none"

mpl.rcParams.update(
    {
        "pdf.fonttype": 42,
        "font.size": 7,
        "axes.spines.right": False,
        "axes.spines.top": False,
        "axes.linewidth": 0.8,
        "axes.labelsize": 7,
        "xtick.labelsize": 6,
        "ytick.labelsize": 6,
        "legend.fontsize": 6,
        "legend.frameon": False,
        "figure.dpi": 150,
    }
)


ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "outputs" / "simulated_cell_response_data.csv"
FIG_DIR = ROOT / "figures"
BASE = FIG_DIR / "fig1_simulated_cell_response"

GROUP_ORDER = ["Control", "LowDose", "MidDose", "HighDose"]
GROUP_LABELS = {
    "Control": "Control",
    "LowDose": "1 uM",
    "MidDose": "5 uM",
    "HighDose": "10 uM",
}
COLORS = {
    "Control": "#4D4D4D",
    "LowDose": "#78A8C8",
    "MidDose": "#D89B69",
    "HighDose": "#B64342",
}


def sem(series):
    values = np.asarray(series, dtype=float)
    return values.std(ddof=1) / np.sqrt(len(values))


def add_panel_label(ax, label):
    ax.text(
        -0.18,
        1.08,
        label,
        transform=ax.transAxes,
        fontsize=8,
        fontweight="bold",
        ha="left",
        va="bottom",
    )


def clean_axis(ax):
    ax.grid(axis="y", color="#E6E6E6", linewidth=0.6)
    ax.tick_params(axis="both", length=2.5, width=0.7, color="#4D4D4D")


def p_label(pvalue):
    if pvalue < 0.001:
        return "P < 0.001"
    if pvalue < 0.01:
        return "P < 0.01"
    if pvalue < 0.05:
        return "P < 0.05"
    return f"P = {pvalue:.2f}"


def plot_time_trend(ax, df):
    summary = (
        df.groupby(["group", "time_h"], observed=True)["viability_percent"]
        .agg(mean="mean", sem=sem, n="count")
        .reset_index()
    )

    for group in GROUP_ORDER:
        part = summary[summary["group"] == group]
        ax.errorbar(
            part["time_h"],
            part["mean"],
            yerr=part["sem"],
            color=COLORS[group],
            marker="o",
            markersize=3.5,
            linewidth=1.6,
            elinewidth=0.8,
            capsize=2,
            label=GROUP_LABELS[group],
        )

    ax.set_xlabel("Time after treatment (h)")
    ax.set_ylabel("Cell viability (%)")
    ax.set_xlim(-2, 74)
    ax.set_ylim(58, 104)
    ax.set_xticks([0, 12, 24, 48, 72])
    clean_axis(ax)
    ax.legend(title="Dose", title_fontsize=6, loc="lower left", bbox_to_anchor=(0.01, 0.01))
    add_panel_label(ax, "a")


def plot_endpoint_marker(ax, df):
    endpoint = df[df["time_h"] == 72].copy()
    positions = np.arange(len(GROUP_ORDER))
    means = endpoint.groupby("group", observed=True)["marker_expression_au"].mean().reindex(GROUP_ORDER)
    errors = endpoint.groupby("group", observed=True)["marker_expression_au"].agg(sem).reindex(GROUP_ORDER)

    ax.bar(
        positions,
        means,
        yerr=errors,
        color=[COLORS[g] for g in GROUP_ORDER],
        edgecolor="#272727",
        linewidth=0.7,
        error_kw={"elinewidth": 0.8, "capsize": 2, "capthick": 0.8},
        width=0.68,
    )

    rng = np.random.default_rng(7)
    for i, group in enumerate(GROUP_ORDER):
        values = endpoint.loc[endpoint["group"] == group, "marker_expression_au"].to_numpy()
        jitter = rng.normal(0, 0.045, len(values))
        ax.scatter(
            np.full(len(values), i) + jitter,
            values,
            s=12,
            facecolor="white",
            edgecolor="#272727",
            linewidth=0.45,
            zorder=3,
        )

    control = endpoint.loc[endpoint["group"] == "Control", "marker_expression_au"]
    high = endpoint.loc[endpoint["group"] == "HighDose", "marker_expression_au"]
    _, pvalue = stats.ttest_ind(high, control, equal_var=False)
    y = max(endpoint["marker_expression_au"]) + 0.23
    ax.plot([0, 0, 3, 3], [y - 0.04, y, y, y - 0.04], color="#272727", linewidth=0.8)
    ax.text(1.5, y + 0.04, p_label(pvalue), ha="center", va="bottom", fontsize=6)

    ax.set_xticks(positions)
    ax.set_xticklabels([GROUP_LABELS[g] for g in GROUP_ORDER], rotation=30, ha="right")
    ax.set_ylabel("Marker expression (a.u.)")
    ax.set_ylim(0.6, y + 0.35)
    clean_axis(ax)
    add_panel_label(ax, "b")


def plot_cytokine_heatmap(ax, df):
    pivot = (
        df.groupby(["group", "time_h"], observed=True)["cytokine_pg_mL"]
        .mean()
        .unstack("time_h")
        .reindex(GROUP_ORDER)
    )
    matrix = pivot.to_numpy()
    im = ax.imshow(matrix, aspect="auto", cmap="YlOrRd", vmin=20, vmax=210)

    ax.set_xticks(np.arange(len(pivot.columns)))
    ax.set_xticklabels([str(int(x)) for x in pivot.columns])
    ax.set_yticks(np.arange(len(GROUP_ORDER)))
    ax.set_yticklabels([GROUP_LABELS[g] for g in GROUP_ORDER])
    ax.set_xlabel("Time after treatment (h)")
    ax.set_title("Mean cytokine release", fontsize=7, pad=4)

    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            value = matrix[i, j]
            ax.text(
                j,
                i,
                f"{value:.0f}",
                ha="center",
                va="center",
                fontsize=5.5,
                color="white" if value > 125 else "#272727",
            )

    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(length=0)
    cbar = ax.figure.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("pg mL$^{-1}$", fontsize=6)
    cbar.ax.tick_params(labelsize=5.5, length=2)
    add_panel_label(ax, "c")


def write_source_data(summary_path, df):
    trend = (
        df.groupby(["group", "time_h"], observed=True)
        .agg(
            viability_mean=("viability_percent", "mean"),
            viability_sem=("viability_percent", sem),
            marker_mean=("marker_expression_au", "mean"),
            cytokine_mean=("cytokine_pg_mL", "mean"),
            n=("sample_id", "count"),
        )
        .reset_index()
    )
    trend.to_csv(summary_path, index=False)


def write_qa_note(note_path, df):
    endpoint = df[df["time_h"] == 72]
    control = endpoint.loc[endpoint["group"] == "Control", "marker_expression_au"]
    high = endpoint.loc[endpoint["group"] == "HighDose", "marker_expression_au"]
    _, pvalue = stats.ttest_ind(high, control, equal_var=False)
    text = f"""Core conclusion:
Dose and exposure time jointly intensify the simulated cell response, with declining viability and increased marker/cytokine readouts.

Figure archetype:
Quantitative grid with one hero trend panel and two supporting endpoint/overview panels.

Backend:
Python only; matplotlib generated all previews and exports.

Final size:
Double-column manuscript figure, 183 mm x 118 mm.

Panel map:
a: Viability over time, mean +/- SEM, n = 12 per group-time point.
b: Endpoint marker expression at 72 h with individual observations, mean +/- SEM, n = 12 per group.
c: Mean cytokine release heatmap across dose and time.

Statistics:
Panel b shows Welch two-sided t-test, HighDose vs Control at 72 h: {p_label(pvalue)}.
Biological repeat proxy: batch; technical repeat proxy: replicate within batch in the simulated dataset.

Source data:
Raw source CSV: outputs/simulated_cell_response_data.csv
Figure source summary: figures/fig1_source_summary.csv

Reviewer risk:
The dataset is simulated and should be labelled as such in any manuscript or presentation.
The single displayed P value is illustrative and not a substitute for a pre-specified analysis plan.
"""
    note_path.write_text(text, encoding="utf-8")


def main():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(DATA_PATH)
    df["group"] = pd.Categorical(df["group"], categories=GROUP_ORDER, ordered=True)

    width_in = 183 / 25.4
    height_in = 118 / 25.4
    fig = plt.figure(figsize=(width_in, height_in), constrained_layout=True)
    grid = fig.add_gridspec(2, 2, width_ratios=[1.45, 1], height_ratios=[1, 1])

    ax_a = fig.add_subplot(grid[:, 0])
    ax_b = fig.add_subplot(grid[0, 1])
    ax_c = fig.add_subplot(grid[1, 1])

    plot_time_trend(ax_a, df)
    plot_endpoint_marker(ax_b, df)
    plot_cytokine_heatmap(ax_c, df)

    for suffix, kwargs in {
        ".svg": {},
        ".pdf": {},
        ".tiff": {"dpi": 600},
        ".png": {"dpi": 300},
    }.items():
        fig.savefig(BASE.with_suffix(suffix), bbox_inches="tight", **kwargs)
    plt.close(fig)

    write_source_data(FIG_DIR / "fig1_source_summary.csv", df)
    write_qa_note(FIG_DIR / "fig1_qa_notes.txt", df)


if __name__ == "__main__":
    main()

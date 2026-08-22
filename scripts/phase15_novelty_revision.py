"""Build the audited analysis and multi-panel figures for the novelty revision.

The analysis remains country-level and descriptive. It does not estimate causal
effects or reinterpret candidate countries as transferable policy pathways.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import ListedColormap
from scipy.stats import kruskal, spearmanr, theilslopes


PROJECT = Path(__file__).resolve().parent.parent
OUTPUT = PROJECT / "reports/manuscript_package_v12_novelty_revision"
ANALYSIS = OUTPUT / "analysis"
FIGURES = OUTPUT / "figures"
TABLES = OUTPUT / "tables"

OBSERVATIONS = PROJECT / "data/processed/observations.csv"
METADATA = PROJECT / "data/processed/country_metadata.csv"
DERIVED = PROJECT / "reports/phase6_derived_metrics.csv"
MANUAL_AUDIT = PROJECT / "reports/phase7_manual_case_audit.csv"
POSITIVE_DEVIANCE = PROJECT / "reports/phase6_positive_deviance.csv"

U5 = "SH.DYN.MORT"
CO2_PC = "EN.GHG.CO2.PC.CE.AR5"
ENERGY_PC = "EG.USE.PCAP.KG.OE"
LIFE = "SP.DYN.LE00.IN"
CO2_TOTAL = "owid:annual-co2-emissions-per-country:Annual_CO_emissions"

PHENOTYPE_ORDER = [
    "Dual decline",
    "Carbon decline / energy rise",
    "Carbon rise / energy decline",
    "Dual rise",
]
PHENOTYPE_SHORT = {
    "Dual decline": "Dual\ndecline",
    "Carbon decline / energy rise": "CO2 down /\nenergy up",
    "Carbon rise / energy decline": "CO2 up /\nenergy down",
    "Dual rise": "Dual\nrise",
}
PHENOTYPE_COLORS = {
    "Dual decline": "#0072B2",
    "Carbon decline / energy rise": "#56B4E9",
    "Carbon rise / energy decline": "#E69F00",
    "Dual rise": "#CC79A7",
}
LEGACY_LABELS = {
    "low_pressure_child_survival_gain": "Low pressure",
    "pressure_intensive_child_survival_gain": "Pressure intensive",
    "transition_or_special_case": "Transition / special",
}
LEGACY_COLORS = ["#0072B2", "#CC79A7", "#7F7F7F"]

INDICATORS = {
    U5: "Under-5 mortality",
    CO2_PC: "Per-capita CO2e",
    ENERGY_PC: "Energy use per capita",
    LIFE: "Life expectancy",
    "NY.GDP.PCAP.PP.KD": "GDP per capita PPP",
    "SP.DYN.TFRT.IN": "Fertility rate",
    "EG.ELC.ACCS.ZS": "Electricity access",
    "EG.CFT.ACCS.ZS": "Clean cooking access",
    "SH.XPD.CHEX.PC.CD": "Health expenditure",
    "SL.TLF.CACT.FE.ZS": "Female labour participation",
    "SE.SEC.ENRR": "Secondary enrolment",
    "IT.NET.USER.ZS": "Internet use",
    CO2_TOTAL: "Annual total CO2",
}

CONTEXT_SPECS = [
    ("NY.GDP.PCAP.PP.KD", "GDP per capita PPP", 1990, 2023, "International dollars"),
    ("SP.DYN.TFRT.IN", "Fertility rate", 1990, 2023, "Births per woman"),
    ("EG.ELC.ACCS.ZS", "Electricity access", 2000, 2023, "Percentage points"),
    ("EG.CFT.ACCS.ZS", "Clean cooking access", 2000, 2023, "Percentage points"),
    ("SH.XPD.CHEX.PC.CD", "Health expenditure per capita", 2000, 2023, "Current US dollars"),
    ("SL.TLF.CACT.FE.ZS", "Female labour participation", 1990, 2023, "Percentage points"),
    ("SE.SEC.ENRR", "Secondary school enrolment", 2005, 2023, "Percentage points"),
    ("IT.NET.USER.ZS", "Internet use", 2000, 2023, "Percentage points"),
]

REGION_SHORT = {
    "East Asia & Pacific": "East Asia & Pacific",
    "Europe & Central Asia": "Europe & Central Asia",
    "Latin America & Caribbean": "Latin America & Caribbean",
    "Middle East, North Africa, Afghanistan & Pakistan": "MENA, Afghanistan & Pakistan",
    "North America": "North America",
    "South Asia": "South Asia",
    "Sub-Saharan Africa": "Sub-Saharan Africa",
}


def configure_style() -> None:
    mpl.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9,
            "axes.titlesize": 10.5,
            "axes.titleweight": "bold",
            "axes.labelsize": 9,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "legend.fontsize": 8,
            "figure.titlesize": 15,
            "figure.titleweight": "bold",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.color": "#D9D9D9",
            "grid.linewidth": 0.6,
            "grid.alpha": 0.65,
            "savefig.bbox": "tight",
        }
    )


def panel_label(
    ax: plt.Axes, letter: str, x: float = -0.12, y: float = 1.08
) -> None:
    ax.text(
        x,
        y,
        letter,
        transform=ax.transAxes,
        fontsize=12,
        fontweight="bold",
        ha="left",
        va="top",
    )


def indicator_matrix(observations: pd.DataFrame, indicator: str, codes: pd.Index) -> pd.DataFrame:
    subset = observations[
        observations["indicator_id"].eq(indicator)
        & observations["country_code"].isin(codes)
        & observations["year"].between(1990, 2023)
    ]
    return (
        subset.pivot_table(
            index="country_code", columns="year", values="value", aggfunc="first"
        )
        .reindex(codes)
        .sort_index(axis=1)
    )


def endpoint_change(matrix: pd.DataFrame, start: int, end: int) -> pd.Series:
    start_values = matrix[start] if start in matrix.columns else pd.Series(np.nan, index=matrix.index)
    end_values = matrix[end] if end in matrix.columns else pd.Series(np.nan, index=matrix.index)
    return end_values - start_values


def window_mean(matrix: pd.DataFrame, start: int, end: int, minimum: int = 3) -> pd.Series:
    columns = [year for year in range(start, end + 1) if year in matrix.columns]
    block = matrix.loc[:, columns]
    return block.mean(axis=1).where(block.count(axis=1).ge(minimum))


def joint_phenotype(carbon_change: pd.Series, energy_change: pd.Series) -> pd.Series:
    values = np.select(
        [
            carbon_change.le(0) & energy_change.le(0),
            carbon_change.le(0) & energy_change.gt(0),
            carbon_change.gt(0) & energy_change.le(0),
            carbon_change.gt(0) & energy_change.gt(0),
        ],
        PHENOTYPE_ORDER,
        default="Missing",
    )
    return pd.Series(values, index=carbon_change.index, dtype="object")


def theil_sen_slope(row: pd.Series) -> float:
    observed = row.dropna()
    if observed.size < 10:
        return math.nan
    return float(theilslopes(observed.to_numpy(), observed.index.to_numpy())[0])


def quantile_text(values: pd.Series, digits: int = 1) -> str:
    clean = values.dropna()
    if clean.empty:
        return "NA"
    q1, median, q3 = clean.quantile([0.25, 0.5, 0.75])
    return f"{median:.{digits}f} [{q1:.{digits}f}, {q3:.{digits}f}]"


def bh_adjust(p_values: pd.Series) -> pd.Series:
    values = p_values.to_numpy(dtype=float)
    order = np.argsort(values)
    adjusted = np.empty_like(values)
    running = 1.0
    for position in range(len(values) - 1, -1, -1):
        index = order[position]
        candidate = values[index] * len(values) / (position + 1)
        running = min(running, candidate)
        adjusted[index] = running
    return pd.Series(np.minimum(adjusted, 1.0), index=p_values.index)


def kruskal_summary(data: pd.DataFrame, value_column: str) -> tuple[float, float]:
    groups = [
        data.loc[data["phenotype"].eq(label), value_column].dropna().to_numpy()
        for label in PHENOTYPE_ORDER
    ]
    groups = [group for group in groups if group.size]
    if len(groups) < 2:
        return math.nan, math.nan
    statistic, p_value = kruskal(*groups)
    n = sum(group.size for group in groups)
    k = len(groups)
    epsilon_squared = max(0.0, (statistic - k + 1) / (n - k)) if n > k else math.nan
    return float(p_value), float(epsilon_squared)


def draw_boxplot(ax: plt.Axes, data: pd.DataFrame, value_column: str, ylabel: str) -> None:
    arrays = [
        data.loc[data["phenotype"].eq(label), value_column].dropna().to_numpy()
        for label in PHENOTYPE_ORDER
    ]
    result = ax.boxplot(
        arrays,
        tick_labels=[PHENOTYPE_SHORT[label] for label in PHENOTYPE_ORDER],
        patch_artist=True,
        showfliers=False,
        widths=0.62,
        medianprops={"color": "#222222", "linewidth": 1.5},
        whiskerprops={"color": "#666666"},
        capprops={"color": "#666666"},
    )
    for patch, label in zip(result["boxes"], PHENOTYPE_ORDER):
        patch.set_facecolor(PHENOTYPE_COLORS[label])
        patch.set_alpha(0.72)
        patch.set_edgecolor("#444444")
    ax.set_ylabel(ylabel)
    ax.tick_params(axis="x", rotation=0)


def add_legend(ax: plt.Axes, location: str = "best", ncol: int = 1) -> None:
    handles = [
        mpl.lines.Line2D(
            [0], [0], marker="o", linestyle="", markersize=6,
            color=PHENOTYPE_COLORS[label], label=label
        )
        for label in PHENOTYPE_ORDER
    ]
    ax.legend(handles=handles, loc=location, ncol=ncol, frameon=False)


def save_figure(fig: plt.Figure, stem: str) -> None:
    fig.savefig(FIGURES / f"{stem}.png", dpi=300, facecolor="white")
    fig.savefig(FIGURES / f"{stem}.pdf", facecolor="white")
    plt.close(fig)


def heatmap_counts(
    ax: plt.Axes,
    table: pd.DataFrame,
    title: str,
    xlabel: str = "",
    ylabel: str = "",
) -> None:
    matrix = table.to_numpy(dtype=float)
    image = ax.imshow(matrix, cmap="Blues", aspect="auto", vmin=0)
    threshold = matrix.max() * 0.55 if matrix.size else 0
    for row in range(matrix.shape[0]):
        for column in range(matrix.shape[1]):
            value = int(matrix[row, column])
            ax.text(
                column,
                row,
                str(value),
                ha="center",
                va="center",
                color="white" if value > threshold else "#222222",
                fontsize=8,
                fontweight="bold",
            )
    ax.set_xticks(range(table.shape[1]), table.columns, rotation=30, ha="right")
    ax.set_yticks(range(table.shape[0]), table.index)
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(False)
    ax.figure.colorbar(image, ax=ax, fraction=0.035, pad=0.02, label="Countries")


def build_analysis() -> dict[str, object]:
    ANALYSIS.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    TABLES.mkdir(parents=True, exist_ok=True)

    observations = pd.read_csv(OBSERVATIONS)
    metadata = pd.read_csv(METADATA)
    derived = pd.read_csv(DERIVED).set_index("country_code")
    derived["region"] = derived["region"].str.strip()
    codes = derived.index
    matrices = {
        indicator: indicator_matrix(observations, indicator, codes)
        for indicator in INDICATORS
    }

    country = derived[["country_name", "region", "income_group", "typology_v2"]].copy()
    country["under5_1990"] = matrices[U5][1990]
    country["under5_2023"] = matrices[U5][2023]
    country["under5_change"] = endpoint_change(matrices[U5], 1990, 2023)
    country["under5_gain"] = -country["under5_change"]
    country["under5_percent_gain"] = (
        country["under5_gain"] / country["under5_1990"].abs() * 100
    )
    country["co2_pc_1990"] = matrices[CO2_PC][1990]
    country["co2_pc_2023"] = matrices[CO2_PC][2023]
    country["co2_pc_change"] = endpoint_change(matrices[CO2_PC], 1990, 2023)
    country["energy_pc_1990"] = matrices[ENERGY_PC][1990]
    country["energy_pc_2023"] = matrices[ENERGY_PC][2023]
    country["energy_pc_change"] = endpoint_change(matrices[ENERGY_PC], 1990, 2023)
    country["life_1990"] = matrices[LIFE][1990]
    country["life_2023"] = matrices[LIFE][2023]
    country["life_change"] = endpoint_change(matrices[LIFE], 1990, 2023)
    country["total_co2_change"] = endpoint_change(matrices[CO2_TOTAL], 1990, 2023)
    country["phenotype"] = joint_phenotype(
        country["co2_pc_change"], country["energy_pc_change"]
    )

    carbon_average_change = (
        window_mean(matrices[CO2_PC], 2019, 2023)
        - window_mean(matrices[CO2_PC], 1990, 1994)
    )
    energy_average_change = (
        window_mean(matrices[ENERGY_PC], 2019, 2023)
        - window_mean(matrices[ENERGY_PC], 1990, 1994)
    )
    country["phenotype_5year_mean"] = joint_phenotype(
        carbon_average_change, energy_average_change
    )

    for start in [1995, 2000, 2005, 2010]:
        country[f"phenotype_{start}_2023"] = joint_phenotype(
            endpoint_change(matrices[CO2_PC], start, 2023),
            endpoint_change(matrices[ENERGY_PC], start, 2023),
        )

    slopes = pd.DataFrame(
        {
            "under5_slope": matrices[U5].apply(theil_sen_slope, axis=1),
            "co2_pc_slope": matrices[CO2_PC].apply(theil_sen_slope, axis=1),
            "energy_pc_slope": matrices[ENERGY_PC].apply(theil_sen_slope, axis=1),
            "life_slope": matrices[LIFE].apply(theil_sen_slope, axis=1),
        }
    )
    country = country.join(slopes)
    country["phenotype_theil_sen"] = joint_phenotype(
        country["co2_pc_slope"], country["energy_pc_slope"]
    )
    country["percap_total_carbon_direction_agree"] = np.sign(
        country["co2_pc_change"]
    ).eq(np.sign(country["total_co2_change"]))

    comparison_columns = [
        "phenotype_5year_mean",
        "phenotype_1995_2023",
        "phenotype_2000_2023",
        "phenotype_2005_2023",
        "phenotype_2010_2023",
        "phenotype_theil_sen",
    ]
    country["phenotype_stability_fraction"] = pd.concat(
        [country[column].eq(country["phenotype"]) for column in comparison_columns],
        axis=1,
    ).mean(axis=1)
    country.index.name = "country_code"
    country.reset_index().to_csv(ANALYSIS / "country_level_joint_phenotypes.csv", index=False)

    summary_rows: list[dict[str, object]] = []
    for label in PHENOTYPE_ORDER:
        subset = country[country["phenotype"].eq(label)]
        summary_rows.append(
            {
                "phenotype": label,
                "n_countries": int(subset.shape[0]),
                "under5_gain_median_iqr": quantile_text(subset["under5_gain"]),
                "under5_percent_gain_median_iqr": quantile_text(
                    subset["under5_percent_gain"]
                ),
                "co2_pc_change_median_iqr": quantile_text(subset["co2_pc_change"], 2),
                "energy_pc_change_median_iqr": quantile_text(
                    subset["energy_pc_change"], 1
                ),
                "life_change_median_iqr": quantile_text(subset["life_change"], 1),
                "stable_across_all_six_checks_n": int(
                    subset["phenotype_stability_fraction"].eq(1).sum()
                ),
            }
        )
    phenotype_summary = pd.DataFrame(summary_rows)
    phenotype_summary.to_csv(TABLES / "Table_1_joint_pressure_summary.csv", index=False)

    robustness_rows: list[dict[str, object]] = []
    definitions = [
        ("Five-year endpoint means", "1990-1994 vs 2019-2023", "phenotype_5year_mean"),
        ("Alternative endpoint window", "1995-2023", "phenotype_1995_2023"),
        ("Alternative endpoint window", "2000-2023", "phenotype_2000_2023"),
        ("Alternative endpoint window", "2005-2023", "phenotype_2005_2023"),
        ("Alternative endpoint window", "2010-2023", "phenotype_2010_2023"),
        ("Theil-Sen annual trend signs", "1990-2023", "phenotype_theil_sen"),
    ]
    for method, window, column in definitions:
        valid = country[column].ne("Missing")
        counts = country.loc[valid, column].value_counts()
        robustness_rows.append(
            {
                "method": method,
                "window": window,
                "n_countries": int(valid.sum()),
                "agreement_with_primary_percent": round(
                    country.loc[valid, column].eq(country.loc[valid, "phenotype"]).mean()
                    * 100,
                    1,
                ),
                **{
                    f"{label.lower().replace(' ', '_').replace('/', 'or')}_n": int(
                        counts.get(label, 0)
                    )
                    for label in PHENOTYPE_ORDER
                },
            }
        )
    robustness = pd.DataFrame(robustness_rows)
    robustness.to_csv(TABLES / "Table_2_robustness_summary.csv", index=False)

    context_country_frames: list[pd.DataFrame] = []
    context_summary_rows: list[dict[str, object]] = []
    context_test_rows: list[dict[str, object]] = []
    for indicator, label, start, end, unit in CONTEXT_SPECS:
        change = endpoint_change(matrices[indicator], start, end)
        frame = pd.DataFrame(
            {
                "phenotype": country["phenotype"],
                "indicator_id": indicator,
                "indicator": label,
                "start_year": start,
                "end_year": end,
                "unit": unit,
                "change": change,
            }
        )
        frame.index.name = "country_code"
        context_country_frames.append(frame.reset_index())
        for phenotype in PHENOTYPE_ORDER:
            values = frame.loc[frame["phenotype"].eq(phenotype), "change"]
            context_summary_rows.append(
                {
                    "indicator": label,
                    "window": f"{start}-{end}",
                    "unit": unit,
                    "phenotype": phenotype,
                    "n_countries": int(values.notna().sum()),
                    "change_median_iqr": quantile_text(values),
                }
            )
        p_value, epsilon_squared = kruskal_summary(frame, "change")
        context_test_rows.append(
            {
                "indicator": label,
                "window": f"{start}-{end}",
                "n_countries": int(frame["change"].notna().sum()),
                "kruskal_wallis_p": p_value,
                "epsilon_squared": epsilon_squared,
            }
        )
    context_country = pd.concat(context_country_frames, ignore_index=True)
    context_country.to_csv(ANALYSIS / "context_country_changes.csv", index=False)
    context_summary = pd.DataFrame(context_summary_rows)
    context_summary.to_csv(TABLES / "Table_3_context_summary.csv", index=False)
    context_tests = pd.DataFrame(context_test_rows)
    context_tests["bh_fdr_q"] = bh_adjust(context_tests["kruskal_wallis_p"])
    context_tests.to_csv(ANALYSIS / "context_nonparametric_tests.csv", index=False)

    manual = pd.read_csv(MANUAL_AUDIT).set_index("country_code")
    selected = manual[
        manual["include_as_main_example"].astype(bool)
        | manual["include_as_sensitivity_only"].astype(bool)
    ].copy()
    selected = selected.join(
        country[
            [
                "phenotype",
                "under5_gain",
                "co2_pc_change",
                "energy_pc_change",
                "phenotype_stability_fraction",
            ]
        ],
        how="left",
    )
    selected["suggested_use"] = np.where(
        selected["include_as_main_example"].astype(bool),
        "Main descriptive example",
        "Sensitivity or context only",
    )
    selected.reset_index()[
        [
            "country_code",
            "country_name",
            "phenotype",
            "under5_gain",
            "co2_pc_change",
            "energy_pc_change",
            "phenotype_stability_fraction",
            "likely_interpretation_risk",
            "suggested_use",
            "caveat_flags",
        ]
    ].to_csv(TABLES / "Table_4_audited_country_examples.csv", index=False)

    under5_test_p, under5_epsilon = kruskal_summary(country, "under5_gain")
    life_test_p, life_epsilon = kruskal_summary(country, "life_change")
    carbon_spearman = spearmanr(country["under5_gain"], country["co2_pc_change"])
    energy_spearman = spearmanr(country["under5_gain"], country["energy_pc_change"])
    association_summary = pd.DataFrame(
        [
            {
                "comparison": "Under-5 gain across four phenotypes",
                "method": "Kruskal-Wallis",
                "estimate": under5_epsilon,
                "estimate_name": "epsilon_squared",
                "p_value": under5_test_p,
            },
            {
                "comparison": "Life-expectancy gain across four phenotypes",
                "method": "Kruskal-Wallis",
                "estimate": life_epsilon,
                "estimate_name": "epsilon_squared",
                "p_value": life_test_p,
            },
            {
                "comparison": "Under-5 gain vs per-capita CO2e change",
                "method": "Spearman rank correlation",
                "estimate": float(carbon_spearman.statistic),
                "estimate_name": "rho",
                "p_value": float(carbon_spearman.pvalue),
            },
            {
                "comparison": "Under-5 gain vs energy-use change",
                "method": "Spearman rank correlation",
                "estimate": float(energy_spearman.statistic),
                "estimate_name": "rho",
                "p_value": float(energy_spearman.pvalue),
            },
        ]
    )
    association_summary.to_csv(ANALYSIS / "association_summary.csv", index=False)

    positive_deviance = pd.read_csv(POSITIVE_DEVIANCE).set_index("country_code")
    country = country.join(
        positive_deviance[["positive_deviance_score", "positive_deviance_type"]]
    )

    real_codes = metadata.loc[metadata["is_real_country"].eq(True), "country_code"]
    raw_matrices = {
        indicator: indicator_matrix(observations, indicator, pd.Index(real_codes))
        for indicator in [U5, CO2_PC, ENERGY_PC]
    }
    exact_coverage = {
        "Real-country metadata": int(len(real_codes)),
        "Under-5 endpoints": int(
            raw_matrices[U5][1990].notna().mul(raw_matrices[U5][2023].notna()).sum()
        ),
        "CO2e endpoints": int(
            raw_matrices[CO2_PC][1990]
            .notna()
            .mul(raw_matrices[CO2_PC][2023].notna())
            .sum()
        ),
        "Energy endpoints": int(
            raw_matrices[ENERGY_PC][1990]
            .notna()
            .mul(raw_matrices[ENERGY_PC][2023].notna())
            .sum()
        ),
        "Complete joint sample": int(country.shape[0]),
    }

    audit = {
        "analysis_window": "1990-2023",
        "primary_unit": "country",
        "primary_sample_n": int(country.shape[0]),
        "all_under5_improved": bool(country["under5_change"].lt(0).all()),
        "life_expectancy_improved_n": int(country["life_change"].gt(0).sum()),
        "phenotype_counts": {
            label: int(country["phenotype"].eq(label).sum()) for label in PHENOTYPE_ORDER
        },
        "five_year_mean_agreement_percent": float(
            country["phenotype_5year_mean"].eq(country["phenotype"]).mean() * 100
        ),
        "theil_sen_agreement_percent": float(
            country["phenotype_theil_sen"].eq(country["phenotype"]).mean() * 100
        ),
        "percap_total_carbon_direction_agreement_percent": float(
            country["percap_total_carbon_direction_agree"].mean() * 100
        ),
        "strictly_stable_across_six_checks_n": int(
            country["phenotype_stability_fraction"].eq(1).sum()
        ),
        "exact_endpoint_coverage": exact_coverage,
        "claim_boundary": (
            "Descriptive screening only; no causal inference, policy-effect estimate, "
            "or transferable pathway claim."
        ),
    }
    (ANALYSIS / "analysis_audit.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    return {
        "observations": observations,
        "metadata": metadata,
        "country": country,
        "matrices": matrices,
        "context_country": context_country,
        "context_tests": context_tests,
        "robustness": robustness,
        "exact_coverage": exact_coverage,
        "audit": audit,
    }


def build_figure_1(state: dict[str, object]) -> None:
    country: pd.DataFrame = state["country"]  # type: ignore[assignment]
    matrices: dict[str, pd.DataFrame] = state["matrices"]  # type: ignore[assignment]
    exact_coverage: dict[str, int] = state["exact_coverage"]  # type: ignore[assignment]

    fig, axes = plt.subplots(4, 2, figsize=(13.5, 17.5))
    fig.suptitle("Figure 1 | Audited study design, sample and classification", y=0.995)

    ax = axes[0, 0]
    ax.axis("off")
    steps = [
        (0.05, 0.72, "Public country-year data\nWorld Bank + OWID", "#E8F1F8"),
        (0.55, 0.72, "Observed 1990 and 2023\nendpoints; no interpolation", "#E8F1F8"),
        (0.05, 0.26, "Four sign-defined\ncarbon-energy patterns", "#F7E9F2"),
        (0.55, 0.26, "Windows, trends and metric\ncontrasts audited", "#F7E9F2"),
    ]
    for x, y, text, color in steps:
        ax.add_patch(
            mpl.patches.FancyBboxPatch(
                (x, y), 0.40, 0.20,
                boxstyle="round,pad=0.02,rounding_size=0.02",
                facecolor=color, edgecolor="#4D4D4D", linewidth=1.0,
                transform=ax.transAxes,
            )
        )
        ax.text(x + 0.20, y + 0.10, text, ha="center", va="center", transform=ax.transAxes)
    for start, end in [((0.45, 0.82), (0.55, 0.82)), ((0.25, 0.72), (0.25, 0.46)), ((0.75, 0.72), (0.75, 0.46)), ((0.45, 0.36), (0.55, 0.36))]:
        ax.annotate("", xy=end, xytext=start, xycoords=ax.transAxes, arrowprops={"arrowstyle": "->", "color": "#555555", "lw": 1.2})
    ax.set_title("Workflow and audit boundary")
    panel_label(ax, "A", -0.16, 1.13)

    ax = axes[0, 1]
    region_counts = country["region"].map(REGION_SHORT).value_counts().sort_values()
    ax.barh(region_counts.index, region_counts.values, color="#0072B2", alpha=0.78)
    for y, value in enumerate(region_counts.values):
        ax.text(value + 0.5, y, str(value), va="center", fontsize=8)
    ax.set_xlabel("Countries")
    ax.set_title("Sample by World Bank region")
    panel_label(ax, "B", -0.16, 1.13)

    ax = axes[1, 0]
    income_order = ["Low income", "Lower middle income", "Upper middle income", "High income"]
    income_counts = country["income_group"].value_counts().reindex(income_order)
    ax.bar(range(4), income_counts.values, color=["#56B4E9", "#0072B2", "#E69F00", "#CC79A7"], alpha=0.82)
    ax.set_xticks(range(4), ["Low", "Lower\nmiddle", "Upper\nmiddle", "High"])
    ax.set_ylabel("Countries")
    for x, value in enumerate(income_counts.values):
        ax.text(x, value + 1, str(int(value)), ha="center")
    ax.set_title("Sample by income group")
    panel_label(ax, "C", -0.16, 1.13)

    ax = axes[1, 1]
    legacy_order = list(LEGACY_LABELS)
    legacy_counts = country["typology_v2"].value_counts().reindex(legacy_order)
    ax.barh(
        [LEGACY_LABELS[label] for label in legacy_order],
        legacy_counts.values,
        color=LEGACY_COLORS,
        alpha=0.8,
    )
    for y, value in enumerate(legacy_counts.values):
        ax.text(value + 0.6, y, str(int(value)), va="center")
    ax.set_xlim(0, max(legacy_counts.values) * 1.16)
    ax.set_xlabel("Countries")
    ax.set_title("Legacy three-group result retained for continuity")
    panel_label(ax, "D", -0.16, 1.13)

    ax = axes[2, 0]
    matrix_counts = np.array(
        [
            [country["phenotype"].eq("Dual decline").sum(), country["phenotype"].eq("Carbon rise / energy decline").sum()],
            [country["phenotype"].eq("Carbon decline / energy rise").sum(), country["phenotype"].eq("Dual rise").sum()],
        ]
    )
    tile_colors = ListedColormap(
        [
            PHENOTYPE_COLORS["Dual decline"],
            PHENOTYPE_COLORS["Carbon rise / energy decline"],
            PHENOTYPE_COLORS["Carbon decline / energy rise"],
            PHENOTYPE_COLORS["Dual rise"],
        ]
    )
    ax.imshow(np.array([[0, 1], [2, 3]]), cmap=tile_colors, vmin=0, vmax=3)
    for row in range(2):
        for column in range(2):
            ax.text(column, row, f"n={matrix_counts[row, column]}", ha="center", va="center", fontsize=13, fontweight="bold", color="white")
    ax.set_xticks([0, 1], ["CO2e declines", "CO2e rises"])
    ax.set_yticks([0, 1], ["Energy declines", "Energy rises"])
    ax.set_title("Transparent sign-defined joint phenotype")
    ax.grid(False)
    panel_label(ax, "E", -0.16, 1.13)

    ax = axes[2, 1]
    coverage_names = list(exact_coverage)
    coverage_values = list(exact_coverage.values())
    ax.barh(coverage_names[::-1], coverage_values[::-1], color="#009E73", alpha=0.72)
    for y, value in enumerate(coverage_values[::-1]):
        ax.text(value + 2, y, str(value), va="center")
    ax.set_xlim(0, max(coverage_values) * 1.18)
    ax.set_xlabel("Country records")
    ax.set_title("Exact endpoint coverage and complete-case sample")
    panel_label(ax, "F", -0.16, 1.13)

    ax = axes[3, 0]
    positions = np.arange(len(PHENOTYPE_ORDER))
    for index, label in enumerate(PHENOTYPE_ORDER):
        subset = country[country["phenotype"].eq(label)]
        for year, column, offset, marker in [(1990, "under5_1990", -0.12, "o"), (2023, "under5_2023", 0.12, "s")]:
            values = subset[column].dropna()
            median = values.median()
            q1, q3 = values.quantile([0.25, 0.75])
            ax.errorbar(index + offset, median, yerr=[[median - q1], [q3 - median]], fmt=marker, color=PHENOTYPE_COLORS[label], capsize=4, markersize=6, label=str(year) if index == 0 else None)
        ax.plot([index - 0.12, index + 0.12], [subset["under5_1990"].median(), subset["under5_2023"].median()], color="#777777", lw=1)
    ax.set_xticks(positions, [PHENOTYPE_SHORT[label] for label in PHENOTYPE_ORDER])
    ax.set_ylabel("Deaths per 1,000 live births\nmedian and IQR")
    ax.set_yscale("log")
    ax.legend(frameon=False, title="Endpoint")
    ax.set_title("Under-5 mortality fell in all four pressure patterns")
    panel_label(ax, "G")

    ax = axes[3, 1]
    coverage_rows = []
    for indicator, label in INDICATORS.items():
        matrix = matrices[indicator]
        coverage_rows.append(
            [
                int(matrix.get(1990, pd.Series(index=matrix.index, dtype=float)).notna().sum()),
                int(matrix.get(2023, pd.Series(index=matrix.index, dtype=float)).notna().sum()),
                int(matrix.notna().any(axis=1).sum()),
            ]
        )
    coverage = np.asarray(coverage_rows)
    image = ax.imshow(coverage, cmap="Blues", aspect="auto", vmin=0, vmax=country.shape[0])
    for row in range(coverage.shape[0]):
        for column in range(coverage.shape[1]):
            value = coverage[row, column]
            ax.text(column, row, str(value), ha="center", va="center", fontsize=6.5, color="white" if value > 88 else "#222222")
    ax.set_xticks(range(3), ["1990", "2023", "Any year"])
    ax.set_yticks(range(len(INDICATORS)), list(INDICATORS.values()), fontsize=6.8)
    ax.set_title("Coverage within the 138-country analysis sample")
    ax.grid(False)
    fig.colorbar(image, ax=ax, fraction=0.035, pad=0.02, label="Countries")
    panel_label(ax, "H")

    fig.text(0.5, 0.003, "Four-pattern classification uses only the observed sign of per-capita CO2e and energy-use change. CO2e excludes LULUCF.", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=(0, 0.02, 1, 0.98), h_pad=2.4, w_pad=2.0)
    save_figure(fig, "Figure_1_design_sample_classification")


def build_figure_2(state: dict[str, object]) -> None:
    country: pd.DataFrame = state["country"]  # type: ignore[assignment]

    fig, axes = plt.subplots(4, 2, figsize=(13.5, 17.5))
    fig.suptitle("Figure 2 | Heterogeneity of child-survival gains and environmental pressure", y=0.995)

    ax = axes[0, 0]
    for label in PHENOTYPE_ORDER:
        subset = country[country["phenotype"].eq(label)]
        ax.scatter(subset["co2_pc_change"], subset["under5_gain"], s=25, alpha=0.72, color=PHENOTYPE_COLORS[label], edgecolor="white", linewidth=0.35)
    ax.axvline(0, color="#555555", lw=1)
    ax.set_xlabel("Change in per-capita CO2e (t per person)")
    ax.set_ylabel("Under-5 mortality reduction\n(deaths per 1,000)")
    ax.set_title("Child-survival gain versus carbon-pressure change")
    add_legend(ax, "upper right")
    panel_label(ax, "A")

    ax = axes[0, 1]
    for label in PHENOTYPE_ORDER:
        subset = country[country["phenotype"].eq(label)]
        ax.scatter(subset["energy_pc_change"], subset["under5_gain"], s=25, alpha=0.72, color=PHENOTYPE_COLORS[label], edgecolor="white", linewidth=0.35)
    ax.axvline(0, color="#555555", lw=1)
    ax.set_xscale("symlog", linthresh=100)
    ax.set_xlabel("Change in energy use per capita\n(kg oil equivalent; symmetric log scale)")
    ax.set_ylabel("Under-5 mortality reduction\n(deaths per 1,000)")
    ax.set_title("Child-survival gain versus energy-pressure change")
    panel_label(ax, "B")

    ax = axes[1, 0]
    for label in PHENOTYPE_ORDER:
        subset = country[country["phenotype"].eq(label)]
        ax.scatter(subset["co2_pc_change"], subset["energy_pc_change"], s=27, alpha=0.74, color=PHENOTYPE_COLORS[label], edgecolor="white", linewidth=0.35)
    ax.axhline(0, color="#555555", lw=1)
    ax.axvline(0, color="#555555", lw=1)
    ax.set_yscale("symlog", linthresh=100)
    ax.set_xlabel("Change in per-capita CO2e (t per person)")
    ax.set_ylabel("Change in energy use per capita\n(kg oil equivalent; symmetric log scale)")
    ax.set_title("Four observed carbon-energy sign combinations")
    panel_label(ax, "C")

    ax = axes[1, 1]
    counts = country["phenotype"].value_counts().reindex(PHENOTYPE_ORDER)
    bars = ax.bar(range(4), counts.values, color=[PHENOTYPE_COLORS[label] for label in PHENOTYPE_ORDER], alpha=0.82)
    ax.set_xticks(range(4), [PHENOTYPE_SHORT[label] for label in PHENOTYPE_ORDER])
    ax.set_ylabel("Countries")
    for bar, value in zip(bars, counts.values):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 1, f"{value}\n({value / country.shape[0] * 100:.1f}%)", ha="center", fontsize=8)
    ax.set_ylim(0, max(counts.values) * 1.22)
    ax.set_title("Joint pressure-pattern prevalence")
    panel_label(ax, "D")

    ax = axes[2, 0]
    draw_boxplot(ax, country, "under5_gain", "Deaths per 1,000 live births")
    ax.set_title("Absolute child-survival gains differed across patterns")
    panel_label(ax, "E")

    ax = axes[2, 1]
    draw_boxplot(ax, country, "life_change", "Years")
    ax.axhline(0, color="#555555", lw=1)
    ax.set_title("Life-expectancy change provided outcome triangulation")
    panel_label(ax, "F")

    ax = axes[3, 0]
    income_order = ["Low income", "Lower middle income", "Upper middle income", "High income"]
    income_table = pd.crosstab(country["phenotype"], country["income_group"], normalize="index").reindex(index=PHENOTYPE_ORDER, columns=income_order).fillna(0)
    bottoms = np.zeros(len(PHENOTYPE_ORDER))
    income_colors = ["#56B4E9", "#0072B2", "#E69F00", "#CC79A7"]
    for group, color in zip(income_order, income_colors):
        values = income_table[group].to_numpy() * 100
        ax.barh(range(4), values, left=bottoms, color=color, label=group, alpha=0.82)
        bottoms += values
    ax.set_yticks(range(4), [PHENOTYPE_SHORT[label].replace("\n", " ") for label in PHENOTYPE_ORDER])
    ax.set_xlabel("Within-pattern composition (%)")
    ax.set_xlim(0, 100)
    ax.legend(frameon=False, ncol=2, loc="lower center", bbox_to_anchor=(0.5, -0.34))
    ax.set_title("Income composition revealed structural clustering")
    panel_label(ax, "G")

    ax = axes[3, 1]
    region_table = pd.crosstab(country["phenotype"], country["region"].map(REGION_SHORT), normalize="index").reindex(index=PHENOTYPE_ORDER).fillna(0) * 100
    image = ax.imshow(region_table.to_numpy(), cmap="YlGnBu", aspect="auto", vmin=0, vmax=max(40, float(region_table.to_numpy().max())))
    for row in range(region_table.shape[0]):
        for column in range(region_table.shape[1]):
            value = region_table.iloc[row, column]
            ax.text(column, row, f"{value:.0f}", ha="center", va="center", fontsize=6.8, color="white" if value > 24 else "#222222")
    ax.set_xticks(range(region_table.shape[1]), region_table.columns, rotation=35, ha="right", fontsize=6.6)
    ax.set_yticks(range(4), [PHENOTYPE_SHORT[label].replace("\n", " ") for label in PHENOTYPE_ORDER])
    ax.set_title("Regional composition within each pressure pattern")
    ax.grid(False)
    fig.colorbar(image, ax=ax, fraction=0.035, pad=0.02, label="Within-pattern share (%)")
    panel_label(ax, "H")

    fig.text(0.5, 0.003, "Points are countries. Group comparisons are descriptive; the pressure pattern is not a causal exposure or policy-performance grade.", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=(0, 0.035, 1, 0.98), h_pad=2.5, w_pad=2.1)
    save_figure(fig, "Figure_2_global_heterogeneity")


def build_figure_3(state: dict[str, object]) -> None:
    country: pd.DataFrame = state["country"]  # type: ignore[assignment]
    matrices: dict[str, pd.DataFrame] = state["matrices"]  # type: ignore[assignment]
    robustness: pd.DataFrame = state["robustness"]  # type: ignore[assignment]

    fig, axes = plt.subplots(3, 3, figsize=(16, 13.5))
    fig.suptitle("Figure 3 | Classification stability, metric sensitivity and audited examples", y=0.997)

    confusion_5 = pd.crosstab(country["phenotype"], country["phenotype_5year_mean"]).reindex(index=PHENOTYPE_ORDER, columns=PHENOTYPE_ORDER, fill_value=0)
    ax = axes[0, 0]
    heatmap_counts(ax, confusion_5, "Single-year versus five-year means")
    panel_label(ax, "A", -0.16, 1.13)

    ax = axes[0, 1]
    labels = robustness["window"].tolist()
    values = robustness["agreement_with_primary_percent"].to_numpy()
    bars = ax.bar(range(len(labels)), values, color=["#0072B2", "#56B4E9", "#56B4E9", "#56B4E9", "#56B4E9", "#CC79A7"], alpha=0.82)
    ax.set_xticks(range(len(labels)), ["5-year\nmeans", "1995", "2000", "2005", "2010", "Theil-Sen\ntrend"])
    ax.set_ylim(0, 100)
    ax.set_ylabel("Agreement with primary phenotype (%)")
    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 2, f"{value:.1f}", ha="center", fontsize=7.5)
    ax.set_title("Agreement declined as the starting year moved forward")
    panel_label(ax, "B", -0.16, 1.13)

    confusion_trend = pd.crosstab(country["phenotype"], country["phenotype_theil_sen"]).reindex(index=PHENOTYPE_ORDER, columns=PHENOTYPE_ORDER, fill_value=0)
    ax = axes[0, 2]
    heatmap_counts(ax, confusion_trend, "Endpoints versus robust annual trend signs")
    panel_label(ax, "C", -0.16, 1.13)

    ax = axes[1, 0]
    percap_sign = pd.Series(np.where(country["co2_pc_change"].le(0), "Per-capita down", "Per-capita up"), index=country.index)
    total_sign = pd.Series(np.where(country["total_co2_change"].le(0), "Total down", "Total up"), index=country.index)
    carbon_table = pd.crosstab(percap_sign, total_sign).reindex(index=["Per-capita down", "Per-capita up"], columns=["Total down", "Total up"], fill_value=0)
    heatmap_counts(ax, carbon_table, "Per-capita versus total CO2 direction")
    panel_label(ax, "D", -0.16, 1.13)

    ax = axes[1, 1]
    changed = []
    changed_labels = []
    for label, column in [("5-year means", "phenotype_5year_mean"), ("1995", "phenotype_1995_2023"), ("2000", "phenotype_2000_2023"), ("2005", "phenotype_2005_2023"), ("2010", "phenotype_2010_2023"), ("Theil-Sen", "phenotype_theil_sen")]:
        changed_labels.append(label)
        changed.append(int(country[column].ne(country["phenotype"]).sum()))
    bars = ax.bar(range(len(changed)), changed, color="#E69F00", alpha=0.8)
    ax.set_xticks(range(len(changed)), changed_labels, rotation=25, ha="right")
    ax.set_ylabel("Countries reclassified")
    for bar, value in zip(bars, changed):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.8, str(value), ha="center", fontsize=8)
    ax.set_title("Reclassification is an explicit uncertainty signal")
    panel_label(ax, "E", -0.16, 1.13)

    ax = axes[1, 2]
    for label in PHENOTYPE_ORDER:
        subset = country[country["phenotype"].eq(label)]
        ax.scatter(subset["positive_deviance_score"], subset["under5_gain"], color=PHENOTYPE_COLORS[label], s=26, alpha=0.72, edgecolor="white", linewidth=0.3)
    audited_codes = ["ROU", "USA", "CZE", "NPL", "BGD"]
    for code in audited_codes:
        if code in country.index:
            row = country.loc[code]
            ax.annotate(code, (row["positive_deviance_score"], row["under5_gain"]), xytext=(3, 3), textcoords="offset points", fontsize=7)
    ax.set_xlabel("Peer-adjusted screening score")
    ax.set_ylabel("Under-5 mortality reduction")
    ax.set_title("Peer ranking supports case triage, not policy grading")
    panel_label(ax, "F", -0.16, 1.13)

    trajectory_specs = [("ROU", "Romania"), ("NPL", "Nepal"), ("BGD", "Bangladesh")]
    line_specs = [(U5, "Under-5 mortality", "#000000"), (CO2_PC, "Per-capita CO2e", "#0072B2"), (ENERGY_PC, "Energy use", "#E69F00")]
    for panel_index, (code, name) in enumerate(trajectory_specs, start=6):
        ax = axes.flat[panel_index]
        for indicator, label, color in line_specs:
            series = matrices[indicator].loc[code].dropna().sort_index()
            baseline = series.get(1990, math.nan)
            indexed = series / baseline * 100 if pd.notna(baseline) and baseline != 0 else series * math.nan
            ax.plot(indexed.index, indexed.values, color=color, lw=1.8, label=label)
        ax.axhline(100, color="#999999", lw=0.8, linestyle="--")
        ax.set_xlim(1990, 2023)
        ax.set_ylabel("Index (1990 = 100)")
        ax.set_title(f"{name}: observed annual series")
        ax.legend(frameon=False, fontsize=7, loc="best")
        panel_label(ax, chr(ord("A") + panel_index), -0.16, 1.13)

    fig.text(0.5, 0.004, "Theil-Sen trends use all available annual observations. Country panels are audited descriptive examples and do not identify mechanisms.", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=(0, 0.025, 1, 0.978), h_pad=2.4, w_pad=2.2)
    save_figure(fig, "Figure_3_stability_metric_sensitivity_cases")


def build_figure_4(state: dict[str, object]) -> None:
    context_country: pd.DataFrame = state["context_country"]  # type: ignore[assignment]
    context_tests: pd.DataFrame = state["context_tests"]  # type: ignore[assignment]

    fig, axes = plt.subplots(4, 2, figsize=(13.5, 17.5))
    fig.suptitle("Figure 4 | Exploratory social and service context by pressure pattern", y=0.995)

    for index, ((indicator, label, start, end, unit), ax) in enumerate(zip(CONTEXT_SPECS, axes.flat)):
        frame = context_country[context_country["indicator_id"].eq(indicator)].copy()
        draw_boxplot(ax, frame, "change", unit)
        ax.axhline(0, color="#555555", lw=0.9)
        test = context_tests[context_tests["indicator"].eq(label)].iloc[0]
        ax.set_title(f"{label}, {start}-{end} (n={int(test['n_countries'])}; q={test['bh_fdr_q']:.3g})")
        panel_label(ax, chr(ord("A") + index))

    fig.text(0.5, 0.003, "Boxes show median and IQR; whiskers use the conventional 1.5×IQR rule and outliers are suppressed for legibility. q values are Benjamini-Hochberg adjusted. These comparisons are exploratory and noncausal.", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=(0, 0.025, 1, 0.98), h_pad=2.6, w_pad=2.0)
    save_figure(fig, "Figure_4_exploratory_context")


def write_innovation_audit(state: dict[str, object]) -> None:
    audit: dict[str, object] = state["audit"]  # type: ignore[assignment]
    country: pd.DataFrame = state["country"]  # type: ignore[assignment]
    stable = int(audit["strictly_stable_across_six_checks_n"])
    text = f"""# Innovation audit and revision decisions

## Bottom line

The submitted version had a relevant question but an underdeveloped research contribution. Its novelty was obscured by an implementation-derived three-group typology whose positive-change cutoff could not be reconstructed, an endpoint-only narrative, limited literature positioning, and figures that mostly repeated counts. The rejection therefore does not prove that the question lacks value, but it does identify a defensible presentation and methods problem.

The revision does not claim a new causal method or a new dataset. It contributes an auditable, country-level screening design that links a child-specific outcome to two environmental-pressure dimensions and makes classification uncertainty visible.

## Innovation review from six angles

| Angle | Submitted version | Revision | Remaining boundary |
|---|---|---|---|
| Question | Child survival and environmental pressure were juxtaposed, but the literature gap was not developed. | Positions the study between child-flourishing/carbon indices, human-development sufficiency studies, and regional mortality-energy models. | The broad health-carbon question is established; novelty lies in the child-specific longitudinal screen, not in inventing the field. |
| Data | Public World Bank and OWID indicators. | Keeps the same public sources and adds a documented cross-source coverage and endpoint audit. | Public data are not themselves novel. |
| Method | A frozen three-group typology depended partly on an unrecovered cutoff. | Uses four transparent sign-defined phenotypes and retains the old 62/61/15 result only for continuity. | Sign phenotypes simplify magnitude and within-period dynamics. |
| Evidence | One 1990-2023 endpoint contrast. | Adds five-year means, four alternative windows, Theil-Sen trend signs, life-expectancy triangulation, and per-capita versus total carbon direction. | These checks improve stability assessment but do not identify causes. |
| Informatics and reproducibility | Reproducible code was mentioned but not central to the argument. | Produces country-level audit tables, machine-readable classifications, context coverage, and deterministic figures. | Journal fit remains uncertain because this is population-data informatics, not a clinical information-system evaluation. |
| Use value | Country examples risked reading as success stories. | Treats examples as an audited triage set, explicitly separating main descriptive examples from sensitivity-only cases. | Country history and within-country inequality still require separate research. |

## New evidence produced

- The complete observed-endpoint sample remains 138 countries, and under-5 mortality fell in all 138.
- The transparent carbon-energy classification contains {audit['phenotype_counts']}.
- Five-year endpoint means reproduce the primary classification for {audit['five_year_mean_agreement_percent']:.1f}% of countries.
- Robust Theil-Sen trend signs agree for {audit['theil_sen_agreement_percent']:.1f}%.
- Per-capita and total carbon changes have the same direction for {audit['percap_total_carbon_direction_agreement_percent']:.1f}%; the remaining cases show why pressure denominators must be declared.
- {stable} countries retain the same phenotype in all six alternate definitions; the others are reported as classification-sensitive rather than silently treated as fixed.
- Life expectancy increased in {audit['life_expectancy_improved_n']} of 138 countries, providing a second health-outcome check without replacing under-5 mortality.

## Claims that remain out of scope

No result identifies a causal effect of energy use or emissions on child mortality. No country is labelled a policy success, no transition pathway is presented as replicable, and no within-country distributional conclusion is possible from national annual data. The contextual indicators in Figure 4 are exploratory descriptors, not mediators or adjusted confounders.
"""
    (OUTPUT / "innovation_audit.md").write_text(text, encoding="utf-8")


def main() -> None:
    configure_style()
    state = build_analysis()
    build_figure_1(state)
    build_figure_2(state)
    build_figure_3(state)
    build_figure_4(state)
    write_innovation_audit(state)


if __name__ == "__main__":
    main()

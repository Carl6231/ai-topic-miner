#!/usr/bin/env python3
"""Build the visual-v4 manuscript with the revised figure titles and alt text."""

from __future__ import annotations

import sys
from pathlib import Path

DOC_SKILL_SCRIPTS = Path(
    "/Users/lizhenhan/.codex/plugins/cache/openai-primary-runtime/"
    "documents/26.805.11740/skills/documents/scripts"
)
sys.path.insert(0, str(DOC_SKILL_SCRIPTS))

import build_manuscript_docx as base


base.FIGURE_PLATES = [
    (
        "Figure 1",
        "Study architecture, survey coverage, exposure definition, and evidence boundary",
        "figure_1_study_architecture.png",
        "Study architecture linking household surveys to national annual indicators through disclosure-safe summaries, with participant gates, four measured service components, a four-state exposure matrix, and a noncausal interpretation boundary.",
    ),
    (
        "Figure 2",
        "Survey landscape and within-country trajectories",
        "figure_2_survey_landscape.png",
        "Four-panel survey landscape showing survey support and weighted morbidity, unweighted four-state record composition, country-specific double-gap trajectories, and country-specific caregiver-reported diarrhoea trajectories.",
    ),
    (
        "Figure 3",
        "Primary association, transportability, and influence",
        "figure_3_primary_association.png",
        "Core evidence figure showing survey-specific adjusted prevalence ratios with pooled confidence and prediction intervals, leave-one-survey-out and leave-one-country-out analyses, and five country-specific exposure-group prevalence profiles.",
    ),
    (
        "Figure 4",
        "Robustness, classification extremes, diagnostic outcomes, and secondary contrasts",
        "figure_4_robustness_diagnostics.png",
        "Six-panel figure showing prespecified robustness estimates, unknown-exposure assignment extremes, diagnostic outcomes, four-state contrasts, subgroup and interaction evidence, and multiplicity-adjusted secondary results.",
    ),
    (
        "Figure 5",
        "Descriptive cross-scale concordance and mismatch",
        "figure_5_cross_scale_concordance.png",
        "Four-panel descriptive cross-scale screen showing infrastructure concordance, diarrhoea-mortality concordance, four rank correlations, and aligned or mismatched interval directions.",
    ),
    (
        "Extended Data Figure 1",
        "Country-specific infrastructure and morbidity–mortality profiles",
        "extended_data_figure_1_country_profiles.png",
        "Ten country panels showing household and national infrastructure trajectories and survey-year-specific diarrhoea versus diarrhoeal mortality profiles for Kenya, Liberia, Niger, Nepal, and Zambia.",
    ),
]


if __name__ == "__main__":
    base.main()

#!/usr/bin/env Rscript

args <- commandArgs(trailingOnly = TRUE)
input_path <- if (length(args) >= 1) args[[1]] else "data/restricted/dhs/derived/dhs_child_harmonized.csv.gz"
output_dir <- if (length(args) >= 2) args[[2]] else "reports/dhs_cross_scale/results"

.libPaths(c(normalizePath(".Rlib"), .libPaths()))
suppressPackageStartupMessages({
  library(survey)
  library(metafor)
  library(jsonlite)
})

options(survey.lonely.psu = "adjust")
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)

dat <- read.csv(
  gzfile(input_path),
  stringsAsFactors = FALSE,
  na.strings = c("", "NA", "NaN")
)
for (column in c(
  "strict_analysis_ready",
  "broad_water_analysis_ready",
  "primary_covariates_complete",
  "survey_primary_gate",
  "primary_analysis_row"
)) {
  if (is.character(dat[[column]])) {
    dat[[column]] <- tolower(dat[[column]]) == "true"
  }
}

base_terms <- c(
  "factor(child_age_group)",
  "factor(child_sex)",
  "factor(maternal_age_group)",
  "factor(maternal_education)",
  "factor(residence)",
  "factor(birth_order_group)",
  "asset_score_z"
)
base_complete <- c(
  "child_age_group",
  "child_sex",
  "maternal_age_group",
  "maternal_education",
  "residence",
  "birth_order_group",
  "asset_score_z"
)
no_ses_terms <- base_terms[base_terms != "asset_score_z"]
no_ses_complete <- base_complete[base_complete != "asset_score_z"]
wealth_terms <- c(no_ses_terms, "factor(wealth_quintile)")
wealth_complete <- c(no_ses_complete, "wealth_quintile")

empty_binary_row <- function(model_id, survey, reason) {
  data.frame(
    model_id = model_id,
    survey_id = unique(survey$survey_id)[1],
    country_code = unique(survey$country_code)[1],
    survey_year = unique(survey$survey_year)[1],
    status = "EXCLUDED",
    reason = reason,
    n = nrow(survey),
    event_count = NA_integer_,
    exposure_0_count = NA_integer_,
    exposure_1_count = NA_integer_,
    exposure_0_events = NA_integer_,
    exposure_1_events = NA_integer_,
    log_pr = NA_real_,
    se = NA_real_,
    df = NA_real_,
    pr = NA_real_,
    ci_low = NA_real_,
    ci_high = NA_real_,
    weighted_prev_0 = NA_real_,
    weighted_prev_1 = NA_real_,
    stringsAsFactors = FALSE
  )
}

fit_binary_survey <- function(
    survey,
    model_id,
    outcome,
    exposure,
    strata_var,
    formula_terms,
    complete_columns,
    minimum_group = 100,
    minimum_events = 10) {
  needed <- unique(c(
    outcome,
    exposure,
    "v021",
    strata_var,
    "survey_weight",
    complete_columns
  ))
  analysis <- survey[complete.cases(survey[, needed, drop = FALSE]), , drop = FALSE]
  analysis <- analysis[
    analysis[[exposure]] %in% c(0, 1) &
      analysis[[outcome]] %in% c(0, 1) &
      analysis$survey_weight > 0,
    ,
    drop = FALSE
  ]
  if (nrow(analysis) == 0) {
    return(empty_binary_row(model_id, survey, "no_complete_cases"))
  }
  group_counts <- table(factor(analysis[[exposure]], levels = c(0, 1)))
  event_counts <- table(
    factor(
      analysis[[exposure]][analysis[[outcome]] == 1],
      levels = c(0, 1)
    )
  )
  if (any(group_counts < minimum_group)) {
    return(empty_binary_row(model_id, analysis, "minimum_group_count"))
  }
  if (any(event_counts < minimum_events)) {
    return(empty_binary_row(model_id, analysis, "minimum_outcome_events"))
  }
  design_formula <- as.formula(paste0("~", strata_var))
  design <- tryCatch(
    svydesign(
      ids = ~v021,
      strata = design_formula,
      weights = ~survey_weight,
      nest = TRUE,
      data = analysis
    ),
    error = function(e) e
  )
  if (inherits(design, "error")) {
    return(empty_binary_row(
      model_id,
      analysis,
      paste0("design_error:", conditionMessage(design))
    ))
  }
  model_formula <- as.formula(
    paste(outcome, "~", paste(c(exposure, formula_terms), collapse = " + "))
  )
  fit <- tryCatch(
    suppressWarnings(
      svyglm(model_formula, design = design, family = quasipoisson(link = "log"))
    ),
    error = function(e) e
  )
  if (inherits(fit, "error")) {
    return(empty_binary_row(
      model_id,
      analysis,
      paste0("model_error:", conditionMessage(fit))
    ))
  }
  coefficient_table <- coef(summary(fit))
  if (!(exposure %in% rownames(coefficient_table))) {
    return(empty_binary_row(model_id, analysis, "exposure_coefficient_missing"))
  }
  beta <- unname(coef(fit)[[exposure]])
  standard_error <- unname(coefficient_table[exposure, "Std. Error"])
  residual_df <- unname(fit$df.residual)
  if (
    !is.finite(beta) ||
      !is.finite(standard_error) ||
      standard_error <= 0 ||
      !is.finite(residual_df) ||
      residual_df <= 0
  ) {
    return(empty_binary_row(model_id, analysis, "nonfinite_model_result"))
  }
  critical_value <- qt(0.975, df = residual_df)
  prevalence_0 <- coef(
    svymean(
      as.formula(paste0("~", outcome)),
      subset(design, analysis[[exposure]] == 0),
      na.rm = TRUE
    )
  )[[1]]
  prevalence_1 <- coef(
    svymean(
      as.formula(paste0("~", outcome)),
      subset(design, analysis[[exposure]] == 1),
      na.rm = TRUE
    )
  )[[1]]
  data.frame(
    model_id = model_id,
    survey_id = unique(analysis$survey_id),
    country_code = unique(analysis$country_code),
    survey_year = unique(analysis$survey_year),
    status = "PASS",
    reason = "",
    n = nrow(analysis),
    event_count = sum(analysis[[outcome]] == 1),
    exposure_0_count = unname(group_counts[[1]]),
    exposure_1_count = unname(group_counts[[2]]),
    exposure_0_events = unname(event_counts[[1]]),
    exposure_1_events = unname(event_counts[[2]]),
    log_pr = beta,
    se = standard_error,
    df = residual_df,
    pr = exp(beta),
    ci_low = exp(beta - critical_value * standard_error),
    ci_high = exp(beta + critical_value * standard_error),
    weighted_prev_0 = prevalence_0,
    weighted_prev_1 = prevalence_1,
    stringsAsFactors = FALSE
  )
}

run_binary_model <- function(
    source,
    model_id,
    outcome,
    exposure,
    strata_var,
    formula_terms,
    complete_columns,
    minimum_group = 100,
    minimum_events = 10) {
  rows <- lapply(
    split(source, source$survey_id),
    fit_binary_survey,
    model_id = model_id,
    outcome = outcome,
    exposure = exposure,
    strata_var = strata_var,
    formula_terms = formula_terms,
    complete_columns = complete_columns,
    minimum_group = minimum_group,
    minimum_events = minimum_events
  )
  do.call(rbind, rows)
}

meta_summary <- function(estimates, model_id, method = "REML") {
  included <- estimates[
    estimates$status == "PASS" &
      is.finite(estimates$log_pr) &
      is.finite(estimates$se),
    ,
    drop = FALSE
  ]
  if (nrow(included) < 5) {
    return(data.frame(
      model_id = model_id,
      method = method,
      status = "NOT_POOLED_FEWER_THAN_5",
      k = nrow(included),
      pooled_log_pr = NA_real_,
      pooled_se = NA_real_,
      p_value = NA_real_,
      pooled_pr = NA_real_,
      ci_low = NA_real_,
      ci_high = NA_real_,
      prediction_low = NA_real_,
      prediction_high = NA_real_,
      tau2 = NA_real_,
      i2 = NA_real_,
      q = NA_real_,
      q_p = NA_real_,
      stringsAsFactors = FALSE
    ))
  }
  fit <- rma.uni(
    yi = included$log_pr,
    sei = included$se,
    method = method,
    test = "knha",
    slab = included$survey_id
  )
  prediction <- predict(fit)
  data.frame(
    model_id = model_id,
    method = method,
    status = "PASS",
    k = fit$k,
    pooled_log_pr = unname(fit$b[[1]]),
    pooled_se = fit$se,
    p_value = fit$pval,
    pooled_pr = exp(unname(fit$b[[1]])),
    ci_low = exp(fit$ci.lb),
    ci_high = exp(fit$ci.ub),
    prediction_low = exp(prediction$pi.lb),
    prediction_high = exp(prediction$pi.ub),
    tau2 = fit$tau2,
    i2 = fit$I2,
    q = fit$QE,
    q_p = fit$QEp,
    stringsAsFactors = FALSE
  )
}

primary_source <- dat[dat$primary_analysis_row, , drop = FALSE]
primary <- run_binary_model(
  primary_source,
  "primary_strict_v022",
  "recent_diarrhoea",
  "double_gap_strict",
  "v022",
  base_terms,
  base_complete
)

broad <- run_binary_model(
  dat[dat$broad_water_analysis_ready, , drop = FALSE],
  "broad_water_v022",
  "recent_diarrhoea",
  "double_gap_broad_water",
  "v022",
  base_terms,
  base_complete
)

wealth <- run_binary_model(
  dat[dat$strict_analysis_ready & !is.na(dat$wealth_quintile), , drop = FALSE],
  "wealth_replacement_v022",
  "recent_diarrhoea",
  "double_gap_strict",
  "v022",
  wealth_terms,
  wealth_complete
)

no_ses <- run_binary_model(
  dat[dat$strict_analysis_ready, , drop = FALSE],
  "no_ses_v022",
  "recent_diarrhoea",
  "double_gap_strict",
  "v022",
  no_ses_terms,
  no_ses_complete
)

alternate_strata <- run_binary_model(
  primary_source,
  "primary_strict_v023",
  "recent_diarrhoea",
  "double_gap_strict",
  "v023",
  base_terms,
  base_complete
)

ari <- run_binary_model(
  dat[
    !is.na(dat$strict_ari_symptom) &
      dat$infrastructure_state_strict != "unknown",
    ,
    drop = FALSE
  ],
  "strict_ari_v022",
  "strict_ari_symptom",
  "double_gap_strict",
  "v022",
  base_terms,
  base_complete
)

negative_control_dat <- dat[
  dat$infrastructure_state_strict != "unknown",
  ,
  drop = FALSE
]
negative_control_dat$male_child <- ifelse(
  is.na(negative_control_dat$child_sex),
  NA,
  as.integer(negative_control_dat$child_sex == 1)
)
negative_terms <- base_terms[base_terms != "factor(child_sex)"]
negative_complete <- base_complete[base_complete != "child_sex"]
negative_control <- run_binary_model(
  negative_control_dat,
  "negative_control_child_sex_v022",
  "male_child",
  "double_gap_strict",
  "v022",
  negative_terms,
  negative_complete
)

urban_rural_rows <- list()
for (residence_code in c(1, 2)) {
  subgroup <- dat[
    dat$strict_analysis_ready & dat$residence == residence_code,
    ,
    drop = FALSE
  ]
  subgroup_terms <- base_terms[base_terms != "factor(residence)"]
  subgroup_complete <- base_complete[base_complete != "residence"]
  label <- if (residence_code == 1) "urban" else "rural"
  urban_rural_rows[[label]] <- run_binary_model(
    subgroup,
    paste0("residence_", label, "_v022"),
    "recent_diarrhoea",
    "double_gap_strict",
    "v022",
    subgroup_terms,
    subgroup_complete
  )
}
urban_rural <- do.call(rbind, urban_rural_rows)

all_binary <- rbind(
  primary,
  broad,
  wealth,
  no_ses,
  alternate_strata,
  ari,
  negative_control,
  urban_rural
)
write.csv(
  all_binary,
  file.path(output_dir, "survey_model_estimates.csv"),
  row.names = FALSE,
  na = ""
)

meta_rows <- list(
  meta_summary(primary, "primary_strict_v022", "REML"),
  meta_summary(primary, "primary_strict_v022_pm", "PM"),
  meta_summary(broad, "broad_water_v022", "REML"),
  meta_summary(wealth, "wealth_replacement_v022", "REML"),
  meta_summary(no_ses, "no_ses_v022", "REML"),
  meta_summary(alternate_strata, "primary_strict_v023", "REML"),
  meta_summary(ari, "strict_ari_v022", "REML"),
  meta_summary(
    negative_control,
    "negative_control_child_sex_v022",
    "REML"
  ),
  meta_summary(
    urban_rural[urban_rural$model_id == "residence_urban_v022", ],
    "residence_urban_v022",
    "REML"
  ),
  meta_summary(
    urban_rural[urban_rural$model_id == "residence_rural_v022", ],
    "residence_rural_v022",
    "REML"
  )
)
meta_results <- do.call(rbind, meta_rows)
primary_pass <- primary[primary$status == "PASS", , drop = FALSE]
leave_one_survey <- list()
if (nrow(primary_pass) >= 6) {
  for (survey_id in primary_pass$survey_id) {
    leave_one_survey[[survey_id]] <- meta_summary(
      primary_pass[primary_pass$survey_id != survey_id, , drop = FALSE],
      paste0("leave_out_", survey_id),
      "REML"
    )
  }
}
write.csv(
  if (length(leave_one_survey)) do.call(rbind, leave_one_survey) else data.frame(),
  file.path(output_dir, "leave_one_survey_out.csv"),
  row.names = FALSE,
  na = ""
)

leave_one_country <- list()
if (length(unique(primary_pass$country_code)) >= 3) {
  for (country_code in unique(primary_pass$country_code)) {
    leave_one_country[[country_code]] <- meta_summary(
      primary_pass[
        primary_pass$country_code != country_code,
        ,
        drop = FALSE
      ],
      paste0("leave_out_country_", country_code),
      "REML"
    )
  }
}
write.csv(
  if (length(leave_one_country)) do.call(rbind, leave_one_country) else data.frame(),
  file.path(output_dir, "leave_one_country_out.csv"),
  row.names = FALSE,
  na = ""
)

four_state_rows <- list()
four_states <- c("adequate", "wash_only_gap", "energy_only_gap", "double_gap")
for (survey_id in unique(dat$survey_id)) {
  survey <- dat[
    dat$survey_id == survey_id &
      dat$strict_analysis_ready &
      dat$primary_covariates_complete,
    ,
    drop = FALSE
  ]
  counts <- table(factor(survey$infrastructure_state_strict, levels = four_states))
  events <- table(
    factor(
      survey$infrastructure_state_strict[survey$recent_diarrhoea == 1],
      levels = four_states
    )
  )
  if (counts[["adequate"]] < 50 || events[["adequate"]] < 10) {
    next
  }
  survey$state_factor <- relevel(
    factor(survey$infrastructure_state_strict, levels = four_states),
    ref = "adequate"
  )
  design <- tryCatch(
    svydesign(
      ids = ~v021,
      strata = ~v022,
      weights = ~survey_weight,
      nest = TRUE,
      data = survey
    ),
    error = function(e) e
  )
  if (inherits(design, "error")) next
  formula <- as.formula(
    paste(
      "recent_diarrhoea ~ state_factor +",
      paste(base_terms, collapse = " + ")
    )
  )
  fit <- tryCatch(
    suppressWarnings(
      svyglm(formula, design = design, family = quasipoisson(link = "log"))
    ),
    error = function(e) e
  )
  if (inherits(fit, "error")) next
  coefficient_table <- coef(summary(fit))
  for (state in four_states[four_states != "adequate"]) {
    coefficient_name <- paste0("state_factor", state)
    if (
      !(coefficient_name %in% rownames(coefficient_table)) ||
        counts[[state]] < 50 ||
        events[[state]] < 10
    ) next
    beta <- unname(coef(fit)[[coefficient_name]])
    standard_error <- unname(coefficient_table[coefficient_name, "Std. Error"])
    residual_df <- unname(fit$df.residual)
    critical_value <- qt(0.975, residual_df)
    four_state_rows[[paste(survey_id, state)]] <- data.frame(
      survey_id = survey_id,
      country_code = unique(survey$country_code),
      survey_year = unique(survey$survey_year),
      contrast = paste0(state, "_vs_adequate"),
      reference_count = unname(counts[["adequate"]]),
      contrast_count = unname(counts[[state]]),
      reference_events = unname(events[["adequate"]]),
      contrast_events = unname(events[[state]]),
      log_pr = beta,
      se = standard_error,
      df = residual_df,
      pr = exp(beta),
      ci_low = exp(beta - critical_value * standard_error),
      ci_high = exp(beta + critical_value * standard_error),
      p_value = 2 * pt(
        abs(beta / standard_error),
        df = residual_df,
        lower.tail = FALSE
      ),
      stringsAsFactors = FALSE
    )
  }
}
four_state <- if (length(four_state_rows)) {
  do.call(rbind, four_state_rows)
} else {
  data.frame()
}
write.csv(
  four_state,
  file.path(output_dir, "four_state_estimates.csv"),
  row.names = FALSE,
  na = ""
)

four_state_meta_rows <- list()
if (nrow(four_state) > 0) {
  for (contrast in unique(four_state$contrast)) {
    contrast_data <- four_state[four_state$contrast == contrast, , drop = FALSE]
    contrast_data$status <- "PASS"
    four_state_meta_rows[[contrast]] <- meta_summary(
      contrast_data,
      paste0("four_state_", contrast),
      "REML"
    )
  }
}
if (length(four_state_meta_rows)) {
  meta_results <- rbind(meta_results, do.call(rbind, four_state_meta_rows))
}

interaction_rows <- list()
age_interaction_rows <- list()
for (survey_id in unique(dat$survey_id[dat$survey_primary_gate])) {
  survey <- dat[
    dat$survey_id == survey_id &
      dat$primary_analysis_row,
    ,
    drop = FALSE
  ]
  combination_counts <- table(
    factor(survey$double_gap_strict, levels = c(0, 1)),
    factor(survey$residence, levels = c(1, 2))
  )
  if (any(combination_counts < 50)) next
  design <- tryCatch(
    svydesign(
      ids = ~v021,
      strata = ~v022,
      weights = ~survey_weight,
      nest = TRUE,
      data = survey
    ),
    error = function(e) e
  )
  if (inherits(design, "error")) next
  interaction_formula <- as.formula(
    paste(
      "recent_diarrhoea ~ double_gap_strict * factor(residence) +",
      paste(
        base_terms[base_terms != "factor(residence)"],
        collapse = " + "
      )
    )
  )
  fit <- tryCatch(
    suppressWarnings(
      svyglm(
        interaction_formula,
        design = design,
        family = quasipoisson(link = "log")
      )
    ),
    error = function(e) e
  )
  coefficient_name <- "double_gap_strict:factor(residence)2"
  if (!inherits(fit, "error")) {
    coefficient_table <- coef(summary(fit))
    if (coefficient_name %in% rownames(coefficient_table)) {
      beta <- unname(coef(fit)[[coefficient_name]])
      standard_error <- unname(
        coefficient_table[coefficient_name, "Std. Error"]
      )
      residual_df <- unname(fit$df.residual)
      critical_value <- qt(0.975, residual_df)
      interaction_rows[[survey_id]] <- data.frame(
        model_id = "residence_interaction_v022",
        survey_id = survey_id,
        country_code = unique(survey$country_code),
        survey_year = unique(survey$survey_year),
        status = "PASS",
        reason = "",
        n = nrow(survey),
        log_pr = beta,
        se = standard_error,
        df = residual_df,
        pr = exp(beta),
        ci_low = exp(beta - critical_value * standard_error),
        ci_high = exp(beta + critical_value * standard_error),
        p_value = 2 * pt(
          abs(beta / standard_error),
          df = residual_df,
          lower.tail = FALSE
        ),
        stringsAsFactors = FALSE
      )
    }
  }

  age_formula <- as.formula(
    paste(
      "recent_diarrhoea ~ double_gap_strict * factor(child_age_group) +",
      paste(
        base_terms[base_terms != "factor(child_age_group)"],
        collapse = " + "
      )
    )
  )
  age_fit <- tryCatch(
    suppressWarnings(
      svyglm(
        age_formula,
        design = design,
        family = quasipoisson(link = "log")
      )
    ),
    error = function(e) e
  )
  if (!inherits(age_fit, "error")) {
    age_test <- tryCatch(
      regTermTest(
        age_fit,
        ~double_gap_strict:factor(child_age_group)
      ),
      error = function(e) e
    )
    if (!inherits(age_test, "error")) {
      age_interaction_rows[[survey_id]] <- data.frame(
        model_id = "child_age_global_interaction_v022",
        survey_id = survey_id,
        country_code = unique(survey$country_code),
        survey_year = unique(survey$survey_year),
        n = nrow(survey),
        statistic = unname(age_test$Ftest),
        numerator_df = unname(age_test$df),
        denominator_df = unname(age_test$ddf),
        p_value = unname(age_test$p),
        stringsAsFactors = FALSE
      )
    }
  }
}

residence_interactions <- if (length(interaction_rows)) {
  do.call(rbind, interaction_rows)
} else {
  data.frame()
}
age_interactions <- if (length(age_interaction_rows)) {
  do.call(rbind, age_interaction_rows)
} else {
  data.frame()
}
write.csv(
  residence_interactions,
  file.path(output_dir, "residence_interaction_estimates.csv"),
  row.names = FALSE,
  na = ""
)
write.csv(
  age_interactions,
  file.path(output_dir, "child_age_interaction_tests.csv"),
  row.names = FALSE,
  na = ""
)

if (nrow(residence_interactions) >= 5) {
  residence_interaction_meta <- meta_summary(
    residence_interactions,
    "residence_interaction_v022",
    "REML"
  )
  meta_results <- rbind(meta_results, residence_interaction_meta)
}

age_fisher_p <- NA_real_
if (nrow(age_interactions) > 0) {
  valid_p <- age_interactions$p_value[
    is.finite(age_interactions$p_value) &
      age_interactions$p_value > 0 &
      age_interactions$p_value <= 1
  ]
  if (length(valid_p) > 0) {
    age_fisher_p <- pchisq(
      -2 * sum(log(valid_p)),
      df = 2 * length(valid_p),
      lower.tail = FALSE
    )
  }
}

secondary_rows <- list()
for (contrast in unique(four_state$contrast)) {
  meta_id <- paste0("four_state_", contrast)
  row <- meta_results[meta_results$model_id == meta_id, , drop = FALSE]
  if (nrow(row) == 1 && is.finite(row$p_value)) {
    secondary_rows[[meta_id]] <- data.frame(
      test_id = meta_id,
      family = "secondary_exposure",
      p_value = row$p_value,
      stringsAsFactors = FALSE
    )
  }
}
residence_meta_row <- meta_results[
  meta_results$model_id == "residence_interaction_v022",
  ,
  drop = FALSE
]
if (
  nrow(residence_meta_row) == 1 &&
    is.finite(residence_meta_row$p_value)
) {
  secondary_rows[["residence_interaction_v022"]] <- data.frame(
    test_id = "residence_interaction_v022",
    family = "interaction",
    p_value = residence_meta_row$p_value,
    stringsAsFactors = FALSE
  )
}
if (is.finite(age_fisher_p)) {
  secondary_rows[["child_age_global_interaction_fisher"]] <- data.frame(
    test_id = "child_age_global_interaction_fisher",
    family = "interaction",
    p_value = age_fisher_p,
    stringsAsFactors = FALSE
  )
}
secondary_tests <- if (length(secondary_rows)) {
  do.call(rbind, secondary_rows)
} else {
  data.frame()
}
if (nrow(secondary_tests) > 0) {
  secondary_tests$p_fdr <- p.adjust(secondary_tests$p_value, method = "BH")
}
write.csv(
  secondary_tests,
  file.path(output_dir, "secondary_tests_fdr.csv"),
  row.names = FALSE,
  na = ""
)

write.csv(
  meta_results,
  file.path(output_dir, "meta_analysis_summary.csv"),
  row.names = FALSE,
  na = ""
)

run_manifest <- list(
  status = "PASS_DHS_MODEL_EXECUTION",
  generated_at_utc = format(Sys.time(), tz = "UTC", usetz = TRUE),
  input_path = input_path,
  output_dir = output_dir,
  survey_package_version = as.character(packageVersion("survey")),
  metafor_package_version = as.character(packageVersion("metafor")),
  r_version = R.version.string,
  lonely_psu_rule = getOption("survey.lonely.psu"),
  primary_strata = "v022",
  alternate_strata = "v023",
  minimum_group_count = 100,
  minimum_outcome_events_per_group = 10,
  primary_surveys_passed = sum(primary$status == "PASS"),
  primary_surveys_excluded = sum(primary$status != "PASS"),
  primary_meta_status = meta_results$status[
    meta_results$model_id == "primary_strict_v022"
  ],
  output_files = c(
    "survey_model_estimates.csv",
    "meta_analysis_summary.csv",
    "leave_one_survey_out.csv",
    "leave_one_country_out.csv",
    "four_state_estimates.csv",
    "residence_interaction_estimates.csv",
    "child_age_interaction_tests.csv",
    "secondary_tests_fdr.csv"
  )
)
write_json(
  run_manifest,
  file.path(output_dir, "model_run_manifest.json"),
  pretty = TRUE,
  auto_unbox = TRUE
)

cat(toJSON(run_manifest, pretty = TRUE, auto_unbox = TRUE), "\n")

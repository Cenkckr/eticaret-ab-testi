# ============================================================================
# R Cross-Validation Script — Cookie Cats & E-Commerce A/B Tests
# Mirrors Python src/ab_engine.py using base R stats functions.
# Run: Rscript r_validation/ab_validation.R
# ============================================================================

cat("=== R Statistical Cross-Validation ===\n\n")

# 1. Cookie Cats A/B Test
cc_path <- "data/raw/cookie_cats.csv"
if (file.exists(cc_path)) {
  cc <- read.csv(cc_path, stringsAsFactors = FALSE)
  cc$retention_1 <- tolower(as.character(cc$retention_1)) == "true"
  cc$retention_7 <- tolower(as.character(cc$retention_7)) == "true"

  counts <- table(cc$version)
  cat("[Cookie Cats] Group counts:\n")
  print(counts)

  srm <- chisq.test(counts, p = c(0.5, 0.5))
  cat(sprintf("SRM chi2 = %.4f, p = %.5f\n", srm$statistic, srm$p.value))

  g30 <- cc[cc$version == "gate_30", ]
  g40 <- cc[cc$version == "gate_40", ]

  d1 <- prop.test(
    x = c(sum(g30$retention_1), sum(g40$retention_1)),
    n = c(nrow(g30), nrow(g40)),
    correct = FALSE
  )
  d7 <- prop.test(
    x = c(sum(g30$retention_7), sum(g40$retention_7)),
    n = c(nrow(g30), nrow(g40)),
    correct = FALSE
  )
  mw <- wilcox.test(g40$sum_gamerounds, g30$sum_gamerounds, alternative = "two.sided")

  raw_p <- c(d1$p.value, d7$p.value, mw$p.value)
  adj_bh <- p.adjust(raw_p, method = "BH")
  adj_bonf <- p.adjust(raw_p, method = "bonferroni")

  summary_tbl <- data.frame(
    metric = c("retention_1", "retention_7", "sum_gamerounds_wilcox"),
    raw_p = signif(raw_p, 5),
    bh_adj_p = signif(adj_bh, 5),
    bonf_adj_p = signif(adj_bonf, 5)
  )
  cat("\n[Cookie Cats] Hypothesis Tests & Multiple Testing:\n")
  print(summary_tbl, row.names = FALSE)

  pwr <- power.prop.test(p1 = mean(g30$retention_7), p2 = mean(g30$retention_7) * 1.05,
                         sig.level = 0.05, power = 0.80, alternative = "two.sided")
  cat(sprintf("\nPower check (D7, +5%% relative MDE, 80%% power): n = %d per variant\n",
              ceiling(pwr$n)))
} else {
  cat("cookie_cats.csv not found. Run: python -m src.run_pipeline\n")
}

# 2. E-Commerce Landing Page A/B Test
ab_path <- "data/processed/ecom_ab_clean.csv"
if (file.exists(ab_path)) {
  ab <- read.csv(ab_path, stringsAsFactors = FALSE)
  counts_ab <- table(ab$group)
  cat("\n[E-Commerce AB] Clean group counts:\n")
  print(counts_ab)

  srm_ab <- chisq.test(counts_ab, p = c(0.5, 0.5))
  cat(sprintf("SRM chi2 = %.4f, p = %.5f\n", srm_ab$statistic, srm_ab$p.value))

  ctrl <- ab[ab$group == "control", ]
  trt  <- ab[ab$group == "treatment", ]
  res  <- prop.test(
    x = c(sum(ctrl$converted), sum(trt$converted)),
    n = c(nrow(ctrl), nrow(trt)),
    correct = FALSE
  )
  cat(sprintf("Conversion: control=%.5f, treatment=%.5f, p=%.5f\n",
              mean(ctrl$converted), mean(trt$converted), res$p.value))
} else {
  cat("ecom_ab_clean.csv not found. Run: python -m src.run_pipeline\n")
}

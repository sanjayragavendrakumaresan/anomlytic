# Detection methods and interpretation

## Rolling robust detector
For each host and metric, Anomlytic retains a rolling baseline. Let the baseline median be m and median absolute deviation be MAD. The robust score is:

    robust_z = |x - m| / (1.4826 * MAD)

The factor 1.4826 makes MAD comparable to standard deviation for Gaussian data. A small floor handles constant baselines. The detector waits for a warm-up period and ignores cumulative network counters.

## Multivariate detector
The multivariate detector estimates a mean vector and covariance matrix from previous samples. It computes regularised Mahalanobis distance:

    d = sqrt((x - mu)^T (Sigma + lambda*I)^-1 (x - mu))

This can identify unusual combinations even when individual values are not extreme. Regularisation helps when metrics are correlated or baseline covariance is nearly singular.

## Limitations
These are baseline detectors, not seasonal forecasting or causal diagnosis. Thresholds need calibration. Warm-up, concept drift, seasonal patterns, host heterogeneity and correlated measurements can affect false positives. Evidence helps investigation; it does not prove root cause.

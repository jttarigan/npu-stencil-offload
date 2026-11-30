# Caller-context cells, iPhone13,2, gaps2_iPhone13,2_1795283954.csv
start 2026-11-21 18:00:22 +0000 thermal 0 battery 95 charging 1 iOS 27.0.1 benchThreadQoS DF
rows 14400, thermal {'0': 14400}, battery 95-95 %

## All logged calls

| workload | path | cell | qos | n | wall median | p05 | p95 | x b2b | x sleep | thread CPU | process CPU | wait median | period median | block medians |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ink | ne | b2b | DF | 600 | 1.155 | 1.132 | 1.521 | 1.00 | 0.13 | 0.755 | 0.801 | 0.0 | 1.19 | 1.16 / 1.15 / 1.16 |
| ink | ne | sleep | DF | 600 | 9.229 | 8.969 | 9.420 | 7.99 | 1.00 | 8.468 | 8.468 | 28.9 | 38.40 | 9.25 / 9.25 / 9.21 |
| ink | ne | spin | DF | 600 | 1.323 | 1.275 | 1.494 | 1.15 | 0.14 | 0.812 | 0.812 | 32.0 | 33.33 | 1.32 / 1.32 / 1.35 |
| ink | ne | sleep_qosUI | UI | 600 | 9.002 | 8.549 | 9.290 | 7.79 | 0.98 | 8.281 | 8.280 | 25.2 | 34.41 | 9.00 / 8.99 / 9.01 |
| ink | ne | sleep_qosUtility | UT | 600 | 9.139 | 8.695 | 9.671 | 7.91 | 0.99 | 8.394 | 8.395 | 87.1 | 96.34 | 9.16 / 9.13 / 9.13 |
| ink | ne | helper | DF | 600 | 1.368 | 1.321 | 1.547 | 1.18 | 0.15 | 0.827 | 3.087 | 36.9 | 38.34 | 1.37 / 1.36 / 1.37 |
| ink | ne | render60 | DF | 600 | 9.082 | 7.744 | 9.384 | 7.86 | 0.98 | 8.373 | 8.372 | 2.0 | 33.33 | 9.13 / 9.03 / 9.07 |
| ink | ne | queueIN | IN | 600 | 9.032 | 8.635 | 9.381 | 7.82 | 0.98 | 8.298 | 8.297 | 0.1 | 38.39 | 9.05 / 9.00 / 9.04 |
| heat | ne | b2b | DF | 600 | 0.548 | 0.394 | 1.285 | 1.00 | 0.38 | 0.188 | 0.203 | 0.0 | 0.60 | 0.55 / 0.52 / 0.54 |
| heat | ne | sleep | DF | 600 | 1.435 | 1.318 | 1.770 | 2.62 | 1.00 | 0.896 | 0.896 | 36.7 | 38.40 | 1.43 / 1.42 / 1.47 |
| heat | ne | spin | DF | 600 | 0.512 | 0.479 | 0.587 | 0.93 | 0.36 | 0.119 | 0.119 | 32.8 | 33.33 | 0.51 / 0.51 / 0.51 |
| heat | ne | sleep_qosUI | UI | 600 | 1.391 | 1.259 | 1.777 | 2.54 | 0.97 | 0.883 | 0.883 | 32.8 | 34.38 | 1.40 / 1.38 / 1.40 |
| heat | ne | sleep_qosUtility | UT | 600 | 1.565 | 1.389 | 1.795 | 2.85 | 1.09 | 0.999 | 0.999 | 97.1 | 98.81 | 1.55 / 1.57 / 1.58 |
| heat | ne | helper | DF | 600 | 0.550 | 0.520 | 0.594 | 1.00 | 0.38 | 0.124 | 1.546 | 37.8 | 38.34 | 0.55 / 0.55 / 0.55 |
| heat | ne | render60 | DF | 600 | 1.410 | 1.325 | 1.643 | 2.57 | 0.98 | 0.868 | 0.868 | 2.0 | 33.33 | 1.42 / 1.41 / 1.40 |
| heat | ne | queueIN | IN | 600 | 1.429 | 1.323 | 1.687 | 2.61 | 1.00 | 0.890 | 0.891 | 0.1 | 38.40 | 1.45 / 1.41 / 1.44 |
| ink | cpu | b2b | DF | 600 | 1.291 | 1.262 | 1.394 | 1.00 | 0.10 | 1.281 | 1.411 | 0.0 | 1.32 | 1.30 / 1.30 / 1.28 |
| ink | cpu | sleep | DF | 600 | 12.648 | 10.826 | 12.784 | 9.80 | 1.00 | 12.616 | 13.003 | 25.5 | 38.41 | 12.64 / 12.65 / 12.65 |
| ink | cpu | spin | DF | 600 | 1.288 | 1.272 | 1.359 | 1.00 | 0.10 | 1.288 | 1.459 | 32.0 | 33.33 | 1.29 / 1.29 / 1.29 |
| ink | cpu | sleep_qosUI | UI | 600 | 12.012 | 9.984 | 12.162 | 9.30 | 0.95 | 12.000 | 12.389 | 22.2 | 34.41 | 12.02 / 12.01 / 12.00 |
| ink | cpu | sleep_qosUtility | UT | 600 | 11.491 | 11.006 | 12.924 | 8.90 | 0.91 | 11.402 | 11.871 | 95.3 | 108.37 | 11.44 / 11.51 / 11.52 |
| ink | cpu | helper | DF | 600 | 1.353 | 1.325 | 1.426 | 1.05 | 0.11 | 1.341 | 1.771 | 37.0 | 38.34 | 1.35 / 1.35 / 1.36 |
| ink | cpu | render60 | DF | 600 | 9.061 | 7.709 | 9.959 | 7.02 | 0.72 | 8.989 | 9.336 | 2.0 | 33.33 | 9.06 / 9.04 / 9.06 |
| ink | cpu | queueIN | IN | 600 | 11.369 | 10.921 | 12.993 | 8.81 | 0.90 | 11.341 | 11.760 | 0.1 | 38.42 | 11.36 / 11.36 / 11.38 |

## Paired block effects (each block holds every cell of a path)

| workload | path | quantity | pooled | per block | min..max |
|---|---|---|---|---|---|
| ink | ne | penalty sleep - b2b (ms) | 8.074 | 8.091 / 8.098 / 8.049 | 8.049..8.098 |
| ink | ne | sleep / b2b | 7.988 | 7.987 / 8.024 / 7.965 | 7.965..8.024 |
| ink | ne | share removed by spin | 0.979 | 0.980 / 0.980 / 0.976 | 0.976..0.980 |
| ink | ne | share removed by helper | 0.974 | 0.973 / 0.975 / 0.973 | 0.973..0.975 |
| ink | ne | share removed by sleep_qosUI | 0.028 | 0.031 / 0.032 / 0.024 | 0.024..0.032 |
| ink | ne | share removed by render60 | 0.018 | 0.015 / 0.027 / 0.017 | 0.015..0.027 |
| ink | ne | share removed by queueIN | 0.024 | 0.025 / 0.031 / 0.020 | 0.020..0.031 |
| ink | ne | share removed by sleep_qosUtility | 0.011 | 0.010 / 0.016 / 0.010 | 0.010..0.016 |
| ink | ne | spin - b2b (ms) | 0.168 | 0.160 / 0.164 / 0.192 | 0.160..0.192 |
| ink | ne | helper - b2b (ms) | 0.212 | 0.215 / 0.206 / 0.216 | 0.206..0.216 |
| ink | ne | dThread / dWall (sleep vs b2b) | 0.955 | 0.957 / 0.953 / 0.957 | 0.953..0.957 |
| heat | ne | penalty sleep - b2b (ms) | 0.887 | 0.879 / 0.892 / 0.924 | 0.879..0.924 |
| heat | ne | sleep / b2b | 2.617 | 2.585 / 2.702 / 2.708 | 2.585..2.708 |
| heat | ne | share removed by spin | 1.041 | 1.047 / 1.013 / 1.034 | 1.013..1.047 |
| heat | ne | share removed by helper | 0.998 | 1.005 / 0.970 / 0.992 | 0.970..1.005 |
| heat | ne | share removed by sleep_qosUI | 0.049 | 0.043 / 0.043 / 0.076 | 0.043..0.076 |
| heat | ne | share removed by render60 | 0.028 | 0.016 / 0.011 / 0.068 | 0.011..0.068 |
| heat | ne | share removed by queueIN | 0.006 | -0.019 / 0.010 / 0.029 | -0.019..0.029 |
| heat | ne | share removed by sleep_qosUtility | -0.147 | -0.137 / -0.170 / -0.127 | -0.170..-0.127 |
| heat | ne | spin - b2b (ms) | -0.037 | -0.041 / -0.012 / -0.031 | -0.041..-0.012 |
| heat | ne | helper - b2b (ms) | 0.002 | -0.004 / 0.027 / 0.008 | -0.004..0.027 |
| heat | ne | dThread / dWall (sleep vs b2b) | 0.799 | 0.788 / 0.785 / 0.793 | 0.785..0.793 |
| ink | cpu | penalty sleep - b2b (ms) | 11.357 | 11.342 / 11.352 / 11.374 | 11.342..11.374 |
| ink | cpu | sleep / b2b | 9.797 | 9.751 / 9.762 / 9.903 | 9.751..9.903 |
| ink | cpu | share removed by spin | 1.000 | 1.001 / 1.001 / 0.999 | 0.999..1.001 |
| ink | cpu | share removed by helper | 0.995 | 0.995 / 0.995 / 0.993 | 0.993..0.995 |
| ink | cpu | share removed by sleep_qosUI | 0.056 | 0.055 / 0.056 / 0.057 | 0.055..0.057 |
| ink | cpu | share removed by render60 | 0.316 | 0.315 / 0.318 / 0.316 | 0.315..0.318 |
| ink | cpu | share removed by queueIN | 0.113 | 0.112 / 0.113 / 0.112 | 0.112..0.113 |
| ink | cpu | share removed by sleep_qosUtility | 0.102 | 0.105 / 0.100 / 0.100 | 0.100..0.105 |
| ink | cpu | spin - b2b (ms) | -0.003 | -0.007 / -0.006 / 0.008 | -0.007..0.008 |
| ink | cpu | helper - b2b (ms) | 0.062 | 0.053 / 0.057 / 0.079 | 0.053..0.079 |
| ink | cpu | dThread / dWall (sleep vs b2b) | 0.998 | 0.998 / 0.999 / 0.997 | 0.997..0.999 |

## Settle check: median of the last third / first third of the logged calls, per cell (pooled blocks)

| workload | path | cell | first third | last third | last/first |
|---|---|---|---|---|---|
| ink | ne | b2b | 1.160 | 1.154 | 0.995 |
| ink | ne | sleep | 9.215 | 9.226 | 1.001 |
| ink | ne | spin | 1.319 | 1.331 | 1.010 |
| ink | ne | sleep_qosUI | 8.995 | 8.990 | 0.999 |
| ink | ne | sleep_qosUtility | 9.130 | 9.154 | 1.003 |
| ink | ne | helper | 1.365 | 1.369 | 1.004 |
| ink | ne | render60 | 9.094 | 9.080 | 0.998 |
| ink | ne | queueIN | 9.022 | 9.055 | 1.004 |
| heat | ne | b2b | 1.196 | 0.438 | 0.366 |
| heat | ne | sleep | 1.450 | 1.419 | 0.979 |
| heat | ne | spin | 0.510 | 0.512 | 1.005 |
| heat | ne | sleep_qosUI | 1.393 | 1.394 | 1.001 |
| heat | ne | sleep_qosUtility | 1.557 | 1.568 | 1.007 |
| heat | ne | helper | 0.550 | 0.550 | 1.001 |
| heat | ne | render60 | 1.419 | 1.412 | 0.995 |
| heat | ne | queueIN | 1.433 | 1.433 | 1.000 |
| ink | cpu | b2b | 1.296 | 1.292 | 0.997 |
| ink | cpu | sleep | 12.642 | 12.646 | 1.000 |
| ink | cpu | spin | 1.288 | 1.289 | 1.001 |
| ink | cpu | sleep_qosUI | 12.009 | 12.012 | 1.000 |
| ink | cpu | sleep_qosUtility | 11.487 | 11.494 | 1.001 |
| ink | cpu | helper | 1.351 | 1.355 | 1.002 |
| ink | cpu | render60 | 9.061 | 9.052 | 0.999 |
| ink | cpu | queueIN | 11.369 | 11.361 | 0.999 |

Largest |last/first - 1|: 0.634

## Frozen rules (B4_PREDICTIONS.md)

| rule | workload | path | baseline | value (pooled) | per block | verdict | all blocks |
|---|---|---|---|---|---|---|---|
| R1 sleep/b2b | ink | ne | pooled | 7.988 | 7.987 / 8.024 / 7.965 | supported | yes |
| R1 sleep/b2b | ink | ne | settled | 8.000 | 8.055 / 8.017 / 7.966 | supported | yes |
| R2 spin - b2b ms | ink | ne | pooled | 0.168 | 0.160 / 0.164 / 0.192 | met | yes |
| R2 spin - b2b ms | ink | ne | settled | 0.170 | 0.170 / 0.163 / 0.192 | met | yes |
| R3 helper - b2b ms | ink | ne | pooled | 0.212 | 0.215 / 0.206 / 0.216 | met | yes |
| R3 helper - b2b ms | ink | ne | settled | 0.214 | 0.224 / 0.205 / 0.216 | met | yes |
| R4 share removed by sleep_qosUI | ink | ne | pooled | 0.028 | 0.031 / 0.032 / 0.024 | met | yes |
| R4 share removed by sleep_qosUI | ink | ne | settled | 0.028 | 0.031 / 0.032 / 0.024 | met | yes |
| R4 share removed by render60 | ink | ne | pooled | 0.018 | 0.015 / 0.027 / 0.017 | met | yes |
| R4 share removed by render60 | ink | ne | settled | 0.018 | 0.015 / 0.027 / 0.017 | met | yes |
| R4 share removed by queueIN | ink | ne | pooled | 0.024 | 0.025 / 0.031 / 0.020 | met | yes |
| R4 share removed by queueIN | ink | ne | settled | 0.024 | 0.025 / 0.031 / 0.020 | met | yes |
| R5 dThread/dWall | ink | ne | pooled | 0.955 | 0.957 / 0.953 / 0.957 | met | yes |
| R5 dThread/dWall | ink | ne | settled | 0.955 | 0.956 / 0.953 / 0.957 | met | yes |
| R6 abs(helper - spin) ms | ink | ne | - | 0.044 | 0.054 / 0.042 / 0.024 | met | yes |
| R1 sleep/b2b | heat | ne | pooled | 2.617 | 2.585 / 2.702 / 2.708 | supported | yes |
| R1 sleep/b2b | heat | ne | settled | 3.280 | 3.230 / 3.365 / 3.540 | supported | yes |
| R2 spin - b2b ms | heat | ne | pooled | -0.037 | -0.041 / -0.012 / -0.031 | met | yes |
| R2 spin - b2b ms | heat | ne | settled | 0.074 | 0.070 / 0.092 / 0.096 | met | yes |
| R3 helper - b2b ms | heat | ne | pooled | 0.002 | -0.004 / 0.027 / 0.008 | met | yes |
| R3 helper - b2b ms | heat | ne | settled | 0.113 | 0.107 / 0.130 / 0.135 | met | yes |
| R4 share removed by sleep_qosUI | heat | ne | pooled | 0.049 | 0.043 / 0.043 / 0.076 | met | yes |
| R4 share removed by sleep_qosUI | heat | ne | settled | 0.044 | 0.038 / 0.038 / 0.067 | met | yes |
| R4 share removed by render60 | heat | ne | pooled | 0.028 | 0.016 / 0.011 / 0.068 | met | yes |
| R4 share removed by render60 | heat | ne | settled | 0.025 | 0.014 / 0.010 / 0.060 | met | yes |
| R4 share removed by queueIN | heat | ne | pooled | 0.006 | -0.019 / 0.010 / 0.029 | met | yes |
| R4 share removed by queueIN | heat | ne | settled | 0.005 | -0.017 / 0.009 / 0.025 | met | yes |
| R5 dThread/dWall | heat | ne | pooled | 0.799 | 0.788 / 0.785 / 0.793 | not met | yes |
| R5 dThread/dWall | heat | ne | settled | 0.768 | 0.756 / 0.756 / 0.760 | not met | yes |
| R6 abs(helper - spin) ms | heat | ne | - | 0.038 | 0.037 / 0.039 / 0.039 | met | yes |
| R1 sleep/b2b | ink | cpu | pooled | 9.797 | 9.751 / 9.762 / 9.903 | supported | yes |
| R1 sleep/b2b | ink | cpu | settled | 9.788 | 9.724 / 9.739 / 9.903 | supported | yes |
| R2 spin - b2b ms | ink | cpu | pooled | -0.003 | -0.007 / -0.006 / 0.008 | met | yes |
| R2 spin - b2b ms | ink | cpu | settled | -0.004 | -0.011 / -0.009 / 0.008 | met | yes |
| R3 helper - b2b ms | ink | cpu | pooled | 0.062 | 0.053 / 0.057 / 0.079 | met | yes |
| R3 helper - b2b ms | ink | cpu | settled | 0.061 | 0.050 / 0.054 / 0.079 | met | yes |
| R4 share removed by sleep_qosUI | ink | cpu | pooled | 0.056 | 0.055 / 0.056 / 0.057 | met | yes |
| R4 share removed by sleep_qosUI | ink | cpu | settled | 0.056 | 0.055 / 0.056 / 0.057 | met | yes |
| R4 share removed by render60 | ink | cpu | pooled | 0.316 | 0.315 / 0.318 / 0.316 | met | yes |
| R4 share removed by render60 | ink | cpu | settled | 0.316 | 0.315 / 0.318 / 0.316 | met | yes |
| R4 share removed by queueIN | ink | cpu | pooled | 0.113 | 0.112 / 0.113 / 0.112 | met | yes |
| R4 share removed by queueIN | ink | cpu | settled | 0.113 | 0.112 / 0.113 / 0.112 | met | yes |
| R5 dThread/dWall | ink | cpu | pooled | 0.998 | 0.998 / 0.999 / 0.997 | met | yes |
| R5 dThread/dWall | ink | cpu | settled | 0.998 | 0.999 / 0.999 / 0.997 | met | yes |
| R6 abs(helper - spin) ms | ink | cpu | - | 0.065 | 0.060 / 0.063 / 0.071 | met | yes |

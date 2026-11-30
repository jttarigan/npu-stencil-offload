# Caller-context cells, iPhone16,1, gaps2_iPhone16,1_1795827003.csv
start 2026-11-28 00:50:04 +0000 thermal 0 battery 80 charging 1 lowPower 0 iOS 27.2.1 benchThreadQoS DF
warmed 2026-11-28 00:50:34 +0000 thermal 0 battery 80 charging 1 lowPower 0
rows 14400, thermal {'0': 14400}, battery 80-80 %
blocks excluded (a row at thermal serious or worse): none
complete: yes (72 path x cell x block groups of 200 calls)

## All logged calls

| workload | path | cell | qos | n | wall median | p05 | p95 | x b2b | x sleep | thread CPU | process CPU | wait median | period median | block medians |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ink | ne | b2b | DF | 600 | 0.671 | 0.597 | 1.070 | 1.00 | 0.33 | 0.181 | 0.195 | 0.0 | 0.68 | 0.75 / 0.63 / 0.66 |
| ink | ne | sleep | DF | 600 | 2.005 | 1.898 | 2.303 | 2.99 | 1.00 | 1.102 | 1.102 | 36.2 | 38.35 | 1.99 / 2.01 / 2.01 |
| ink | ne | spin | DF | 600 | 0.977 | 0.910 | 1.045 | 1.46 | 0.49 | 0.257 | 0.257 | 32.3 | 33.33 | 0.98 / 0.97 / 0.98 |
| ink | ne | sleep_qosUI | UI | 600 | 1.981 | 1.897 | 2.241 | 2.95 | 0.99 | 1.087 | 1.087 | 32.2 | 34.36 | 1.99 / 1.97 / 1.98 |
| ink | ne | sleep_qosUtility | UT | 600 | 2.261 | 1.993 | 2.639 | 3.37 | 1.13 | 1.315 | 1.316 | 92.6 | 94.87 | 2.37 / 2.27 / 2.18 |
| ink | ne | helper | DF | 600 | 1.062 | 0.869 | 1.122 | 1.58 | 0.53 | 0.207 | 2.515 | 37.3 | 38.34 | 1.06 / 1.06 / 1.05 |
| ink | ne | render60 | DF | 600 | 2.018 | 1.891 | 2.336 | 3.01 | 1.01 | 1.113 | 1.115 | 2.0 | 33.33 | 1.99 / 2.06 / 2.02 |
| ink | ne | queueIN | IN | 600 | 2.024 | 1.869 | 2.426 | 3.02 | 1.01 | 1.121 | 1.122 | 0.0 | 38.35 | 2.01 / 2.04 / 2.03 |
| heat | ne | b2b | DF | 600 | 0.564 | 0.438 | 1.150 | 1.00 | 0.44 | 0.195 | 0.204 | 0.0 | 0.60 | 0.51 / 0.63 / 0.59 |
| heat | ne | sleep | DF | 600 | 1.275 | 1.169 | 1.568 | 2.26 | 1.00 | 0.667 | 0.666 | 36.9 | 38.36 | 1.26 / 1.28 / 1.29 |
| heat | ne | spin | DF | 600 | 0.487 | 0.449 | 0.536 | 0.86 | 0.38 | 0.113 | 0.113 | 32.8 | 33.33 | 0.49 / 0.48 / 0.48 |
| heat | ne | sleep_qosUI | UI | 600 | 1.237 | 1.072 | 1.464 | 2.20 | 0.97 | 0.649 | 0.649 | 33.0 | 34.36 | 1.22 / 1.23 / 1.29 |
| heat | ne | sleep_qosUtility | UT | 600 | 1.373 | 1.219 | 1.754 | 2.44 | 1.08 | 0.799 | 0.799 | 95.3 | 96.87 | 1.41 / 1.42 / 1.33 |
| heat | ne | helper | DF | 600 | 0.444 | 0.388 | 0.570 | 0.79 | 0.35 | 0.116 | 1.675 | 37.9 | 38.34 | 0.45 / 0.44 / 0.44 |
| heat | ne | render60 | DF | 600 | 1.259 | 1.164 | 1.478 | 2.23 | 0.99 | 0.639 | 0.639 | 2.0 | 33.33 | 1.24 / 1.27 / 1.26 |
| heat | ne | queueIN | IN | 600 | 1.267 | 1.169 | 1.543 | 2.25 | 0.99 | 0.655 | 0.655 | 0.0 | 38.35 | 1.24 / 1.34 / 1.24 |
| ink | cpu | b2b | DF | 600 | 0.940 | 0.928 | 0.963 | 1.00 | 0.12 | 0.937 | 1.001 | 0.0 | 0.96 | 0.94 / 0.94 / 0.94 |
| ink | cpu | sleep | DF | 600 | 7.579 | 7.279 | 8.021 | 8.06 | 1.00 | 7.571 | 7.800 | 30.6 | 38.36 | 7.58 / 7.56 / 7.60 |
| ink | cpu | spin | DF | 600 | 0.963 | 0.937 | 1.005 | 1.02 | 0.13 | 0.956 | 1.111 | 32.4 | 33.33 | 0.96 / 0.96 / 0.96 |
| ink | cpu | sleep_qosUI | UI | 600 | 7.932 | 7.284 | 8.066 | 8.43 | 1.05 | 7.928 | 8.158 | 26.3 | 34.36 | 7.94 / 7.92 / 7.93 |
| ink | cpu | sleep_qosUtility | UT | 600 | 8.046 | 7.660 | 8.284 | 8.56 | 1.06 | 8.026 | 8.269 | 87.8 | 96.11 | 8.02 / 8.05 / 8.07 |
| ink | cpu | helper | DF | 600 | 1.023 | 0.970 | 1.122 | 1.09 | 0.13 | 1.016 | 1.239 | 37.3 | 38.34 | 1.01 / 1.03 / 1.03 |
| ink | cpu | render60 | DF | 600 | 6.767 | 6.651 | 8.012 | 7.20 | 0.89 | 6.757 | 6.957 | 2.0 | 33.34 | 6.79 / 6.74 / 6.79 |
| ink | cpu | queueIN | IN | 600 | 7.923 | 7.270 | 8.120 | 8.43 | 1.05 | 7.911 | 8.143 | 0.0 | 38.36 | 7.92 / 7.91 / 7.94 |

## Paired block effects (each block holds every cell of a path)

| workload | path | quantity | pooled | per block | min..max |
|---|---|---|---|---|---|
| ink | ne | penalty sleep - b2b (ms) | 1.334 | 1.245 / 1.378 / 1.350 | 1.245..1.378 |
| ink | ne | sleep / b2b | 2.987 | 2.665 / 3.184 / 3.035 | 2.665..3.184 |
| ink | ne | share removed by spin | 0.771 | 0.814 / 0.750 / 0.769 | 0.750..0.814 |
| ink | ne | share removed by helper | 0.707 | 0.747 / 0.685 / 0.712 | 0.685..0.747 |
| ink | ne | share removed by sleep_qosUI | 0.018 | 0.002 / 0.028 / 0.023 | 0.002..0.028 |
| ink | ne | share removed by render60 | -0.010 | 0.006 / -0.038 / -0.001 | -0.038..0.006 |
| ink | ne | share removed by queueIN | -0.015 | -0.014 / -0.020 / -0.015 | -0.020..-0.014 |
| ink | ne | share removed by sleep_qosUtility | -0.192 | -0.299 / -0.188 / -0.123 | -0.299..-0.123 |
| ink | ne | spin - b2b (ms) | 0.305 | 0.231 / 0.344 / 0.312 | 0.231..0.344 |
| ink | ne | helper - b2b (ms) | 0.391 | 0.315 / 0.434 / 0.389 | 0.315..0.434 |
| ink | ne | dThread / dWall (sleep vs b2b) | 0.690 | 0.708 / 0.678 / 0.689 | 0.678..0.708 |
| heat | ne | penalty sleep - b2b (ms) | 0.712 | 0.744 / 0.646 / 0.701 | 0.646..0.744 |
| heat | ne | sleep / b2b | 2.262 | 2.449 / 2.026 / 2.185 | 2.026..2.449 |
| heat | ne | share removed by spin | 1.108 | 1.026 / 1.233 / 1.153 | 1.026..1.233 |
| heat | ne | share removed by helper | 1.168 | 1.090 / 1.289 / 1.217 | 1.090..1.289 |
| heat | ne | share removed by sleep_qosUI | 0.053 | 0.054 / 0.063 / 0.007 | 0.007..0.063 |
| heat | ne | share removed by render60 | 0.023 | 0.017 / 0.003 / 0.041 | 0.003..0.041 |
| heat | ne | share removed by queueIN | 0.011 | 0.018 / -0.101 / 0.074 | -0.101..0.074 |
| heat | ne | share removed by sleep_qosUtility | -0.138 | -0.208 / -0.227 / -0.051 | -0.227..-0.051 |
| heat | ne | spin - b2b (ms) | -0.077 | -0.019 / -0.151 / -0.107 | -0.151..-0.019 |
| heat | ne | helper - b2b (ms) | -0.119 | -0.067 / -0.187 / -0.152 | -0.187..-0.067 |
| heat | ne | dThread / dWall (sleep vs b2b) | 0.662 | 0.622 / 0.728 / 0.656 | 0.622..0.728 |
| ink | cpu | penalty sleep - b2b (ms) | 6.639 | 6.637 / 6.619 / 6.656 | 6.619..6.656 |
| ink | cpu | sleep / b2b | 8.059 | 8.061 / 8.034 / 8.077 | 8.034..8.077 |
| ink | cpu | share removed by spin | 0.997 | 0.997 / 0.996 / 0.997 | 0.996..0.997 |
| ink | cpu | share removed by helper | 0.988 | 0.990 / 0.987 / 0.986 | 0.986..0.990 |
| ink | cpu | share removed by sleep_qosUI | -0.053 | -0.054 / -0.055 / -0.050 | -0.055..-0.050 |
| ink | cpu | share removed by render60 | 0.122 | 0.119 / 0.124 / 0.121 | 0.119..0.124 |
| ink | cpu | share removed by queueIN | -0.052 | -0.051 / -0.053 / -0.052 | -0.053..-0.051 |
| ink | cpu | share removed by sleep_qosUtility | -0.070 | -0.067 / -0.074 / -0.071 | -0.074..-0.067 |
| ink | cpu | spin - b2b (ms) | 0.023 | 0.023 / 0.024 / 0.022 | 0.022..0.024 |
| ink | cpu | helper - b2b (ms) | 0.082 | 0.069 / 0.087 / 0.090 | 0.069..0.090 |
| ink | cpu | dThread / dWall (sleep vs b2b) | 0.999 | 0.999 / 1.000 / 1.000 | 0.999..1.000 |

## Settle check: median of the last third / first third of the logged calls, per cell (pooled blocks)

| workload | path | cell | first third | last third | last/first |
|---|---|---|---|---|---|
| ink | ne | b2b | 0.689 | 0.664 | 0.963 |
| ink | ne | sleep | 2.003 | 2.003 | 1.000 |
| ink | ne | spin | 0.978 | 0.977 | 0.999 |
| ink | ne | sleep_qosUI | 1.986 | 1.987 | 1.000 |
| ink | ne | sleep_qosUtility | 2.318 | 2.237 | 0.965 |
| ink | ne | helper | 1.061 | 1.064 | 1.003 |
| ink | ne | render60 | 2.014 | 2.029 | 1.007 |
| ink | ne | queueIN | 1.999 | 2.080 | 1.040 |
| heat | ne | b2b | 1.103 | 0.481 | 0.436 |
| heat | ne | sleep | 1.262 | 1.269 | 1.005 |
| heat | ne | spin | 0.482 | 0.488 | 1.011 |
| heat | ne | sleep_qosUI | 1.252 | 1.233 | 0.985 |
| heat | ne | sleep_qosUtility | 1.344 | 1.409 | 1.048 |
| heat | ne | helper | 0.442 | 0.447 | 1.011 |
| heat | ne | render60 | 1.257 | 1.258 | 1.001 |
| heat | ne | queueIN | 1.273 | 1.259 | 0.989 |
| ink | cpu | b2b | 0.940 | 0.941 | 1.001 |
| ink | cpu | sleep | 7.592 | 7.572 | 0.997 |
| ink | cpu | spin | 0.962 | 0.967 | 1.005 |
| ink | cpu | sleep_qosUI | 7.931 | 7.941 | 1.001 |
| ink | cpu | sleep_qosUtility | 8.072 | 8.008 | 0.992 |
| ink | cpu | helper | 1.001 | 1.035 | 1.034 |
| ink | cpu | render60 | 6.849 | 6.758 | 0.987 |
| ink | cpu | queueIN | 7.918 | 7.925 | 1.001 |

Largest |last/first - 1|: 0.564

## Frozen rules (B4_PREDICTIONS.md)

| rule | workload | path | baseline | value (pooled) | per block | verdict | all blocks |
|---|---|---|---|---|---|---|---|
| R1 sleep/b2b | ink | ne | pooled | 2.987 | 2.665 / 3.184 / 3.035 | supported | yes |
| R1 sleep/b2b | ink | ne | settled | 3.021 | 3.039 / 3.017 / 3.016 | supported | yes |
| R2 spin - b2b ms | ink | ne | pooled | 0.305 | 0.231 / 0.344 / 0.312 | met | yes |
| R2 spin - b2b ms | ink | ne | settled | 0.313 | 0.323 / 0.309 / 0.308 | met | yes |
| R3 helper - b2b ms | ink | ne | pooled | 0.391 | 0.315 / 0.434 / 0.389 | not met | no |
| R3 helper - b2b ms | ink | ne | settled | 0.399 | 0.407 / 0.399 / 0.385 | not met | yes |
| R4 share removed by sleep_qosUI | ink | ne | pooled | 0.018 | 0.002 / 0.028 / 0.023 | met | yes |
| R4 share removed by sleep_qosUI | ink | ne | settled | 0.018 | 0.002 / 0.028 / 0.023 | met | yes |
| R4 share removed by render60 | ink | ne | pooled | -0.010 | 0.006 / -0.038 / -0.001 | met | yes |
| R4 share removed by render60 | ink | ne | settled | -0.010 | 0.005 / -0.039 / -0.001 | met | yes |
| R4 share removed by queueIN | ink | ne | pooled | -0.015 | -0.014 / -0.020 / -0.015 | met | yes |
| R4 share removed by queueIN | ink | ne | settled | -0.015 | -0.013 / -0.020 / -0.015 | met | yes |
| R5 dThread/dWall | ink | ne | pooled | 0.690 | 0.708 / 0.678 / 0.689 | not met | yes |
| R5 dThread/dWall | ink | ne | settled | 0.690 | 0.691 / 0.689 / 0.686 | not met | yes |
| R6 abs(helper - spin) ms | ink | ne | - | 0.086 | 0.084 / 0.090 / 0.077 | met | yes |
| R1 sleep/b2b | heat | ne | pooled | 2.262 | 2.449 / 2.026 / 2.185 | supported | yes |
| R1 sleep/b2b | heat | ne | settled | 2.650 | 2.766 / 2.593 / 2.658 | supported | yes |
| R2 spin - b2b ms | heat | ne | pooled | -0.077 | -0.019 / -0.151 / -0.107 | met | yes |
| R2 spin - b2b ms | heat | ne | settled | 0.005 | 0.039 / -0.013 / -0.002 | met | yes |
| R3 helper - b2b ms | heat | ne | pooled | -0.119 | -0.067 / -0.187 / -0.152 | met | yes |
| R3 helper - b2b ms | heat | ne | settled | -0.037 | -0.008 / -0.049 / -0.046 | met | yes |
| R4 share removed by sleep_qosUI | heat | ne | pooled | 0.053 | 0.054 / 0.063 / 0.007 | met | yes |
| R4 share removed by sleep_qosUI | heat | ne | settled | 0.048 | 0.050 / 0.052 / 0.006 | met | yes |
| R4 share removed by render60 | heat | ne | pooled | 0.023 | 0.017 / 0.003 / 0.041 | met | yes |
| R4 share removed by render60 | heat | ne | settled | 0.021 | 0.016 / 0.002 / 0.036 | met | yes |
| R4 share removed by queueIN | heat | ne | pooled | 0.011 | 0.018 / -0.101 / 0.074 | met | yes |
| R4 share removed by queueIN | heat | ne | settled | 0.010 | 0.017 / -0.084 / 0.064 | met | yes |
| R5 dThread/dWall | heat | ne | pooled | 0.662 | 0.622 / 0.728 / 0.656 | not met | yes |
| R5 dThread/dWall | heat | ne | settled | 0.645 | 0.626 / 0.685 / 0.621 | not met | yes |
| R6 abs(helper - spin) ms | heat | ne | - | 0.042 | 0.048 / 0.036 / 0.044 | met | yes |
| R1 sleep/b2b | ink | cpu | pooled | 8.059 | 8.061 / 8.034 / 8.077 | supported | yes |
| R1 sleep/b2b | ink | cpu | settled | 8.054 | 8.044 / 8.040 / 8.069 | supported | yes |
| R2 spin - b2b ms | ink | cpu | pooled | 0.023 | 0.023 / 0.024 / 0.022 | met | yes |
| R2 spin - b2b ms | ink | cpu | settled | 0.022 | 0.021 / 0.025 / 0.021 | met | yes |
| R3 helper - b2b ms | ink | cpu | pooled | 0.082 | 0.069 / 0.087 / 0.090 | met | yes |
| R3 helper - b2b ms | ink | cpu | settled | 0.082 | 0.067 / 0.088 / 0.089 | met | yes |
| R4 share removed by sleep_qosUI | ink | cpu | pooled | -0.053 | -0.054 / -0.055 / -0.050 | met | yes |
| R4 share removed by sleep_qosUI | ink | cpu | settled | -0.053 | -0.054 / -0.055 / -0.050 | met | yes |
| R4 share removed by render60 | ink | cpu | pooled | 0.122 | 0.119 / 0.124 / 0.121 | met | yes |
| R4 share removed by render60 | ink | cpu | settled | 0.122 | 0.119 / 0.124 / 0.121 | met | yes |
| R4 share removed by queueIN | ink | cpu | pooled | -0.052 | -0.051 / -0.053 / -0.052 | met | yes |
| R4 share removed by queueIN | ink | cpu | settled | -0.052 | -0.051 / -0.053 / -0.052 | met | yes |
| R5 dThread/dWall | ink | cpu | pooled | 0.999 | 0.999 / 1.000 / 1.000 | met | yes |
| R5 dThread/dWall | ink | cpu | settled | 0.999 | 0.999 / 1.000 / 1.000 | met | yes |
| R6 abs(helper - spin) ms | ink | cpu | - | 0.060 | 0.046 / 0.063 / 0.069 | met | yes |

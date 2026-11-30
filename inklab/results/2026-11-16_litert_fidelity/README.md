# LiteRT graph fidelity vs the NumPy reference (2026-11-16, Apple M5, TFLite CPU float32)

Re-run of `trace/tflite_graph.py`'s built-in check (models written to a scratch copy, not to
android/models), from the recorded trace `trace/trace_1step`, to source the paper's Section 3.4
sentence (validation 2026-11-16, item N13). TensorFlow 2.20 (.venv-tf).

graph                                         after 8 steps: max|err| vel (scale 35.7)   dye        pressure   dye mass
ink 8 (as first written, MIRROR_PAD, float index)            1.144e-04                   3.576e-07  2.193e-05  1.00000
ink 8 --int-index --edge-concat --fp16-safe                  1.616e-04                   2.980e-07  4.005e-05  1.00000

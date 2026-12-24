# Weststar i486 baseline

At `i486-experimental-baseline`, read [the handoff](experiments/i486/HANDOFF.md)
and [the engineering record](experiments/i486/DECISIONS.md) before planning work.
They contain the brief, tradeoffs, sources, measurements and remaining work.
The browser here lives under `experiments/i486`. The root SDL build serves the
upstream project.

Start from the repo root with `python3 experiments/i486/replay-baseline.py`.
This checks archived data offline. Use a separate writable checkout for
development and keep a clean reference. Keep the baseline tag fixed during
ordinary development. Record the exact binary, inputs, machine, clocks,
memory and pixels for any performance claim. Read the M43 profiling contract
before altering telemetry. Respect upstream licenses and keep private browsing
traces, VM images and replay archives out of public commits.

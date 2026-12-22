# M22 — actual CSS layout gaps observed on GitHub

M21's SVG support fixed icons, not document layout. Screenshots of
github.com itself show the hero blank in Chromium with page JavaScript disabled;
that is not evidence of a Weststar paint regression. The repository page is a
useful independent comparison: M21 renders duplicate tab labels and tabs
overflow the viewport, while Chromium's no-script view fits six.

Inspection of the public repository HTML and its Primer stylesheet confirms
two mechanisms:
- `[data-content]:before` generates a hidden, zero-height block using the
  bold label for intrinsic sizing. The old layout path only built empty
  block pseudos and flattened nonempty ones into the label.
- `@container` width queries hide tab icons at narrower container widths.
  The C CSS evaluator supports these, but the hybrid never supplied
  a measured container map or recomputed cascade.

The patch builds actual generated blocks and uses the existing CSS query
evaluator with principal-box geometry, with a maximum of three complete
cascade/layout passes. It keeps a single resident layout tree during
recomputation; neither SVG nor JS behavior changes. `M22_NO_CQ=1`
disables the additional query passes for diagnostics only.

CI must compare independent small/large containers and a generated
hidden block against explicit equivalent flow. Visible generated content
must remain visible. The existing frozen corpus is replayed on both builds,
and actual public GitHub/News screenshots and Chromium no-JavaScript
reference screenshots are included. This is not a claim of comprehensive
container query, inline formatting, or GitHub fidelity; the pass limit
and remaining differences are reported. Measure runtime and binary size
before considering promotion to the period-CPU gate.

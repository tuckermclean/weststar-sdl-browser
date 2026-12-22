# M20 — preserve styles and accept real document sizes

M19 actually fetched GitHub's stylesheets, but rejected eleven requests at
the 512 KiB total budget. Raising to 2 MiB applied more styling but still
rejected GitHub's 839 KB brand CSS repeatedly. HTML status 200 was also
misleading: HTML over 1 MiB was rejected regardless of HTTP success.

- Default HTML limit 4 MiB (explicit 1–8 MiB override with
  `M20_DOC_BUDGET_KIB`); clear byte budget vs HTTP status errors.
- Default cumulative CSS budget 4 MiB, single sheet 2 MiB, up to 64
  references; the old 512 KiB mode survives via `M19_CSS_BUDGET_KIB=512`.
- Reuse parsed identical URL/layer sheets without imports, but retain every
  occurrence at its original cascade position. One fetch and one rule tree.
- Conservatively prune an entire author rule only when every selector
  necessarily requires a positive class or ID absent from the static DOM.
  Includes template names; disables for quirks/XML; preserves global
  CSS metadata/at-rules, pseudo conditions, selectors with unknown predicates.
  `M20_NO_PRUNE=1` disables the optimization for pixel comparisons.
- Live tests github.com, a GitHub repository, news.google.com. Capture and
  report actual results, stylesheet reasons, and QEMU host RSS (not guest RAM).
- Previous navigation, direction-abort and frozen corpus pixel tests stay.

These caps are not 486 memory guarantees. The parser still materializes the
received HTML and a sheet before pruning; an accepted large or script-heavy
page may need too much memory for minimum-spec 486. No JavaScript, WebP,
video, or complete SVG implementation is added. A live success means the
browser did not reject/crash, not that the visual rendering is faithful.

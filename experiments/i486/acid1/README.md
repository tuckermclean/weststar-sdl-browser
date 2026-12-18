# W07d: Acid1 (Box Acid Test)

The canonical WPT copy is css/CSS2/css1/c5526c-display-000.xht with
support/css1test5526c.png. Both are retrieved by pinned Git blob hash.
https://github.com/web-platform-tests/wpt/blob/master/css/CSS2/css1/c5526c-display-000.xht

Run the same verified i486 Stele and Weststar round-two combined binaries
as Acid2, under QEMU-user at 800x480. Capture the untouched XHTML source
through the HTML-only driver, and separately an HTML transport adaptation
(removes XML CDATA delimiters/namespace and uses standards-mode HTML
doctype; authored styles and body unchanged). No geometry repairs or
missing resource substitutions. Save all actual PNGs, supplied reference,
raw source, adapted source, logs and two comparison sheets. Success of
the workflow means captures were attempted, not CSS1 conformance. The
reference explicitly excludes font rasterization and form widget differences.
No source engine changes or rebuilding; dedicated experiment/acid1 branch.

from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
def rep(a,b):
 global s
 assert s.count(a)==1,(a[:120],s.count(a))
 s=s.replace(a,b)
# A block pseudo with generated text needs its own block and inline child.
# Previously only empty content got a block, and a blockified inline span
# flattened the generated text into its label, ignoring height and visibility.
rep('''/* Returns a block box for a block-level pseudo-element with empty content, else NULL. */''',
    '''/* Returns a block box for a block-level pseudo-element, including generated text. */''')
rep('''    if (*cv->u.keyword) {
        char *resolved = resolve_pseudo_content(cv->u.keyword, host);
        gboolean empty = resolved && !*resolved;
        g_free(resolved);
        if (!empty) return NULL;
    }
    ns_display d = ns_css_display_of(ps);''',
    '''    ns_display d = ns_css_display_of(ps);''')
rep('''    collect_box_bg_image(pb, ps);
    return pb;
}''','''    collect_box_bg_image(pb, ps);
    if (*cv->u.keyword) {
        char *resolved = resolve_pseudo_content(cv->u.keyword, host);
        if (!resolved) { ns_box_free(pb); return NULL; }
        gboolean nonempty = *resolved != 0;
        g_free(resolved);
        if (nonempty) {
            ns_box *run = build_pseudo_inline_for(ps, host);
            if (run) {
                /* Parent supplies the pseudo's block geometry and visibility.
                 * The font and color travel in the inline attributes. */
                run->style = NULL;
                box_append_child(pb, run);
            }
        }
    }
    return pb;
}''')
# Blockification turns a flex/grid item's inline outer display into a block.
# Build its child flow, rather than collecting its *host* into a single run,
# when generated block children exist. Do not change ordinary inline items.
rep('''    ns_box *before_block = (s && s->before)
        ? build_pseudo_block_for(s->before, n) : NULL;
    if (before_block) box_append_child(item, before_block);

    ns_box *run = build_inline_run_no_abs_placeholders(n, n->next_sibling,
                                                       styles);''','''    ns_box *before_block = (s && s->before)
        ? build_pseudo_block_for(s->before, n) : NULL;
    ns_box *after_block = (s && s->after)
        ? build_pseudo_block_for(s->after, n) : NULL;
    if ((before_block && before_block->first_child) ||
        (after_block && after_block->first_child)) {
        /* These children participate independently in intrinsic width.
         * This is not a display:none or site-specific suppression. */
        if (before_block) ns_box_free(before_block);
        if (after_block) ns_box_free(after_block);
        if (pending_before && *pending_before) {
            box_append_child(item, *pending_before);
            *pending_before = NULL;
        }
        append_generated_flow(item, n, styles);
        return item;
    }
    if (before_block) box_append_child(item, before_block);

    ns_box *run = build_inline_run_no_abs_placeholders(n, n->next_sibling,
                                                       styles);''')
rep('''    ns_box *after_block = (s && s->after)
        ? build_pseudo_block_for(s->after, n) : NULL;
    if (after_block) box_append_child(item, after_block);

    if (!item->first_child''','''    if (after_block) box_append_child(item, after_block);

    if (!item->first_child''')
# Non-content pseudos and display:none never gain an inline fallback.
rep('''    if (!ps) return NULL;
    const ns_css_value *cv = ns_style_get(ps, NS_CSS_CONTENT);
    if (!cv || cv->kind != NS_CSS_V_KEYWORD || !cv->u.keyword) return NULL;
    gboolean inline_atomic''','''    if (!ps || ns_display_is_none(ns_css_display_of(ps))) return NULL;
    const ns_css_value *cv = ns_style_get(ps, NS_CSS_CONTENT);
    if (!cv || cv->kind != NS_CSS_V_KEYWORD || !cv->u.keyword) return NULL;
    gboolean inline_atomic''')
p.write_text(s)

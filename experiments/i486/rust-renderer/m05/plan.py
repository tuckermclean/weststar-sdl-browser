"""Purposeful memory witnesses: preserve actual replay assets and scroll deep."""
SCROLLS=(0,480,3600,9000,20000,480,0,480,0)
CASES=("blank","wikipedia-486","zen-214","cache-pressure--test","styles-repeated","styles-edge","band-effects")
VARIANTS=("weststar-session","weststar-audit-stage","weststar-audit-profile")
PREFIX=("start","input","html_parse","dom_ownership","setup","stylesheet_parse","cascade","after_author","after_css","layout","release")
TEARDOWN=("output","drop_paint_layouts","free_boxes","drop_layout_pool","free_styles","free_dom","drop_css_cache","cleanup")
PHASES=PREFIX+("idle",)*len(SCROLLS)+TEARDOWN

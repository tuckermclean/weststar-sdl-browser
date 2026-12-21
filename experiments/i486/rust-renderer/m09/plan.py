"""Purposeful memory witnesses: preserve actual replay assets and scroll deep."""
SCROLLS=(0,480,3600,9000,20000,480,0,480,0)
CASES=("wikipedia-486","blank","zen-214","cache-pressure--test","styles-repeated","styles-edge","band-effects")
PREFIX=("start","input","html_parse","dom_ownership","setup","stylesheet_parse","cascade","after_author","after_css","layout","release")
TEARDOWN=("output","drop_paint_layouts","free_boxes","drop_layout_pool","free_styles","free_dom","drop_css_cache","cleanup")
PHASES=PREFIX+("idle",)*len(SCROLLS)+TEARDOWN
CASES=CASES+("value-payloads","inline-payloads",)
VARIANTS=("weststar-layout","weststar-sparse","weststar-layout-profile","weststar-sparse-profile")
COLD_CASES=("wikipedia-486","blank")

COLD_TRIALS=tuple((f"12m-sparse-{i}",12,VARIANTS[1]) for i in (1,2))+tuple((f"10m-control-{i}",10,VARIANTS[0]) for i in (1,2))+tuple((f"10m-sparse-{i}",10,VARIANTS[1]) for i in (1,2))

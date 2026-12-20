"""Shared scroll sequence for the oracle and guest. Values are requested offsets."""
SCROLLS=(0,64,128,480,960,1800,3600,6000,9000,20000,1800,480,0,480,0,480,0)
GUEST_CASES=("blank","wikipedia-486","zen-213","zen-214","zen-218","cache-pressure--test","cache-reuse--test",
             "styles-repeated","styles-edge","band-position","band-effects","band-overlap")
STAGE_CASES=("wikipedia-486","band-position","band-effects")
LONG_CASES=("wikipedia-486","zen-213","zen-214","zen-218","band-position","band-effects","band-overlap")
SHORT_SCROLLS=(0,480,0)
# Drift is measured at the same offset, after a full initial traversal.
MAX_REVISIT_ANON_GROWTH_KIB=256

SCROLLS=(0,480,3600,9000,20000,480,0,480,0)
CASES=("wikipedia-486","blank","zen-214","cache-pressure--test","styles-repeated","styles-edge","band-effects","value-payloads","inline-payloads")
COLD_CASES=("wikipedia-486","blank")
VARIANTS=("weststar-sparse","weststar-mark","weststar-sample")
MODES=dict(zip(VARIANTS,("control","mark","sample")))
# 12 MiB calibration, 11 MiB midpoint, two independent 10 MiB replications.
TRIALS=tuple((f"{ram}m-{MODES[v]}-{i}",ram,v,CASES if ram==128 else COLD_CASES)
             for ram,n in ((128,1),(12,1),(11,1),(10,2)) for v in VARIANTS for i in range(1,n+1))

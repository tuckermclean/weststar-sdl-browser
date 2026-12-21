SCROLLS=(0,480,3600,9000,20000,480,0,480,0)
CASES=("wikipedia-486","blank","zen-214","cache-pressure--test","styles-repeated","styles-edge","band-effects","value-payloads","inline-payloads")
COLD_CASES=("wikipedia-486","blank")
VARIANTS=("weststar-sparse","weststar-empty","weststar-mark","weststar-empty-mark","weststar-control-profile","weststar-compact-profile")
MODES=dict(zip(VARIANTS,("control","candidate","control-mark","candidate-mark","control-profile","candidate-profile")))
TRIALS=tuple((f"128m-{MODES[v]}-1",128,v,CASES) for v in VARIANTS)+tuple(
    (f"{ram}m-{MODES[v]}-{i}",ram,v,COLD_CASES)
    for ram,n in ((12,1),(11,1),(10,2)) for i in range(1,n+1) for v in VARIANTS[:4])

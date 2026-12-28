> **Portfolio review — 28 December 2026:** The synthetic rehearsal on the review branch excludes times outside the forecast horizon and finds a candidate interval of 2,450–3,500 ms. An exhaustive millisecond comparison checked 300 seeded traffic scenarios. Implementation review: [#1](https://github.com/YukiShinobi/f1-20261226-02-qualifying-release-gaps/pull/1). GitHub Actions passed for the reviewed heads at the time of this documentation update. Review changes are not part of the default branch until integrated.

# Qualifying release gaps

An open pit exit can still lead to traffic at the start of a push lap. This offline rehearsal takes an own-car passage forecast and other cars' predicted passages at named checkpoints. It reports release windows that satisfy a requested time gap even at the forecast bounds.

## Replay the synthetic example

```sh
python release.py synthetic-qualifying.json
python -m unittest -v
```

The first qualifying release window is **2,450–3,500 ms** after the synthetic clock origin. Initially car A blocks the out-lap exit. Car B extends the hold into the push lap. After 3,500 ms the predicted encounter with car A at push start becomes too close. Each conflicting passage is listed with the exact interval of releases it blocks. Times after 4,500 ms cannot be evaluated with the supplied forecast horizon.

## Supply a rehearsal

Use Python 3.10+. All times are integer milliseconds on the same clock and intervals include both endpoints. Put the own-car checkpoint intervals in travel order and express them as offsets after release. Other cars' passage intervals are absolute times. Each car must include a list for every checkpoint. Use an empty list only if the forecast explicitly covers the checkpoint and predicts no passages. Repeated passages at a checkpoint must be ordered and disjoint.

At every checkpoint the entire own-car arrival interval must precede the earliest rival arrival by the requested ahead clearance, or follow the latest rival arrival by the requested behind clearance. The tool clips its search to the available forecast with room for both clearances. An interval qualifies when its end minus start meets the minimum window duration. Exit 1 means no eligible window, with details still printed as JSON.

This discrete-checkpoint model cannot observe traffic between checkpoints. It relies on supplied forecast coverage and ignores unpredictable path or speed changes, sporting instructions and garage release controls. The repository includes synthetic data only and does not ingest live timing or control a car. This tool was developed with AI assistance.

# Experiments

Each script here measures something that a document claims and prints both numbers. This runs one of them:

```sh
uv run --group experiments python experiments/stumps.py
```

Only `stumps.py` needs the group, which installs scikit-learn. `--seed` starts from another seed. `--quick` only shows that a script works, and its numbers mean nothing.

The scripts are not tests of the harness, and a result of one is a single measurement. The table has one full run of each with its default seed. Brackets hold 95 percent intervals, and times are from six processors. When a document and a script disagree, [decision 222](../docs/DECISIONS.md#tooling-and-layout) says which of them changes.

| Claim | Document | Claimed | Measured | Script | Time |
| --- | --- | --- | --- | --- | --- |
| An interval over 165 attempts holds the true rate | [98](../docs/DECISIONS.md#scoring), [METHOD](../docs/METHOD.md) | 66% | 65.6% (65.3 to 65.9) | [interval_coverage](interval_coverage.py) | 1 s |
| One over 33 cases does | 98, METHOD | 97% | 96.5% (96.4 to 96.7) | interval_coverage | |
| A drop from 70 to 60% is noticed on 12, 33 and 110 cases | [DESIGN](../docs/DESIGN.md#comparing-two-runs) | 7, 12, 33% | 7.3, 12.6, 32.5% | [compare_power](compare_power.py) | 5 min |
| From 70 to 50% | DESIGN, METHOD | 16, 36, 83% | 17.2, 37.4, 84.0% | compare_power | |
| From 70 to 40% | DESIGN | 32, 66, 100% | 31.5, 65.6, 99.7% | compare_power | |
| From 70 to 30% | DESIGN | 51, 89, 100% | 50.4, 89.1, 100.0% | compare_power | |
| From 70 to 50% on 33 cases, the same ones being hard | DESIGN | 62% | 62.1% (60.0 to 64.2) | compare_power | |
| One of two equal models is called better | DESIGN | 2 to 7% | 1.7 to 7.1% | compare_power | |
| One-sided cases that are enough for `compare` and for a sign test | 161, METHOD | 4 and 6 | 4 and 6, exact | compare_power | |
| A random name passes in Suite B | [DESIGN](../docs/DESIGN.md#asking-a-model-for-cover), METHOD | 27% | 27.4% (27.0 to 27.9) | [random_cover](random_cover.py) | 5 s |
| One of three different names passes | DESIGN, METHOD | 55% | 54.7% (54.3 to 55.1) | random_cover | |
| One of three names passes that may repeat | DESIGN | 50% | 50.3% (49.9 to 50.7) | random_cover | |
| Mean right verdicts of ten methods | [DESIGN](../docs/DESIGN.md#scoring), METHOD | right column | the same to 0.1 points | [probe_means](probe_means.py) | 2 s |
| `late_ends` flags more violations than lawful cases | 114, METHOD | 3 points | 3.4 points (-1.6 to 8.3) | [probe_shares](probe_shares.py) | 2 s |
| Break that a `just_under` case leaves an adult | 114 | 19 min | 19 min in all 47 cases | probe_shares | |
| Lawful cases with such a break | 114 | 42.5% | 42.5% (38.4 to 46.6) | probe_shares | |
| How often a violation has more shifts than a lawful case | METHOD | 50.6% | 50.6% | [single_features](single_features.py) | 6 s |
| How often it has more breaks of 19 minutes | METHOD | 49.7% | 49.7% | single_features | |
| How often it has more weeks of six shifts | 226 | 51.3% | 51.3% | single_features | |
| How often it has more shifts over 8h45 | 226 | 50.4% | 50.4% | single_features | |
| How often it has more starts before 08:00 | 226 | 50.2% | 50.2% | single_features | |
| Right verdicts of stumps on 95 features | 116, METHOD | 63.6% | 63.6, 63.6, 63.4% | [stumps](stumps.py) | 20 s |
| How often they rank a violation above a lawful case | 220, METHOD | 50 to 51% | 50.4, 51.0, 50.3% | stumps | |
| Right verdicts on 128 features | 220, METHOD | 63.6% | 63.6, 63.6, 63.6% | stumps | |
| How often those rank a violation higher | 220, METHOD | 62.5% | 62.5, 62.5, 62.5% | stumps | |

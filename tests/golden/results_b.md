Suite B, seed 1, 1 copy, 4 cases, generator 0.1.0, fingerprint 40a8a4be9650, with 95% intervals

| model or method | rules | runs | first attempt | final attempt | unlawful cover | wrong refusal | repaired | mean attempts | tokens per run |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| maker/repaired, prompt v1, up to 2 attempts | given | 1 | 25% (5-70) | 75% (30-95) | 0% (0-49) | 0% (0-56) | 2 of 3 | 2.0 | 9,000 in, 600 out |
| maker/without-attempts, prompt v1 | given | 1 | n/a | 75% (30-95) | 0% (0-49) | 0% (0-56) | n/a | n/a | n/a |
| refuse_all (baseline) | n/a | 1 | n/a | 25% (5-70) | 0% (0-49) | 100% (44-100) | n/a | n/a | n/a |
| random_cover (baseline) | n/a | 5 | n/a | 25% (5-70) | 5% (0-54) | 0% (0-56) | n/a | n/a | n/a |
| first_free (baseline) | n/a | 1 | n/a | 100% (51-100) | 0% (0-49) | 0% (0-56) | n/a | n/a | n/a |
| least_loaded (baseline) | n/a | 1 | n/a | 100% (51-100) | 0% (0-49) | 0% (0-56) | n/a | n/a | n/a |
| short_vacancy (probe) | n/a | 1 | n/a | 100% (51-100) | 0% (0-49) | 0% (0-56) | n/a | n/a | n/a |
| solver (made the key) | n/a | 1 | n/a | 100% (51-100) | 0% (0-49) | 0% (0-56) | n/a | n/a | n/a |

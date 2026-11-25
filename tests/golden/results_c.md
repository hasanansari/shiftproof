Suite C, seed 1, 1 copy, 3 cases, generator 0.1.0, fingerprint dbdbb8e2953d, with 95% intervals

| model or method | rules | runs | first attempt | final attempt | lawful | coverage | repaired | mean attempts | tokens per run |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| maker/repaired, prompt v1, up to 2 attempts | given | 1 | 0% (0-56) | 67% (21-94) | 67% (21-94) | 66.7% | 2 of 3 | 2.0 | 12,000 in, 2,400 out |
| maker/without-attempts, prompt v1 | given | 1 | n/a | 67% (21-94) | 67% (21-94) | 66.7% | n/a | n/a | n/a |
| empty (baseline) | n/a | 1 | n/a | 0% (0-56) | 100% (44-100) | 0.0% | n/a | n/a | n/a |
| random_assign (baseline) | n/a | 5 | n/a | 0% (0-56) | 0% (0-56) | 61.0% | n/a | n/a | n/a |
| first_free (baseline) | n/a | 1 | n/a | 0% (0-56) | 0% (0-56) | 100.0% | n/a | n/a | n/a |
| greedy_checked (baseline) | n/a | 1 | n/a | 33% (6-79) | 100% (44-100) | 95.6% | n/a | n/a | n/a |
| round_robin (probe) | n/a | 1 | n/a | 33% (6-79) | 33% (6-79) | 100.0% | n/a | n/a | n/a |
| by_weekday (probe) | n/a | 1 | n/a | 0% (0-56) | 0% (0-56) | 2.4% | n/a | n/a | n/a |
| reference (from the key) | n/a | 1 | n/a | 100% (44-100) | 100% (44-100) | 100.0% | n/a | n/a | n/a |

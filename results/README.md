# Results

Each directory here belongs to one set of cases and is named after the seed and the number of copies. Suite A is in `a/`, Suite B in `b/` and Suite C in `c/`. A directory holds the `manifest.json` of the set and an answers file for each run of a model. The cases and the key are left out, because they can be built again from the manifest.

```sh
uv run shiftproof results verify
uv run shiftproof results table
```

`verify` builds the sets again and proves that each file is a set of answers to these exact cases. It cannot tell whether a model was really run.

A change to what a set contains must come before the results that use it. It gives the set a new fingerprint, so `verify` fails for every file that was stored for the old one, and the models have to be run again. The cases of Suite A were last changed while this directory was empty ([decision 227](../docs/DECISIONS.md#stored-results)).

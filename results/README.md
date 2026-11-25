# Results

Each directory here belongs to one set of cases and is named after the seed and the number of copies. Suite A is in `a/`, Suite B in `b/` and Suite C in `c/`. A directory holds the `manifest.json` of the set and an answers file for each run of a model. The cases and the key are left out, because they can be built again from the manifest.

```sh
uv run shiftproof results verify
uv run shiftproof results table
```

`verify` builds the sets again and proves that each file is a set of answers to these exact cases. It cannot tell whether a model was really run.

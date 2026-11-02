# Design

This is how shiftproof is meant to work. The types, the interfaces and one rule exist so far.

## Agents propose, code decides

A model is only ever asked for a rota. Its answer is validated as JSON against typed models, and an answer that does not validate never reaches a rule. Every check and all arithmetic are plain deterministic code. No model scores compliance, so a result can be reproduced and traced to the rule that produced it.

## Determinism

The same rota and configuration must give the same findings. A rota cannot change after validation. Each shift time keeps a fixed UTC offset, so a duration is real elapsed time even across a clock change. Findings have a total sort order.

A shift belongs to one business date: the local date, in the rota's time zone, on which it starts.

## Rules

A rule takes a rota and a jurisdiction's configuration and returns findings. A decorator registers it. Each finding is either a violation or a case that needs review, and carries a citation. Daily rest is the only rule so far.

## Jurisdictions

Great Britain comes first. Adding Ireland should take configuration alone, so anything that differs between the two belongs in configuration and not in rule code. US law is out of scope.

## Offline core, optional models

The core package runs with no network and no API key. Model access will be an optional extra built on Inspect AI, usable with hosted and local models from any provider, including small ones. The core never imports it.

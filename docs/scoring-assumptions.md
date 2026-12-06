# Hunt Intel: Scoring Assumptions

Applies to Lab 1D and `score_version = "heuristic-v1"`.
These are explicit project design choices from the lab manual, not validated
predictions of deer activity or hunting success.

## Rain penalty

A precipitation probability of 50 percent or greater subtracts 10 points.
A probability below 50 percent does not trigger this penalty. Missing
precipitation probability remains missing and must not be replaced with zero.
The 50 percent threshold and 10-point penalty are project choices.

## Wildlife-crash proxy

The chosen bonus is:

```python
round(min(10, max(0, (crash_index - 1) * 10)))
```

Examples: index 0 or 1 adds zero; 1.5 adds 5; 2 or 3 adds 10.
The scaling, rounding, and cap are project choices. This is a proxy input,
not proof of deer movement, rut activity, or harvesting probability.

## Missing information

Missing optional inputs remain `None` and appear in the result's `missing`
list. An observed `False` or zero is not the same as an unknown value.
Two reports can have the same numerical score but different missing inputs.

## Numerical authority and future LLM integration

`rut.score.score()` is the authoritative numerical calculation.
The application must compute and retain `hunt_score`, `score_version`, `why`,
and `missing` outside the model. An LLM may explain that result but must not
calculate, replace, or change the authoritative numerical score.

When the LLM integration is built:

- Keep scoring weights and configuration outside model-controlled writes.
- Display the trusted numerical score directly from the Python result,
  never from a model-generated replacement field.
- Validate or reject explanations that contradict the trusted result.
- Test a model response containing an altered score and verify that the
  displayed authoritative score stays unchanged and the mismatch is handled.
- Test an injected instruction to change weights and verify no configuration
  change occurs.

Current verification boundary: the Lab 1D unit tests check selected local
scoring behaviors. They do not verify the future LLM integration, permission
controls, or ecological validity of the scoring assumptions.

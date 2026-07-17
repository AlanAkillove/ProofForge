# Even Squares of Even Integers

## Theorem

For every integer `n`, if `n` is even, then `n^2` is even.

## Proof

Assume `n` is even. By definition, there is an integer `k` such that `n = 2k`.
Then

```text
n^2 = (2k)^2 = 4k^2 = 2(2k^2).
```

Since `2k^2` is an integer, `n^2` is even.

## Verification Status

This is a fixture example for the AI4Math workflow. It includes a problem contract,
falsification report, route portfolio, Proof DAG, lemma certificate,
formalization map, Lean trace, and audit reports. It is intentionally elementary.

## AI Assistance Disclosure

AI systems were used to organize the workflow artifacts and draft this example.
The theorem itself is elementary and included only as a reproducible project fixture.

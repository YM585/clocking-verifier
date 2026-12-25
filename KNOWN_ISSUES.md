# Known issues

## 1. The T2 conditional round bound is machine-checked as a statement, but its current premises cannot all hold (open)

Added 2026-12-25. Status: **open**. Fix in progress; nothing has been published yet.

### What is unaffected

The v0.1.1 verifier and the frozen bundle are unchanged. A `supports` verdict on
`fixtures/Clocking_Paper1_v1.22_r10_20261219.zip`
(SHA-256 `a77da8bfaae2e3e020e5918803ec0ff2a284d8a9cff1dca51736bdd2f4f8f2b1`)
still means exactly what it meant before: the bundle matches that hash, the pinned
source builds, the 10 audits run, and the 22 declaration probes pass.

The Lean statement `Clocking.ct_t2_conditional_conclusion_roundRobin` exists, is
proved without `sorry`, and its axiom dependencies are unchanged.

### What is wrong

The theorem is an implication with many premises. A later machine-checked audit
(not part of v0.1.1 and not yet published) proves that a subset of those premises
is jointly inconsistent: the timed round-robin model, a quorum of correct members
containing a stable correct coordinator, the bounded liveness / completeness /
nack / advance / status premises, an initial reached window, and the bounded
Phase-2 premise (`CtBoundedPhase2After`). The audit theorem is
`ct_roundRobin_live_or_crashed_gate_inconsistent`; it uses none of the later
Phase-3, Phase-4 or delivery premises.

So no run satisfies all the premises of the theorem. As currently stated the
theorem is true only vacuously, and it does not support a non-vacuous
conditional termination result. Two sibling results in the bundle also take
`CtBoundedPhase2After` and `CtBoundedPhase4After` as premises (the crash and
local-window T2 variants); treat every conditional T2 result as affected until
each one has been re-checked.

### Why the verifier does not catch this

`paper.identifiers` only confirms that the declared identifiers exist. A
`supports` verdict means "this frozen artifact reproduces as declared". It does
not mean that the premises of a theorem are satisfiable, nor that an informal
claim in the paper is non-vacuous.

### Effect on the claims table

| Claim | Previous status | Current status |
| --- | --- | --- |
| T2 conditional round bound (`Clocking.ct_t2_conditional_conclusion_roundRobin`) | machine-checked | statement machine-checked; premises inconsistent at the current interface |
| Conditional T2 variants that assume the bounded Phase-2 / Phase-4 interfaces | machine-checked | statement machine-checked; non-vacuity not re-checked |

We have no evidence that the other rows (T1, Figure 6, CtJudge, T3-Core, E4–E6)
are affected. This notice does not re-verify them either.

### Effect on the paper

In *The Clocking Problem* (Zenodo v1.5, https://doi.org/10.5281/zenodo.25467923)
the affected passages are the T2 conditional termination result and the places
that restate it (the abstract's Tier 2 statement, the contribution list, Tables
1–2, §5.2–5.3 and the conclusion). Until a corrected version is published, please
do not cite the T2 conditional round bound as a substantive termination result.

### What is being done

A revised interface with explicit freshness premises, a candidate model, and an
erratum are under internal review. They are **not** published, and the public
release, the Zenodo record and this repository's frozen bundle are not modified.
This file will be updated when a reviewed replacement is available.

### For re-runners

- Re-running the frozen r10 bundle and getting `supports` is still a valid and
  welcome reproduction result.
- Finding that a `supports` verdict can be produced for a bundle whose theorem
  premises are inconsistent is not a verifier bug: the verifier was never
  designed to test non-vacuity. It is a known limitation, recorded here.

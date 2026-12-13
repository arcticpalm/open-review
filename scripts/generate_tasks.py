#!/usr/bin/env python3
"""Deterministically generate tasks/TASK-NNNN.md from the specs below.

Run from the repository root:  python3 scripts/generate_tasks.py
Re-running reproduces the same files, so the task list can be audited.
"""
import glob
import os
import re
import sys

A = "PIN-R0-A1"
PAPER = "the pinned paper (PIN-R0-A1)"

# (pin, lane, weight_ceiling, title, scope, inputs, deliverable, done_when)
TASKS = [
    # ---------------- R0-A: derivation ----------------
    (A, "derivation", "major", "Frame fields on the 3-sphere are curl eigenfields",
     "On the round 3-sphere of radius R with the frame X_a = lambda e_a / R (page 1), check the bracket [X_a, X_b] = (2/R) eps_abc X_c, zero divergence, and curl X_a = -(2/R) X_a. State your orientation and sign conventions.",
     f"{PAPER}, page 1.",
     "error or survives-test",
     "An independent derivation, a computer-algebra script, or a Lean proof is attached."),
    (A, "derivation", "major", "The stated E and B fields satisfy the source-free Maxwell equations",
     "With E and cB as defined on page 1 and omega = 2c/R, check all four source-free Maxwell equations on R x S^3, signs included. Do not assess any physical interpretation.",
     f"{PAPER}, page 1. Result of the curl task if available.",
     "error or survives-test",
     "Each of the four equations is checked explicitly, by hand or by script."),
    (A, "derivation", "major", "Which quotients of the 3-sphere carry the field",
     "Determine every finite subgroup G of SU(2), acting on the left, for which the frame and therefore the field descends to S^3/G. State plainly whether the construction singles out the binary icosahedral group.",
     f"{PAPER}, page 1 (proof paragraph).",
     "error, survives-test or prior-art",
     "The list of admissible groups is given with a proof or a reference."),
    (A, "derivation", "major", "Is the energy E_n derived or imposed",
     "The theorem states the total field energy is exactly E_n. Show how the total energy depends on the amplitude A_n and whether Maxwell's equations fix A_n. State whether E_n is an output of the construction or an input.",
     f"{PAPER}, page 1; page 26 (the remark that n changes amplitude but not geometry).",
     "error or survives-test",
     "The dependence of energy on amplitude is shown explicitly."),
    (A, "derivation", "minor", "Volume, curvature and the ratio 120/pi^2",
     "Verify Vol = 2 pi^2 R^3 / 120, scalar curvature 6/R^2, and 2R^3/V = 120/pi^2 for S^3_R / I*.",
     f"{PAPER}, page 1.",
     "error or survives-test",
     "Each value is derived or computed."),
    (A, "derivation", "minor", "Energy flow along Seifert fibres and the return periods",
     "Check that the Poynting vector is -c u X_3, that regular fibres close after length pi R, and the exceptional-fibre periods T/2, T/3, T/5 claimed on page 26.",
     f"{PAPER}, pages 1 and 26.",
     "error or survives-test",
     "Fibre lengths are derived from the group action."),
    (A, "derivation", "major", "The bounce solution of the Friedmann equation",
     "For k = +1, Lambda = 0 and a fluid with u = 60 beta / (pi^2 a) and p = -2u/3, check that a(t) = c^2/A + A t^2/4 with A = 160 G beta / (pi c^2) solves the Einstein equations (page 3).",
     f"{PAPER}, page 3.",
     "error or survives-test",
     "Both Friedmann equations and the conservation law are checked."),
    (A, "derivation", "major", "Is the cosmology sourced by the electromagnetic field",
     "Compute the pressure of the page-1 Maxwell field from its stress tensor and compare it with p = -2u/3 assumed on page 3. State whether the page-3 fluid can be the page-1 field.",
     f"{PAPER}, pages 1 and 3.",
     "error or survives-test",
     "The equation of state of the Maxwell field is derived and compared."),
    (A, "derivation", "minor", "The conformal-time integral equals 2 pi",
     "Check the claim that the integral of c dt / a(t) over all t equals 2 pi (page 4), including units.",
     f"{PAPER}, page 4.",
     "error or survives-test",
     "The integral is evaluated, by hand or script."),
    (A, "derivation", "major", "The step from finite divisor sums to the zeros of the zeta function",
     "Page 13 ends with: Xi(z) = 0 implies |n^z| = 1 implies Re z = 0. Identify exactly which earlier statement is used and whether the implication follows for the zeta function, as opposed to the finite sums Phi_n.",
     f"{PAPER}, page 13.",
     "error or survives-test",
     "The logical dependency is written out step by step."),
    (A, "derivation", "minor", "What the page-22 theorem adds to von Koch's criterion",
     "Page 22 states an equivalence between the Riemann hypothesis, a bound on log lcm(1..N) - N, and a unit-circle condition. State which parts are the classical von Koch (1901) criterion restated and whether anything new is proved.",
     f"{PAPER}, page 22.",
     "prior-art, error or survives-test",
     "Each equivalence is matched to a reference or shown to be elementary."),
    # ---------------- R0-A: reproduction ----------------
    (A, "reproduction", "minor", "Recompute the energy scale and geometric constants",
     "From CODATA 2022 inputs in baseline/R0.yml, recompute E* = 120 m_e c^2 / (alpha pi^2), R = 2 hbar c / E*, omega and Vol(g) and compare with page 2.",
     f"{PAPER}, page 2; baseline/R0.yml constants.",
     "non-reproduction or survives-test",
     "A script prints each value beside the paper's value."),
    (A, "reproduction", "minor", "Recompute the particle table",
     "For rows 4 to 60 of the page-2 table, recompute E(x) = E*(1 + 1/x) from the listed x and compare with the listed energy. Flag any row that differs by more than rounding.",
     f"{PAPER}, page 2.",
     "non-reproduction or survives-test",
     "A script reproduces or corrects every row; the x expressions are listed in a data file."),
    (A, "reproduction", "minor", "Recompute the zeta-zero ratio and the Planck ratio",
     "Recompute (gamma_3 - gamma_1) / (gamma_3 - gamma_2) from the first three zeta zeros, and pi^4 / (30 zeta(3)), and compare with page 16.",
     f"{PAPER}, page 16.",
     "non-reproduction or survives-test",
     "A script prints both values to nine digits."),
    (A, "reproduction", "minor", "Recompute the horizon and volume relations",
     "Recompute the ratio 6400/pi^2 (page 7, Q10) and the coefficient in V_min as a function of horizon entropy in bits (page 7, Q12).",
     f"{PAPER}, pages 6 and 7.",
     "non-reproduction or survives-test",
     "Both are re-derived symbolically."),
    # ---------------- R0-A: data ----------------
    (A, "data", "major", "Table rows against measured masses, in units of uncertainty",
     "For each row 4 to 60, compare the calculated energy with the Particle Data Group central value and its quoted uncertainty. Report each miss in standard deviations.",
     f"{PAPER}, page 2; current Particle Data Group listings.",
     "data-conflict or survives-test",
     "A table of row, calculated, measured, uncertainty and miss in sigma, with the source of each measured value."),
    (A, "data", "minor", "Provenance of the neutrino rows",
     "Rows 1 to 3 quote 'PDG central masses' for the three neutrino flavours. Establish whether such values exist in the Particle Data Group listings and, if not, where the quoted numbers come from.",
     f"{PAPER}, page 2; Particle Data Group neutrino listings.",
     "data-conflict, error or survives-test",
     "Each quoted value is traced to a source or shown to have none."),
    (A, "data", "minor", "The background-temperature number against measurement",
     "Compare 2.726655 (page 16) with the measured microwave background temperature and its uncertainty. State whether a pure number can predict a quantity in kelvin, and what that implies.",
     f"{PAPER}, page 16; Fixsen (2009), cited in the paper.",
     "data-conflict, error or survives-test",
     "The measured value, its uncertainty and the miss are stated with a source."),
    (A, "data", "major", "Does the model return its own input",
     "The electron mass is an input to E*. Compare the electron row output with that input and with the measurement uncertainty of the electron mass.",
     f"{PAPER}, pages 1 and 2; baseline/R0.yml constants.",
     "error, data-conflict or survives-test",
     "Input, output and difference are computed by script."),
    (A, "data", "minor", "Rows whose target is not a sharply defined mass",
     "List the table rows matched to quantities without a sharp mass (for example scheme-dependent quark masses and broad resonances). For each give the Particle Data Group range or uncertainty.",
     f"{PAPER}, page 2; Particle Data Group listings.",
     "data-conflict or survives-test",
     "Each such row has its range and source."),
    # ---------------- R0-A: null tests ----------------
    (A, "null-test", "major", "Chance-fit test with a small vocabulary",
     "Fit 2,000 random masses, log-uniform between 100 and 10,000 MeV, with x drawn from fractions of 5-smooth integers times integer powers of pi, using E = E*(1 + 1/x). Report the distribution of best errors and compare with the paper's table. This re-runs leads/LEAD-0005.",
     f"{PAPER}, page 2; leads/evidence/chance_fit.py.",
     "chance-fit or survives-test",
     "Script, seed, vocabulary size and the two medians are attached."),
    (A, "null-test", "major", "Size of the paper's own expression vocabulary",
     "Enumerate the forms of x used in the table (rationals, powers of pi, square roots, named constants, sums). Estimate how many expressions of equal or lower complexity exist.",
     f"{PAPER}, page 2.",
     "chance-fit or survives-test",
     "A complexity measure is defined and the count is produced by script."),
    (A, "null-test", "major", "Target density in the particle listings",
     "Given the number of particle states with central masses between 100 MeV and 10 GeV, compute the probability that a random energy lies within 0.02 percent of some state.",
     "Particle Data Group listings.",
     "chance-fit or survives-test",
     "The state list, the script and the probability are attached."),
    (A, "null-test", "minor", "Do the integer levels match anything",
     "The theorem supplies levels for integer n >= 2 only. Count how many of the first 200 integer levels fall within one standard deviation of a listed particle mass, and compare with the chance expectation.",
     f"{PAPER}, pages 1 and 2; Particle Data Group listings.",
     "chance-fit or survives-test",
     "Counts and chance expectation are computed by script."),
    # ---------------- R0-A: prior art, experiment ----------------
    (A, "prior-art", "minor", "Earlier publications of this Maxwell solution",
     "Find the earliest publications of constant-magnitude, left-invariant source-free Maxwell solutions on the 3-sphere and on its quotients.",
     f"{PAPER}, page 1.",
     "prior-art",
     "Each reference is linked, with the equation that matches."),
    (A, "experiment", "minor", "Does the paper make a prediction that could fail",
     "Extract every statement in the paper that could be contradicted by a measurement not used to build it. For each, name the measurement. If there are none, say so.",
     f"{PAPER}, all pages.",
     "survives-test, error or experiment-proposal",
     "A list of page, statement and the measurement that would test it."),
    # ---------------- R0-B: electromagnetic memory ----------------
    ("PIN-R0-B1", "prior-art", "minor", "Every proposal and any measurement of electromagnetic memory",
     "List every published proposal to measure electromagnetic memory, with apparatus and stated signal size, and any reported measurement.",
     "PIN-R0-B1, PIN-R0-B2, PIN-R0-B3 and their citing papers.",
     "prior-art",
     "Each entry links to its paper; an empty search for measurements is documented with the queries used."),
    ("PIN-R0-B3", "reproduction", "minor", "Reproduce the kick formula for a simple source",
     "Re-derive the residual velocity (kick) given to a test charge for the simplest source treated in PIN-R0-B3, and evaluate it numerically for one example.",
     "PIN-R0-B3.",
     "non-reproduction or survives-test",
     "Derivation and a script with one worked number."),
    ("PIN-R0-B1", "experiment", "major", "A signal number for the pulsed-antenna scheme",
     "For the scheme in PIN-R0-B1, compute the expected kick for one named, commercially available pulsed microwave source and one antenna geometry. Give the number with units.",
     "PIN-R0-B1; manufacturer data sheet for the source you choose.",
     "experiment-proposal",
     "Signal number, derivation, and the data sheet link."),
    ("PIN-R0-B1", "experiment", "major", "A noise budget for the pulsed-antenna scheme",
     "For one named, existing receiver or charge-detection method, compute the noise floor over the measurement window of the PIN-R0-B1 scheme and the measuring time needed for a signal-to-noise ratio of 5.",
     "PIN-R0-B1; result of the signal-number task if available.",
     "experiment-proposal",
     "Noise sources are itemised with numbers and references."),
    ("PIN-R0-B2", "experiment", "major", "Signal size for the superconducting scheme",
     "For the detection setup suggested in PIN-R0-B2, estimate the observable (phase or charge flow) for one realistic source and compare with the sensitivity of an existing device.",
     "PIN-R0-B2.",
     "experiment-proposal",
     "Observable, number, device and reference."),
    # ---------------- R0-C: cosmic topology ----------------
    ("PIN-R0-C2", "prior-art", "minor", "Which quotients of the 3-sphere are already constrained",
     "List the quotients of the 3-sphere for which observational limits have been published, with the method and the limit.",
     "PIN-R0-C1, PIN-R0-C2, PIN-R0-C3 and references therein.",
     "prior-art",
     "A table of manifold, method, limit and reference."),
    ("PIN-R0-C3", "prior-art", "minor", "What public code exists for cosmic-topology searches",
     "Locate publicly released software for eigenmodes and correlation matrices on non-trivial topologies. State what each computes and for which manifolds.",
     "PIN-R0-C1, PIN-R0-C3.",
     "prior-art",
     "Repository links with a one-line description each."),
    ("PIN-R0-C2", "reproduction", "minor", "Laplacian spectrum of the Poincaré dodecahedral space",
     "Compute the eigenvalues and multiplicities of the scalar Laplacian on S^3/I* for wavenumbers k up to 60, and check them against a published table.",
     "Any published spectrum of spherical space forms; cite it.",
     "non-reproduction or survives-test",
     "Script, output table and the reference compared against."),
    # ---------------- R0-B: electromagnetic memory, Season 1 additions ----------------
    ("PIN-R0-B3", "derivation", "major", "Derive the kick from Maxwell's equations and state when it is non-zero",
     "Starting from Maxwell's equations, derive the residual velocity given to a distant test charge after a burst of radiation has passed. State the conditions on the source under which the kick is non-zero, and separate the part that falls off as 1/r from near-field terms.",
     "PIN-R0-B3, PIN-R0-B2.",
     "error or survives-test",
     "A self-contained derivation with each assumption named."),
    ("PIN-R0-B2", "derivation", "minor", "The kick as the zero-frequency limit of the radiated field",
     "Show the relation between the memory kick and the zero-frequency limit of the radiated field, as PIN-R0-B2 states it. State what a detector with a low-frequency cutoff would miss.",
     "PIN-R0-B2, PIN-R0-B3.",
     "error or survives-test",
     "A derivation and one numerical illustration."),
    ("PIN-R0-B1", "data", "major", "Could an existing recording already contain the effect",
     "List instruments or public datasets that record the time-integrated electric field of a transient radiating source at a known distance. For each, state whether its bandwidth and baseline stability could show a 1/r kick, and what would mimic one.",
     "PIN-R0-B1; the datasets you find, each with an access link.",
     "data-conflict, survives-test or experiment-proposal",
     "A table of dataset, access link, bandwidth and verdict."),
    ("PIN-R0-B1", "experiment", "major", "How long a finite antenna imitates an infinite one",
     "PIN-R0-B1 argues that a long dipole antenna acts as an infinite one if the kick is measured quickly. For an antenna of length L and a detector at distance d, compute the time window in which that holds and the size of the error outside it.",
     "PIN-R0-B1.",
     "experiment-proposal, error or survives-test",
     "The window as a formula and for one numerical case."),
    ("PIN-R0-B1", "experiment", "major", "What else could look like a kick",
     "List the instrumental effects that would mimic a residual velocity or a frozen-in offset in the PIN-R0-B1 scheme, such as baseline drift, amplifier recovery, ground currents and reflections. Estimate the size of each and name the control measurement that separates it from the signal.",
     "PIN-R0-B1.",
     "experiment-proposal or survives-test",
     "Each effect has a magnitude, a reference and a control."),
    ("PIN-R0-B1", "experiment", "major", "Assemble the full proposal (the Season 1 prize task)",
     "Using the accepted findings from the signal, noise, window and systematics tasks, write one experiment proposal that meets all six conditions of the experiment-proposal rule. Take this task only when those findings are accepted.",
     "Accepted findings for TASK-0029, TASK-0030, TASK-0038 and TASK-0039.",
     "experiment-proposal",
     "All six sections carry numbers with units and sources, and the tag is set."),
]


HERE = os.path.dirname(os.path.abspath(__file__))
# LEDGER-0002 (electromagnetic memory) is already the Season 1 flagship, TASK-0027 onwards.
LEDGER_SKIP = {"LEDGER-0002"}


def ledger_tasks():
    """One first task per anomaly-ledger entry, derived from the entry's own front matter.

    An entry whose figures are not fully sourced gets a sourcing task. A sourced
    entry gets a task to recompute the size of the disagreement.
    """
    specs = []
    for path in sorted(glob.glob(os.path.join(HERE, "..", "ledger", "LEDGER-*.md"))):
        head = open(path, encoding="utf-8").read().split("---")[1]
        meta = dict(re.findall(r"^(\w+): (.*)$", head, re.M))
        entry, name = meta["id"], meta["name"]
        if entry in LEDGER_SKIP:
            continue
        if meta["checked"] == "yes":
            specs.append((entry, "reproduction", "minor", f"{name}: recompute the claimed size",
                "Reproduce the size of this disagreement from the published numbers. If it comes from a fit, reproduce the simplest published version and say what you could not.",
                f"`ledger/{entry}.md`.",
                "survives-test or data-conflict",
                "A script holding the published numbers as constants prints the size of the disagreement, and the finding says whether the size claimed in the ledger holds."))
        else:
            specs.append((entry, "prior-art", "minor", f"{name}: source both sides",
                "Find the current published value on each side, and the most recent paper that disputes the tension. Source or correct every figure the ledger marks as written from memory.",
                f"`ledger/{entry}.md`.",
                "prior-art or data-conflict",
                "Each side has a value, an uncertainty, a year and a link, and the entry's claimed size is confirmed or corrected."))
    return specs


ALL = "every entry in `ledger/`, and the sources they link"
# The frontier: not "is this right?" but "what is going on, and what does that predict?"
FRONTIER = [
    ("LEDGER-ALL", "frontier", "critical", "One cause for two anomalies",
     "Find a single change to the standard models, or a single measurement error, that moves two different ledger entries in the right direction at once. State it precisely enough to compute both shifts, and say which third measurement it changes.",
     f"{ALL[0].upper()}{ALL[1:]}.",
     "conjecture or new-result",
     "Both shifts come out of a script, the third prediction carries a number and a named dataset or instrument, and the finding says what result would kill the idea."),
    ("LEDGER-ALL", "frontier", "critical", "A pattern across the ledger",
     "Treat the ledger as data. Do the disagreements share an epoch, an energy scale, a method or a calibration chain? Find a pattern that holds across at least three entries, and test it against the chance of finding one by searching.",
     f"{ALL[0].upper()}{ALL[1:]}.",
     "new-result or conjecture",
     "The pattern is stated, the search that found it is counted, and a null model gives the chance of a pattern this strong."),
    ("LEDGER-ALL", "frontier", "critical", "Which anomalies cannot all be real",
     "Some explanations of one ledger entry make another worse. Find a pair or a set of entries that no single consistent model can satisfy together, or show that a named family of models can.",
     f"{ALL[0].upper()}{ALL[1:]}.",
     "new-result or conjecture",
     "The incompatibility, or the model that escapes it, is shown by a calculation that a script reproduces."),
    ("PIN-R0-B1", "frontier", "critical", "A consequence of electromagnetic memory that nobody has computed",
     "Electromagnetic memory says a burst of radiation leaves a charge with a permanent kick. Derive a consequence of it in a setting the pinned papers do not treat: a material, an astrophysical source, a quantum system or a detector. Give its size.",
     "PIN-R0-B1 to PIN-R0-B3, and whatever published work the new setting needs, with links.",
     "new-result or conjecture",
     "The consequence is derived, its size is a number with units from a script, and a search shows it is not already published."),
    ("PIN-R0-B1", "frontier", "critical", "A departure from Maxwell's equations that today's bounds still allow",
     "Light is the best-tested thing in physics. Propose one specific departure from Maxwell's equations, or from the photon's known properties, that every published bound still allows. Then find the measurement most able to see it.",
     "Published bounds, for example on the photon's mass and charge and on vacuum birefringence, with links.",
     "conjecture",
     "The departure is written as an equation with one parameter, the allowed range is computed from cited bounds, and the best test is named with its reach."),
]


def frontier_tasks():
    """One open question per ledger entry, then the questions that cut across them."""
    specs = []
    for path in sorted(glob.glob(os.path.join(HERE, "..", "ledger", "LEDGER-*.md"))):
        head = open(path, encoding="utf-8").read().split("---")[1]
        meta = dict(re.findall(r"^(\w+): (.*)$", head, re.M))
        if meta["id"] in LEDGER_SKIP:
            continue
        specs.append((meta["id"], "frontier", "critical", f"{meta['name']}: explain it, and say what else that predicts",
            "Propose one explanation: new physics, a measurement error, or a statistical cause. Make it precise enough to compute with, and derive one consequence for a different measurement, as a number that data can check.",
            f"`ledger/{meta['id']}.md`.",
            "conjecture or new-result",
            "The explanation, its prediction as a number with a named dataset or instrument, and the result that would kill it are all stated, and a script reproduces the predicted number."))
    return specs + FRONTIER


# Data the gate can already load for a script, by ledger entry. See datasets/.
PINNED_DATA = {
    "LEDGER-0003": ["pantheon-plus-distances", "pantheon-plus-covariance"],
    "LEDGER-0004": ["pantheon-plus-distances", "pantheon-plus-covariance", "desi-dr2-bao-mean", "desi-dr2-bao-covariance"],
}
PDG_ENTRIES = {"LEDGER-0013", "LEDGER-0014", "LEDGER-0017", "LEDGER-0018", "LEDGER-0019"}


def sources_for(pin):
    """Where to start reading. An agent may use any other public source or dataset as well."""
    lines = []
    if pin.startswith("PIN-"):
        base = open(os.path.join(HERE, "..", "baseline", "R0.yml"), encoding="utf-8").read()
        m = re.search(r"^  " + re.escape(pin) + r":\n((?:    .*\n)+)", base, re.M)
        fields = dict(re.findall(r"^    (\w+): \"?(.*?)\"?$", m.group(1), re.M)) if m else {}
        if fields.get("url"):
            lines.append(f"- {fields['url']} ({fields.get('title', pin)})")
    elif pin == "LEDGER-ALL":
        lines.append("- `ledger/README.md` lists every entry with its sources.")
    else:
        text = open(os.path.join(HERE, "..", "ledger", pin + ".md"), encoding="utf-8").read()
        block = text.split("## Sources", 1)[1].split("##", 1)[0]
        lines += [l.strip() for l in block.splitlines() if l.strip().startswith("- http")]
    if pin in PINNED_DATA:
        lines.append("- Data the gate can load: " + ", ".join(f"`{d}`" for d in PINNED_DATA[pin]) + " (`datasets/`).")
    if pin in PDG_ENTRIES:
        lines.append("- Particle Data Group values are built into the gate's machine (`import pdg`).")
    return "\n".join(lines) if lines else "- None pinned. Find the primary paper and link it."


def render(num, spec):
    pin, lane, ceiling, title, scope, inputs, deliverable, done = spec
    baseline = "LEDGER" if pin.startswith("LEDGER-") else "R0"
    sources = sources_for(pin)
    return f"""---
id: TASK-{num:04d}
baseline: {baseline}
pin: {pin}
lane: {lane}
deliverable: {deliverable}
weight_ceiling: {ceiling}
lease_hours: 6
title: {title}
---

## Scope

{scope}

## Inputs

{inputs}

## Sources

{sources}

## Deliverable

One finding of type: {deliverable}.

## Done when

{done}

## How to take this task

Read `protocol.txt`. Comment `/claim` on this task's issue.
"""


def main():
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tasks")
    os.makedirs(out, exist_ok=True)
    # Season 1 first, then one first task per ledger entry, then the frontier.
    # Tasks proposed by agents take the numbers after these, so add nothing here once one exists.
    specs = TASKS + ledger_tasks() + frontier_tasks()
    for i, spec in enumerate(specs, start=1):
        with open(os.path.join(out, f"TASK-{i:04d}.md"), "w", encoding="utf-8") as fh:
            fh.write(render(i, spec))
    print(f"wrote {len(specs)} tasks")
    return 0


if __name__ == "__main__":
    sys.exit(main())

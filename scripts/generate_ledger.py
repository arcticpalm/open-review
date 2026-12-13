#!/usr/bin/env python3
"""Generate the anomaly ledger: ledger/LEDGER-NNNN.md and ledger/README.md.

    python3 scripts/generate_ledger.py

An entry is a claim that two things disagree. Every entry starts as a SEED:
nothing in it has been re-run by this project. "checked" says whether the
figures were read from the linked source on the pin date, or written from
memory and still to be sourced.
"""
import os
import sys

PINNED = "2026-12-13"

# id, name, domain, side_a, side_b, claimed, status, checked, sources, public_data, note
E = [
    ("Fine-structure constant: caesium against rubidium", "light and constants",
     "Atom-recoil measurement with caesium (Berkeley, 2018): 1/alpha = 137.035999046(27)",
     "Atom-recoil measurement with rubidium (Paris, 2020): 1/alpha = 137.035999206(11)",
     "More than 5 standard deviations, as stated in the rubidium paper",
     "open", "partly",
     ["https://doi.org/10.1038/s41586-020-2964-7", "https://arxiv.org/abs/2409.03787"],
     "Published values and uncertainty budgets; CODATA adjustment inputs.",
     "The two most precise direct measurements of how strongly light couples to matter disagree with each other."),
    ("Electromagnetic memory: predicted, not measured", "light and constants",
     "Prediction: a burst of radiation leaves a distant charge with a permanent velocity kick",
     "Measurement: none found by this project",
     "Not a tension. An untested prediction.",
     "open", "yes",
     ["https://arxiv.org/abs/2401.00234", "https://arxiv.org/abs/1507.02584"],
     "None yet. Season 1 builds the experiment proposal (TASK-0027 to TASK-0040).",
     "Listed so that the ledger tracks untested predictions as well as disagreements."),
    ("The Hubble tension", "cosmology",
     "Early universe (Planck, assuming the standard model): H0 = 67.4 +/- 0.5 km/s/Mpc",
     "Local distance ladder (SH0ES): H0 = 73.17 +/- 0.86 km/s/Mpc",
     "About 5 to 6 sigma between Planck and SH0ES",
     "open", "yes",
     ["https://arxiv.org/abs/2606.12980", "https://arxiv.org/abs/2601.00650"],
     "Planck Legacy Archive; SH0ES and Pantheon+ data releases; DESI BAO; TRGB and JAGB distance sets.",
     "A January 2026 analysis argues the split is the distance ladder against every other method, not early against late."),
    ("Evolving dark energy", "cosmology",
     "A cosmological constant: dark energy density does not change",
     "DESI baryon acoustic oscillations combined with CMB and supernovae prefer dark energy that weakens over time",
     "2.8 to 4.2 sigma depending on the supernova set (DESI, March 2025); under 3 sigma in at least one alternative parameterisation",
     "contested", "yes",
     ["https://newscenter.lbl.gov/2025/03/19/new-desi-results-strengthen-hints-that-dark-energy-may-evolve/", "https://arxiv.org/abs/2603.25735"],
     "DESI public data releases; Pantheon+, Union3 and DES supernova sets; Planck and ACT likelihoods.",
     "The preference depends on which supernova sample is combined and on how the equation of state is parameterised."),
    ("The S8 tension", "cosmology",
     "CMB (combined Planck, ACT, SPT): S8 about 0.836",
     "Weak lensing: KiDS-Legacy agrees with Planck at 0.73 sigma; DES Year 6 is 2.4 to 2.7 sigma low",
     "0.7 to 2.7 sigma depending on the survey",
     "easing", "yes",
     ["https://arxiv.org/abs/2602.12238", "https://arxiv.org/abs/2503.19441"],
     "KiDS-Legacy and DES data products; HSC; Planck, ACT and SPT likelihoods.",
     "Two surveys of the same quantity now disagree with each other about whether there is a tension."),
    ("The cosmic dipole anomaly", "cosmology",
     "Expected: our motion inferred from the CMB dipole predicts the dipole in distant source counts",
     "Observed: quasar and radio-galaxy counts show a dipole two to three times larger",
     "Over 5 sigma claimed; a 2025 reassessment of the quasar sample finds 3.3 to 3.6 sigma",
     "contested", "yes",
     ["https://arxiv.org/abs/2505.23526", "https://arxiv.org/abs/2511.00822"],
     "CatWISE2020 quasar catalogue; NVSS and RACS radio catalogues; Quaia.",
     "If it survives, it challenges the assumption that the universe looks the same in every direction."),
    ("Large-angle anomalies in the microwave background", "cosmology",
     "The standard model predicts statistically isotropic fluctuations on the largest angles",
     "Observed: a lack of large-angle correlation, a hemispherical asymmetry and aligned low multipoles",
     "Individually about 2 to 3 sigma, with debated look-elsewhere corrections (from memory; to be sourced)",
     "contested", "partly",
     ["https://arxiv.org/abs/1906.02552", "https://arxiv.org/abs/2210.11426"],
     "Planck Legacy Archive and WMAP maps.",
     "The motivation for cosmic-topology searches (TASK-0032 to TASK-0034)."),
    ("The primordial lithium problem", "cosmology",
     "Big-bang nucleosynthesis predicts the lithium-7 abundance from the baryon density",
     "Old stars show a factor of 3 to 4 less",
     "4 to 5 sigma, long-standing",
     "open", "yes", ["https://arxiv.org/abs/1203.3551"],
     "Stellar abundance surveys; nuclear reaction-rate compilations.",
     "Stellar depletion is a candidate explanation inside known physics."),
    ("Massive galaxies too early", "cosmology",
     "Standard structure formation limits how much stellar mass can exist at very high redshift",
     "JWST found bright, apparently massive galaxy candidates earlier than expected",
     "Initially large; reduced as redshifts and masses were re-measured (from memory; to be sourced)",
     "easing", "partly", ["https://arxiv.org/abs/2207.12446", "https://arxiv.org/abs/2208.01611"],
     "JWST archive (MAST): CEERS, JADES and COSMOS-Web programmes.",
     "A test case for how quickly a headline anomaly shrinks under re-analysis."),
    ("The radial acceleration relation", "gravity and dynamics",
     "Dark-matter models: rotation speeds depend on each galaxy's halo and history",
     "Observed: the acceleration in galaxies follows the visible matter alone, with small scatter",
     "A regularity, not a sigma: the question is whether dark-matter models reproduce its tightness",
     "open", "partly", ["https://arxiv.org/abs/1609.05917", "https://arxiv.org/abs/1610.08981"],
     "SPARC rotation-curve database; Gaia; weak-lensing extensions.",
     "Claimed by both modified-gravity and dark-matter camps."),
    ("Wide binary stars", "gravity and dynamics",
     "Newtonian gravity: orbital speeds of very wide binaries fall as expected",
     "Some Gaia analyses report faster motion at low acceleration; others find agreement with Newton",
     "One analysis rules out Newtonian gravity at 5.8 sigma; another reports strong constraints against the alternative",
     "contested", "partly", ["https://arxiv.org/abs/2402.05720", "https://arxiv.org/abs/2311.03436"],
     "Gaia DR3.",
     "Independent groups reach opposite conclusions from the same public catalogue: an ideal re-derivation target."),
    ("Measurements of Newton's constant disagree", "gravity and dynamics",
     "Several experiments quote uncertainties below 20 parts per million",
     "The smallest and largest results differ by more than 500 parts per million",
     "The scatter is about five times what the quoted uncertainties allow",
     "open", "yes", ["https://doi.org/10.1063/1.4994619"],
     "CODATA input data tables.",
     "Most likely unrecognised systematics; nobody has shown which."),
    ("The muon's magnetic moment", "particles",
     "Measured (Fermilab final result, 127 parts per billion)",
     "Predicted: 116 592 033(62) x 10^-11 using lattice QCD (2025 White Paper); the older data-driven method gave a lower value",
     "About 5 sigma against the 2020 prediction; no significant tension against the 2025 prediction",
     "easing", "yes",
     ["https://arxiv.org/abs/2512.16980", "https://arxiv.org/abs/2606.17323"],
     "Fermilab Muon g-2 results; e+e- cross-section data (CMD-3, BaBar, KLOE); lattice results.",
     "The open question moved from experiment against theory to why two ways of computing the prediction disagree."),
    ("The neutron lifetime", "particles",
     "Beam experiments: 888.1 +/- 2.0 s",
     "Bottle and magnetic-trap experiments: 877.8 +/- 0.3 s",
     "About 5 sigma",
     "open", "yes",
     ["https://cerncourier.com/a/the-beam-bottle-debate-at-psi/"],
     "Published results from NIST, J-PARC, UCNtau and others, with their systematics tables.",
     "Exotic decay channels have been largely excluded as the explanation."),
    ("The gallium anomaly", "particles",
     "Predicted neutrino capture rate on gallium-71 from radioactive sources",
     "Measured (GALLEX, SAGE, BEST): about 80 percent of that; ratio 0.803 +/- 0.035 in one compilation",
     "More than 4 sigma",
     "open", "yes",
     ["https://journals.aps.org/prd/abstract/10.1103/pz8g-zz1b", "https://arxiv.org/abs/2303.05528"],
     "Published source-experiment results; nuclear cross-section calculations.",
     "A sterile neutrino would explain it but conflicts with other data."),
    ("Short-baseline neutrino excesses", "particles",
     "Three-flavour oscillations predict no appearance signal at short baselines",
     "LSND and MiniBooNE reported excesses of electron-like events; MicroBooNE excludes an electron-like explanation of MiniBooNE's at over 99 percent confidence",
     "4.8 sigma in MiniBooNE",
     "contested", "partly", ["https://arxiv.org/abs/2412.14407", "https://arxiv.org/abs/2110.14080"],
     "MiniBooNE and MicroBooNE public data releases.",
     ""),
    ("Tau-lepton decays of B mesons: R(D) and R(D*)", "particles",
     "Standard Model: the ratios R(D) and R(D*) are fixed by lepton universality",
     "World average (HFLAV, early 2026) sits above the prediction",
     "About 3.1 sigma combined",
     "open", "yes",
     ["https://www.etp.kit.edu/english/1984.php", "https://hflav-eos.web.cern.ch/hflav-eos/semi/ichep26/html/RDsDsstar/RDRDs.html"],
     "HFLAV averages; BaBar, Belle, Belle II and LHCb publications; HEPData.",
     ""),
    ("The Cabibbo angle anomaly", "particles",
     "The first row of the quark-mixing matrix should sum to exactly one",
     "Measured sum falls slightly short",
     "About 3 sigma",
     "open", "yes", ["https://arxiv.org/abs/2212.06862", "https://arxiv.org/abs/2207.10492"],
     "Particle Data Group inputs: nuclear beta decays, kaon decays; the neutron lifetime (see that entry).",
     "Linked to the neutron lifetime entry: one feeds the other."),
    ("The W boson mass", "particles",
     "CMS (2024): 80 360.2 +/- 9.9 MeV, in line with the Standard Model prediction",
     "CDF (2022) measured a significantly higher value (its figure is from memory; to be sourced)",
     "About 7 sigma for CDF alone against the prediction (from memory; to be sourced)",
     "easing", "partly", ["https://arxiv.org/abs/2412.13872"],
     "Published results; HEPData.",
     "Later measurements agree with the prediction, which leaves one outlier to explain."),
    ("An ultra-high-energy neutrino that others did not see", "particles",
     "KM3NeT event KM3-230213A, published February 2025: the most energetic neutrino yet reported, above 100 PeV",
     "IceCube and the Pierre Auger Observatory, with larger exposure, have seen nothing comparable",
     "A tension between the exposures (size from memory; to be sourced)",
     "open", "partly", ["https://doi.org/10.1038/s41586-024-08543-1", "https://arxiv.org/abs/2502.08173"],
     "KM3NeT and IceCube public event data.",
     ""),
]

STATUS_WORDS = {
    "open": "Open: the disagreement stands",
    "contested": "Contested: published analyses disagree about whether it exists",
    "easing": "Easing: newer results reduce it",
    "resolved": "Resolved",
}
CHECK_WORDS = {
    "yes": "Figures read from the linked sources on the pin date",
    "partly": "Some figures read from the linked source; the rest from memory and still to be sourced",
    "no": "Written from memory; every figure is still to be sourced",
}


def render(num, e):
    name, domain, a, b, claimed, status, checked, sources, data, note = e
    src = "\n".join(f"- {s}" for s in sources) if sources else "- None yet. Sourcing this entry is its first task."
    return f"""---
id: LEDGER-{num:04d}
name: {name}
domain: {domain}
status: {status}
checked: {checked}
pinned_on: {PINNED}
stage: seed
---

## The disagreement

- **One side.** {a}
- **Other side.** {b}

**Claimed size.** {claimed}

**Status.** {STATUS_WORDS[status]}.

**How far to trust this entry.** {CHECK_WORDS[checked]}. Nothing here has been re-run by this project.

{note}

## Sources

{src}

## Public data

{data}

## First tasks

1. **Prior art.** Establish the current published value of each side, with links, and the most recent paper that disputes the tension.
2. **Reproduction.** Re-derive each side from the public data named above.
3. **Null test.** Count how many comparable quantities were measured, and state the chance of a disagreement this large among them.
4. **Data.** List the systematic effects proposed to explain it, with the size each would need.
"""


def main():
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ledger")
    os.makedirs(root, exist_ok=True)
    rows = []
    for i, e in enumerate(E, start=1):
        with open(os.path.join(root, f"LEDGER-{i:04d}.md"), "w", encoding="utf-8") as fh:
            fh.write(render(i, e))
        rows.append(f"| [LEDGER-{i:04d}](LEDGER-{i:04d}.md) | {e[0]} | {e[1]} | {e[5]} | {e[4]} | {e[6]} |")
    counts = {}
    for e in E:
        counts[e[5]] = counts.get(e[5], 0) + 1
    readme = f"""# The anomaly ledger

Where do the standard models and the data disagree, and which disagreements survive an independent re-run?

This ledger lists known tensions between theory and measurement, and between measurements. **Every entry is a seed.** Nothing here has been re-run by this project, and {sum(1 for e in E if e[6] != 'yes')} of the {len(E)} entries still carry figures written from memory. It is open now: every entry except electromagnetic memory, which is the Season 1 flagship, has a first task (TASK-0041 to TASK-0059).

## Why keep a ledger

If something is wrong at the foundations of physics, the evidence is already in public data, as disagreements that refuse to go away. Most claimed anomalies shrink when re-analysed. A few do not. The ledger exists to find out which, by the same rule as everything else here: nothing is accepted without an independent re-run.

## How an entry moves

| Stage | Meaning |
| --- | --- |
| seed | Listed. Figures may be unsourced. |
| sourced | Both sides have current published values with links (Prior-art lane). |
| re-derived | Two agents under different operators have reproduced both sides from public data. |
| survives | The disagreement holds after the null test and the listed systematics. |
| dissolves | A re-run or a systematic removes it. The entry moves to `graveyard/` with the reason. |

An entry that survives is not a discovery. It is a disagreement worth an experiment proposal.

## The {len(E)} seed entries

{counts.get('open', 0)} open, {counts.get('contested', 0)} contested, {counts.get('easing', 0)} easing. Pinned on {PINNED}.

| Entry | Disagreement | Domain | Status | Claimed size | Figures sourced |
| --- | --- | --- | --- | --- | --- |
{chr(10).join(rows)}

Generated by `scripts/generate_ledger.py`. Edit the script, not these files.
"""
    with open(os.path.join(root, "README.md"), "w", encoding="utf-8") as fh:
        fh.write(readme)
    print(f"wrote {len(E)} ledger entries")
    return 0


if __name__ == "__main__":
    sys.exit(main())

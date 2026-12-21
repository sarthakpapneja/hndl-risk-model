# HNDL Risk Model — runnable simulation

Companion code for the draft paper *Harvest Now, Decrypt Later: A Formal
Risk Model for Post-Quantum Migration Under Cryptographic Uncertainty*
(Sarthak Papneja, December 2026).

Pure Python 3, standard library only — nothing to install.

## Run it

```bash
python3 hndl_risk.py                  # Table II + scenarios + sensitivity
python3 hndl_risk.py --monte-carlo    # cross-check probabilities by sampling
python3 hndl_risk.py --csv results.csv
python3 hndl_risk.py --custom --x 10 --y 3 --pc 0.6 --impact 9
```

## The model

- `X` — years the data must stay secret
- `Y` — years migration to quantum-safe key establishment takes
- `Z` — years until an adversary can decrypt harvested ciphertext
- Exposure window `E = max(0, X + Y - Z)` (extends Mosca's inequality)
- `P(exposure) = P(Z < X + Y)`, with `Z ~ Normal(mu, sigma)`
- Priority score `R = p_c * P(exposure) * I`

Scenarios for `Z` (from 2026): early `N(10, 3)`, central `N(15, 4)`,
late `N(20, 5)`. These are illustrative modelling assumptions from the
paper, **not forecasts** of when any algorithm falls.

## What the sensitivity run shows

Cutting migration time by 2 years (central scenario):

| Data class | R now | R (Y-2) | Change |
|---|---|---|---|
| Trade secrets / R&D | 2.70 | 1.67 | **-38%** |
| Financial transaction records | 0.56 | 0.24 | **-57%** |
| Health / biometric / state data | unchanged | unchanged | 0% |

The contested-regime classes gain the most from migrating faster,
because their `X+Y` sits on the steep part of the curve. The exposed
classes gain nothing from speed alone — for them the paper's prescription
is hybrid key establishment *now*, shorter retention, and assuming
already-harvested ciphertext becomes plaintext eventually.

## Honesty note

This is a draft research artefact, not a published paper. Scenario
parameters are assumptions to be set per organisation; nothing here
claims RSA or elliptic-curve cryptography has been broken.

#!/usr/bin/env python3
"""
Harvest-now-decrypt-later (HNDL) risk model — runnable companion to
"Harvest Now, Decrypt Later: A Formal Risk Model for Post-Quantum
Migration Under Cryptographic Uncertainty" (Sarthak Papneja, draft,
December 2026).

Model (paper, Section IV):
    E = max(0, X + Y - Z)              exposure window (years)
    P(exposure) = P(Z < X + Y) = F_Z(X + Y)
    R = p_c * F_Z(X + Y) * I           expected-loss priority score

    X   = confidentiality lifetime of the data class (years)
    Y   = years to migrate to quantum-safe key establishment
    Z   = years until an adversary can decrypt harvested ciphertext
    p_c = probability the ciphertext is actually collected
    I   = impact of disclosure (0-10)

Z is modelled as Normal(mu, sigma) under three illustrative scenarios
from the paper: early N(10, 3), central N(15, 4), late N(20, 5),
measured from 2026. These are modelling assumptions, NOT forecasts.

Usage:
    python3 hndl_risk.py                 # reproduce Table II + sensitivity
    python3 hndl_risk.py --csv out.csv   # also write results to CSV
    python3 hndl_risk.py --custom --x 10 --y 3 --pc 0.6 --impact 9
    python3 hndl_risk.py --monte-carlo   # cross-check analytic P by sampling

Standard library only. No dependencies.
"""

import argparse
import csv
import math
import random
import sys
from dataclasses import dataclass


# ---------------------------------------------------------------- model

def normal_cdf(x: float, mu: float, sigma: float) -> float:
    """F_Z(x) for Z ~ N(mu, sigma), via the error function."""
    return 0.5 * (1.0 + math.erf((x - mu) / (sigma * math.sqrt(2.0))))


SCENARIOS = {
    "early":   (10.0, 3.0),   # capability ~2036
    "central": (15.0, 4.0),   # capability ~2041
    "late":    (20.0, 5.0),   # capability ~2046
}


@dataclass
class DataClass:
    name: str
    x: float        # confidentiality lifetime, years
    y: float        # migration time, years
    pc: float       # collection probability
    impact: float   # 0-10

    @property
    def horizon(self) -> float:
        return self.x + self.y

    def exposure_window(self, z: float) -> float:
        return max(0.0, self.horizon - z)

    def p_exposure(self, scenario: str = "central") -> float:
        mu, sigma = SCENARIOS[scenario]
        return normal_cdf(self.horizon, mu, sigma)

    def risk(self, scenario: str = "central") -> float:
        return self.pc * self.p_exposure(scenario) * self.impact

    def regime(self) -> str:
        h = self.horizon
        if h <= 7:
            return "safe"
        if h <= 22:
            return "contested"
        return "exposed"


# Table II of the paper. p_c / I are the illustrative values that
# reproduce the paper's published R column under the central scenario.
TABLE_II = [
    DataClass("Ephemeral session / one-time code", 0.1, 2, 0.10, 2),
    DataClass("Marketing analytics",               2,   3, 0.20, 3),
    DataClass("Financial transaction records",     7,   4, 0.44, 8),
    DataClass("Trade secrets / R&D",               10,  5, 0.60, 9),
    DataClass("Health records",                    25,  5, 0.50, 10),
    DataClass("Biometric / identity data",         30,  5, 0.40, 10),
    DataClass("State / diplomatic traffic",        30,  6, 0.90, 10),
]


# ---------------------------------------------------------------- output

def print_table(classes=TABLE_II) -> None:
    print("Table II reproduced — central scenario Z ~ N(15, 4) from 2026")
    print("(parameters illustrative, per the paper; not forecasts)\n")
    header = (f"{'Data class':<38} {'X':>4} {'Y':>3} {'X+Y':>5} "
              f"{'E(Z=10)':>7} {'E(Z=15)':>7} {'E(Z=20)':>7} "
              f"{'P':>6} {'R':>5}  regime")
    print(header)
    print("-" * len(header))
    for d in classes:
        print(f"{d.name:<38} {d.x:>4g} {d.y:>3g} {d.horizon:>5g} "
              f"{d.exposure_window(10):>7g} {d.exposure_window(15):>7g} "
              f"{d.exposure_window(20):>7g} "
              f"{d.p_exposure():>6.3f} {d.risk():>5.2f}  {d.regime()}")


def print_scenarios(classes=TABLE_II) -> None:
    print("\nExposure probability P(Z < X+Y) under all three scenarios\n")
    header = f"{'Data class':<38} {'X+Y':>5} {'early':>7} {'central':>8} {'late':>7}"
    print(header)
    print("-" * len(header))
    for d in classes:
        print(f"{d.name:<38} {d.horizon:>5g} "
              f"{d.p_exposure('early'):>7.3f} "
              f"{d.p_exposure('central'):>8.3f} "
              f"{d.p_exposure('late'):>7.3f}")


def print_sensitivity(classes=TABLE_II) -> None:
    """Marginal value of migrating faster: dR for cutting Y by 1 / 2 years.

    Paper, Section IV.C: the gain is largest where X+Y sits near the
    median of Z (the contested regime), because F_Z is steepest there.
    """
    print("\nSensitivity — risk score R if migration finishes sooner")
    print("(central scenario; cutting Y by 1 year == cutting X by 1 year)\n")
    header = (f"{'Data class':<38} {'R now':>6} {'R (Y-1)':>8} "
              f"{'R (Y-2)':>8} {'gain Y-2':>9}")
    print(header)
    print("-" * len(header))
    for d in classes:
        faster1 = DataClass(d.name, d.x, max(0.0, d.y - 1), d.pc, d.impact)
        faster2 = DataClass(d.name, d.x, max(0.0, d.y - 2), d.pc, d.impact)
        print(f"{d.name:<38} {d.risk():>6.2f} {faster1.risk():>8.2f} "
              f"{faster2.risk():>8.2f} {d.risk() - faster2.risk():>9.2f}")


def monte_carlo(classes=TABLE_II, n: int = 200_000, seed: int = 42) -> None:
    """Cross-check the analytic P(exposure) by sampling Z."""
    rng = random.Random(seed)
    mu, sigma = SCENARIOS["central"]
    samples = [rng.gauss(mu, sigma) for _ in range(n)]
    print(f"\nMonte Carlo cross-check (central scenario, n={n:,}, seed={seed})\n")
    header = f"{'Data class':<38} {'P analytic':>11} {'P sampled':>10}"
    print(header)
    print("-" * len(header))
    for d in classes:
        sampled = sum(1 for z in samples if z < d.horizon) / n
        print(f"{d.name:<38} {d.p_exposure():>11.3f} {sampled:>10.3f}")


def write_csv(path: str, classes=TABLE_II) -> None:
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["data_class", "X_years", "Y_years", "horizon_X_plus_Y",
                    "E_Z10", "E_Z15", "E_Z20", "p_collection", "impact",
                    "P_early", "P_central", "P_late", "R_central", "regime"])
        for d in classes:
            w.writerow([d.name, d.x, d.y, d.horizon,
                        d.exposure_window(10), d.exposure_window(15),
                        d.exposure_window(20), d.pc, d.impact,
                        round(d.p_exposure("early"), 4),
                        round(d.p_exposure("central"), 4),
                        round(d.p_exposure("late"), 4),
                        round(d.risk(), 4), d.regime()])
    print(f"\nWrote {path}")


def custom(args) -> None:
    d = DataClass("Custom data class", args.x, args.y, args.pc, args.impact)
    print(f"X={d.x:g}  Y={d.y:g}  X+Y={d.horizon:g}  "
          f"p_c={d.pc:g}  I={d.impact:g}  ->  regime: {d.regime()}")
    for name in SCENARIOS:
        print(f"  {name:<8} P(exposure)={d.p_exposure(name):.3f}  "
              f"R={d.risk(name):.2f}")
    for z in (10, 15, 20):
        print(f"  exposure window if Z={z}: E={d.exposure_window(z):g} years")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    p.add_argument("--csv", metavar="PATH", help="write Table II results to CSV")
    p.add_argument("--monte-carlo", action="store_true",
                   help="cross-check analytic probabilities by sampling")
    p.add_argument("--custom", action="store_true",
                   help="evaluate one data class from --x/--y/--pc/--impact")
    p.add_argument("--x", type=float, default=10.0,
                   help="confidentiality lifetime, years (default 10)")
    p.add_argument("--y", type=float, default=3.0,
                   help="migration time, years (default 3)")
    p.add_argument("--pc", type=float, default=0.6,
                   help="collection probability 0-1 (default 0.6)")
    p.add_argument("--impact", type=float, default=9.0,
                   help="impact 0-10 (default 9)")
    args = p.parse_args(argv)

    if args.custom:
        if not 0.0 <= args.pc <= 1.0:
            p.error("--pc must be between 0 and 1")
        custom(args)
        return 0

    print_table()
    print_scenarios()
    print_sensitivity()
    if args.monte_carlo:
        monte_carlo()
    if args.csv:
        write_csv(args.csv)
    return 0


if __name__ == "__main__":
    sys.exit(main())

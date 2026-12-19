#!/usr/bin/env python3
"""
Solar disposal vs. solar-system escape for spent nuclear fuel.

A small, auditable model following the structure:
  1. Inputs          - waste mass, packaging, destination, engine
  2. Constants       - one labelled table
  3. Orbit cases     - circular speed, vis-viva, energy, angular momentum, delta-v
  4. Mass scaling    - totals for energy, momentum, angular momentum
  5. Reality layer   - Earth departure from LEO, rocket equation, propellant
  6. Validation      - checks against reference values and edge cases
  7. Sensitivity     - sweep perihelion and packaging factor (CSV + plot)

Model: Earth on a circular orbit at 1 AU, Sun as a point mass, impulsive burns,
patched conics for leaving Earth, no rocket dry mass. SI units throughout.

Usage:
    python sun_vs_escape.py
    python sun_vs_escape.py --waste-tHM 321922 --packaging 3 --perihelion-miles 432300
"""
import argparse
import csv
import sys
from dataclasses import dataclass
from math import sqrt, exp, pi

# ---------------------------------------------------------------- 2. Constants
CONST = {
    "mu_sun":   1.32712440018e20,  # m^3/s^2   Sun gravitational parameter (IAU/JPL)
    "mu_earth": 3.986004418e14,    # m^3/s^2   Earth gravitational parameter
    "AU":       1.495978707e11,    # m         astronomical unit (IAU 2012)
    "R_sun":    6.957e8,           # m         nominal solar radius (IAU 2015)
    "R_earth":  6.371e6,           # m         mean Earth radius
    "mile":     1609.344,          # m
    "g0":       9.80665,           # m/s^2
}

# ------------------------------------------------------------------- 1. Inputs
@dataclass
class Inputs:
    waste_tHM: float = 448_000       # tonnes heavy metal (IAEA global discharged, ~447,758)
    hardware_factor: float = 1.4     # assembly mass / heavy-metal mass (estimate)
    packaging_factor: float = 2.0    # launch-safe container multiplier (estimate)
    perihelion_miles: float = 1.0e6  # dive target, from the Sun's centre
    isp_s: float = 450.0             # specific impulse (LOX/LH2)
    dv_ascent: float = 9.4e3         # m/s, ground to LEO incl. losses
    leo_alt: float = 300e3           # m, parking orbit altitude

    @property
    def launched_mass_kg(self):
        return self.waste_tHM * 1e3 * self.hardware_factor * self.packaging_factor


# -------------------------------------------------------------- 3. Orbit cases
def v_circ(mu, r):
    return sqrt(mu / r)

def vis_viva(mu, r, a):
    """Speed at radius r on an orbit of semi-major axis a (a = inf for a parabola)."""
    return sqrt(mu * (2 / r - (0 if a == float("inf") else 1 / a)))

def spec_energy(mu, r, v):
    return v**2 / 2 - mu / r

def case_escape(c=CONST):
    mu, r = c["mu_sun"], c["AU"]
    v0 = v_circ(mu, r)
    v1 = vis_viva(mu, r, float("inf"))          # marginal (parabolic) escape
    return dict(name="Solar escape", v0=v0, v1=v1, dv=v1 - v0,
                eps0=spec_energy(mu, r, v0), eps1=spec_energy(mu, r, v1),
                h0=r * v0, h1=r * v1, period_days=None)

def case_dive(rp, c=CONST):
    mu, ra = c["mu_sun"], c["AU"]
    v0 = v_circ(mu, ra)
    a = (ra + rp) / 2
    v1 = vis_viva(mu, ra, a)                    # aphelion speed of the dive ellipse
    return dict(name="Sun dive", v0=v0, v1=v1, dv=v1 - v0,
                eps0=spec_energy(mu, ra, v0), eps1=spec_energy(mu, ra, v1),
                h0=ra * v0, h1=ra * v1,
                period_days=2 * pi * sqrt(a**3 / mu) / 86400)


# ------------------------------------------------------- 5. Reality layer
def dv_from_leo(v_inf, inp, c=CONST):
    r = c["R_earth"] + inp.leo_alt
    return sqrt(v_inf**2 + 2 * c["mu_earth"] / r) - sqrt(c["mu_earth"] / r)

def mass_ratio(dv, inp, c=CONST):
    return exp(dv / (inp.isp_s * c["g0"]))

def evaluate(case, inp, c=CONST):
    """Add per-kg and total quantities to an orbit case."""
    M = inp.launched_mass_kg
    v_inf = abs(case["dv"])                       # heliocentric dv = excess speed at Earth
    d_eps = case["eps1"] - case["eps0"]
    dv_leo = dv_from_leo(v_inf, inp, c)
    prop_per_kg = mass_ratio(inp.dv_ascent + dv_leo, inp, c) - 1
    return {
        **case,
        "d_eps_MJ_per_kg": d_eps / 1e6,
        "h_after_frac": case["h1"] / case["h0"],
        "mass_ratio_1AU_burn": mass_ratio(v_inf, inp, c),
        "dv_LEO_km_s": dv_leo / 1e3,
        "E_surface_MJ_per_kg": (v_inf**2 / 2 + c["mu_earth"] / c["R_earth"]) / 1e6,
        "prop_kg_per_kg": prop_per_kg,
        # 4. Mass scaling
        "M_kg": M,
        "dE_total_J": M * d_eps,
        "dp_total": M * case["dv"],
        "dL_total": M * case["dv"] * c["AU"],
        "prop_total_t": M * prop_per_kg / 1e3,
    }


# ------------------------------------------------------------- 6. Validation
def validate(c=CONST):
    v0 = v_circ(c["mu_sun"], c["AU"])
    assert abs(v0 - 29_785) < 5, v0                         # Earth orbital speed
    assert abs(sqrt(2) * v0 - 42_122) < 5                    # solar escape speed at 1 AU
    assert abs(case_dive(c["AU"] * 0.999999)["dv"]) < 1      # perihelion -> 1 AU needs ~0
    zero = evaluate(case_escape(), Inputs(waste_tHM=0))
    assert zero["dE_total_J"] == 0 and zero["prop_total_t"] == 0
    # energy identity for an impulsive burn: d_eps = v0*dv + dv^2/2
    for case in (case_escape(), case_dive(1.609344e9)):
        lhs = case["eps1"] - case["eps0"]
        rhs = case["v0"] * case["dv"] + case["dv"] ** 2 / 2
        assert abs(lhs - rhs) < 1e-3 * abs(lhs)
    print("Validation: all checks passed")


# ------------------------------------------------------------ 7. Sensitivity
def sweep(inp, out_csv="sensitivity.csv", out_png="sensitivity_perihelion.png", c=CONST):
    rows = []
    esc = evaluate(case_escape(), inp, c)
    for rp_Rsun in [1, 1.5, 2.31, 3, 5, 10, 20, 50, 100, 150, 200]:
        d = evaluate(case_dive(rp_Rsun * c["R_sun"]), inp, c)
        rows.append({"perihelion_R_sun": rp_Rsun,
                     "dive_dv_1AU_km_s": round(abs(d["dv"]) / 1e3, 3),
                     "dive_dv_LEO_km_s": round(d["dv_LEO_km_s"], 3),
                     "dive_prop_kg_per_kg": round(d["prop_kg_per_kg"], 1),
                     "escape_dv_LEO_km_s": round(esc["dv_LEO_km_s"], 3)})
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
    print(f"Wrote {out_csv}")

    print("\nPackaging factor sensitivity (world propellant, million t):")
    for pf in (1.5, 2, 3, 5):
        i2 = Inputs(**{**inp.__dict__, "packaging_factor": pf})
        e, d = evaluate(case_escape(), i2), evaluate(case_dive(i2.perihelion_miles * c["mile"]), i2)
        print(f"  packaging {pf:>3}: escape {e['prop_total_t']/1e6:7.1f}   dive {d['prop_total_t']/1e6:7.1f}")

    try:
        in_jupyter = "ipykernel" in sys.modules
        import matplotlib
        if not in_jupyter:
            matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
        rs = np.logspace(0, np.log10(214), 200)
        dvs = [evaluate(case_dive(x * c["R_sun"]), inp, c)["dv_LEO_km_s"] for x in rs]
        fig, ax = plt.subplots(figsize=(6, 3.2))
        ax.plot(rs, dvs, color="#c0392b", label="Sun dive")
        ax.axhline(esc["dv_LEO_km_s"], color="#1f5fa8", label="solar escape")
        ax.axvline(inp.perihelion_miles * c["mile"] / c["R_sun"], color="0.6", ls=":")
        ax.set_xscale("log"); ax.set_xlabel("Target perihelion (solar radii)")
        ax.set_ylabel("Δv from 300 km LEO (km/s)"); ax.legend(frameon=False)
        ax.spines[["top", "right"]].set_visible(False)
        fig.tight_layout(); fig.savefig(out_png, dpi=200)
        if in_jupyter:
            plt.show()
        plt.close(fig)
        print(f"Wrote {out_png}")
    except ImportError:
        print("matplotlib not installed: skipped plot")


# -------------------------------------------------------------------- report
def report(inp, c=CONST):
    rp = inp.perihelion_miles * c["mile"]
    print(f"Launched mass: {inp.launched_mass_kg:.4e} kg "
          f"({inp.waste_tHM:,.0f} tHM x {inp.hardware_factor} x {inp.packaging_factor})")
    print(f"Dive perihelion: {rp:.3e} m = {rp / c['R_sun']:.2f} R_sun "
          f"({(rp - c['R_sun']) / c['mile']:,.0f} miles above the surface)\n")
    rows = [
        ("Heliocentric energy change (MJ/kg)", "d_eps_MJ_per_kg", "{:+.1f}"),
        ("Delta-v at 1 AU (km/s)",             "dv",              None),
        ("Angular momentum after burn (x h0)",  "h_after_frac",    "{:.3f}"),
        ("Mass ratio, 1 AU burn alone",         "mass_ratio_1AU_burn", "{:.1f}"),
        ("Delta-v from LEO (km/s)",             "dv_LEO_km_s",     "{:.2f}"),
        ("Min. energy from surface (MJ/kg)",    "E_surface_MJ_per_kg", "{:.1f}"),
        ("Propellant per kg payload (kg)",      "prop_kg_per_kg",  "{:.1f}"),
        ("Total energy change (J)",             "dE_total_J",      "{:+.3e}"),
        ("Total momentum change (kg m/s)",      "dp_total",        "{:+.3e}"),
        ("Total angular momentum change (kg m^2/s)", "dL_total",   "{:+.3e}"),
        ("Total propellant (million t)",        "prop_total_t",    None),
    ]
    esc, dive = evaluate(case_escape(), inp, c), evaluate(case_dive(rp), inp, c)
    print(f"{'Quantity':44s}{'Escape':>16s}{'Sun dive':>16s}")
    for label, key, fmt in rows:
        vals = []
        for r in (esc, dive):
            v = r[key]
            if key == "dv": s = f"{v / 1e3:+.3f}"
            elif key == "prop_total_t": s = f"{v / 1e6:.1f}"
            else: s = fmt.format(v)
            vals.append(s)
        print(f"{label:44s}{vals[0]:>16s}{vals[1]:>16s}")
    print(f"\nDive orbit period: {dive['period_days']:.1f} days (returns to 1 AU each orbit)\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--waste-tHM", type=float, default=Inputs.waste_tHM)
    p.add_argument("--hardware", type=float, default=Inputs.hardware_factor)
    p.add_argument("--packaging", type=float, default=Inputs.packaging_factor)
    p.add_argument("--perihelion-miles", type=float, default=Inputs.perihelion_miles)
    p.add_argument("--isp", type=float, default=Inputs.isp_s)
    a, _ = p.parse_known_args()
    inp = Inputs(waste_tHM=a.waste_tHM, hardware_factor=a.hardware, packaging_factor=a.packaging,
                 perihelion_miles=a.perihelion_miles, isp_s=a.isp)
    validate()
    report(inp)
    sweep(inp)
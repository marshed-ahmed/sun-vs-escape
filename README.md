# Solar Disposal vs. Solar-System Escape for Spent Nuclear Fuel

A small, auditable Python model that compares two ways of disposing of spent nuclear fuel in space:

1. **Solar escape**: launch the waste out of the solar system.
2. **Sun dive**: send it on an orbit that passes within 1 million miles of the Sun's centre.

The model works from first principles: the rocket equation (conservation of momentum) and conservation of energy and angular momentum in the Sun's gravitational field. It reports the heliocentric energy change, the required velocity change (Δv), the propellant needed and the total momentum and angular-momentum changes for the world's spent-fuel inventory.

**Headline result:** escape is cheaper. It needs 12.34 km/s at 1 AU against 25.44 km/s for the Sun dive, or 60 kg against 774 kg of propellant per kilogram of waste from the ground. This holds even though the dive *lowers* the payload's orbital energy. The deciding quantity is angular momentum: escape keeps the 29.8 km/s of orbital motion that Earth gives every payload, while the dive must cancel 85% of it.

This code accompanies the technical report *Solar Disposal or Solar-System Escape for Spent Nuclear Fuel* (December 2026).

## Requirements

- Python 3.8 or later
- [matplotlib](https://matplotlib.org/) and [NumPy](https://numpy.org/): optional, used only for the sensitivity plot

```bash
pip install -r requirements.txt
```

Without matplotlib the script still runs and prints all results; it only skips the plot.

## Usage

Run with the default inputs (full world inventory, 448,000 tonnes of heavy metal):

```bash
python sun_vs_escape.py
```

Change the inputs from the command line:

```bash
# Stored fuel only (excludes fuel already reprocessed)
python sun_vs_escape.py --waste-tHM 321922

# Heavier packaging and a perihelion at the Sun's surface
python sun_vs_escape.py --packaging 3 --perihelion-miles 432300
```

| Option | Default | Meaning |
|---|---|---|
| `--waste-tHM` | 448000 | Waste mass, tonnes of heavy metal |
| `--hardware` | 1.4 | Fuel assembly mass ÷ heavy-metal mass |
| `--packaging` | 2.0 | Launch-safe container multiplier |
| `--perihelion-miles` | 1000000 | Sun-dive perihelion, measured from the Sun's centre |
| `--isp` | 450 | Engine specific impulse, s (450 s ≈ hydrogen–oxygen) |

The script also runs in Jupyter: it ignores the notebook's own command-line arguments and shows the plot inline.

## What the script does

The code follows seven steps, each marked by a comment in the source:

| Step | Contents |
|---|---|
| 1. Inputs | Waste mass, packaging factors, perihelion target, specific impulse |
| 2. Constants | One labelled table: μ☉, μ⊕, AU, R☉, R⊕, g₀ |
| 3. Orbit cases | Circular speed, vis-viva, specific energy, angular momentum, Δv |
| 4. Mass scaling | Totals of energy, momentum, angular momentum and propellant |
| 5. Rocket layer | Departure from low Earth orbit (LEO) and the rocket equation |
| 6. Validation | Checks against reference values and edge cases |
| 7. Sensitivity | Sweeps over perihelion and packaging factor |

### Key equations

| Quantity | Equation |
|---|---|
| Circular speed | v = √(μ/r) |
| Vis-viva | v = √(μ(2/r − 1/a)) |
| Specific orbital energy | ε = v²/2 − μ/r = −μ/2a |
| Specific angular momentum | h = r·v (tangential velocity) |
| Energy change of an impulsive burn | Δε = v·Δv + ½Δv² |
| Burn from a circular parking orbit | Δv_LEO = √(v∞² + 2μ⊕/r) − √(μ⊕/r) |
| Rocket equation | m₀/m_f = exp(Δv / (I_sp·g₀)) |

## Outputs

Each run prints a results table and writes two files to the current folder:

- `sensitivity.csv`: Δv and propellant for the Sun dive at perihelia from 1 to 200 solar radii, alongside the escape value.
- `sensitivity_perihelion.png`: Δv from LEO against target perihelion, with the escape cost as a reference line.

Example output with the default inputs:

```
Quantity                                              Escape        Sun dive
Heliocentric energy change (MJ/kg)                    +443.6          -434.1
Delta-v at 1 AU (km/s)                               +12.337         -25.439
Angular momentum after burn (x h0)                     1.414           0.146
Mass ratio, 1 AU burn alone                             16.4           318.8
Delta-v from LEO (km/s)                                 8.75           19.96
Min. energy from surface (MJ/kg)                       138.7           386.1
Propellant per kg payload (kg)                          60.2           773.9
Total energy change (J)                           +5.564e+17      -5.446e+17
Total momentum change (kg m/s)                    +1.548e+13      -3.191e+13
Total angular momentum change (kg m^2/s)          +2.315e+24      -4.774e+24
Total propellant (million t)                            75.5           970.8
```

The [`examples/`](examples/) folder holds the full output for both inventory scenarios, with the CSV and plot from the default run.

![Delta-v from LEO against target perihelion](examples/sensitivity_perihelion.png)

## Validation

Before reporting anything, the script checks that:

- Earth's orbital speed comes out at 29.785 km/s;
- the solar escape speed at 1 AU is 42.122 km/s;
- a perihelion at 1 AU needs (almost) zero Δv;
- zero waste mass gives zero totals;
- the burn identity Δε = v₀Δv + ½Δv² holds for both cases.

If any check fails, the script stops with an `AssertionError`.

## Assumptions and limitations

- Earth's orbit is a circle of radius 1 AU, and the Sun is a point mass.
- Burns are instantaneous (impulsive).
- Patched conics: only Earth's gravity acts near Earth, and only the Sun's beyond it.
- Rocket dry mass (tanks, engines, stages) is ignored, so the propellant figures are lower bounds. Including it would raise them severalfold without changing which option is cheaper.
- Gravity assists, multi-burn trajectories, Earth's rotation and launch windows are not modelled.
- The 1.4 hardware factor, the 2.0 packaging factor and the 9.4 km/s ground-to-LEO Δv are engineering estimates, not measured values.
- A perihelion of 1 million miles is a close pass, not an impact. The dive orbit returns to 1 AU every 131 days.

## Data sources

- Spent-fuel inventory: IAEA, *Spent Fuel Management: The Inventory Status* (447,758 tHM discharged worldwide, about 322,000 t in storage).
- Physical constants: IAU and NASA/JPL standard values.
- Theory: J. R. Taylor, *Classical Mechanics* (2005), §3.2 and ch. 8; H. Goldstein, C. Poole and J. Safko, *Classical Mechanics*, 3rd ed. (2002), ch. 3.

## Repository structure

```
.
├── sun_vs_escape.py        # the model
├── requirements.txt        # optional plotting dependencies
├── examples/               # sample outputs from the default and stored-fuel runs
├── LICENSE
└── README.md
```

## Acknowledgement

Generative AI tools, Google Gemini and Anthropic Claude, assisted with idea generation, parameter estimation, simplification of the governing equations, calculations, Python scripting and figures. The author checked all AI-assisted outputs.

## License

Released under the MIT License. See [LICENSE](LICENSE).

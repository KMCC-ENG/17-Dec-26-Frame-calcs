# Simplified Beam Analysis · acceptance checks

All 57 comparisons passed at each of two refinement levels. The two numerical cases use the inputs and targets in the supplied method specification. Results below use the full-precision calculation before display rounding. The comparison includes project and individual frame JSON round trips.

## Variable section and constant section

A and B identify the two Sasol frame stations. Item 2 is the upper beam and Item 3 is the lower beam. Both B rails fail the specified bending comparison. The 0.25 in offset and one-end restraint on Item 2 are hypothetical. The angle estimate establishes no torsional capacity. The second case uses the 18 KFR positions converted from feet to inches.

| Case | Quantity | Reference | Calculated | Refined | Tolerance |
|---|---|---:|---:|---:|---:|
| A | Coil share, lbf | 3138.19531 | 3138.19531 | 3138.19531 | 0.1 |
| A | Total, lbf | 3293.39531 | 3293.39531 | 3293.39531 | 0.1 |
| A | Each seat, lbf | 411.674414 | 411.6744138 | 411.6744138 | 0.001 |
| B | Coil share, lbf | 3195.10809 | 3195.108092 | 3195.108092 | 0.1 |
| B | Total, lbf | 3350.30809 | 3350.308092 | 3350.308092 | 0.1 |
| B | Each seat, lbf | 418.788512 | 418.7885115 | 418.7885115 | 0.001 |
| B | Physical pin left, lbf | 1678.63 | 1678.629469 | 1678.629469 | 0.1 |
| B | Physical pin right, lbf | 1671.68 | 1671.678623 | 1671.678623 | 0.1 |
| B · Item 2 | A (in-based) | 1.875 | 1.875 | 1.875 | 1e-08 |
| B · Item 2 | I (in-based) | 0.166015625 | 0.166015625 | 0.166015625 | 1e-08 |
| B · Item 2 | ctop (in-based) | 0.875 | 0.875 | 0.875 | 1e-08 |
| B · Item 2 | Stop (in-based) | 0.189732143 | 0.1897321429 | 0.1897321429 | 1e-08 |
| B · Item 2 | Sbottom (in-based) | 0.442708333 | 0.4427083333 | 0.4427083333 | 1e-08 |
| B · Item 2 | Centroid from underside, in | 0.375 | 0.375 | 0.375 | 1e-08 |
| B · Item 2 | Net height, in | 1.25 | 1.25 | 1.25 | 1e-08 |
| B · Item 2 | Left support, lbf | 923.8847 | 923.8847257 | 923.8847257 | 0.1 |
| B · Item 2 | Right support, lbf | 751.2693 | 751.2693205 | 751.2693205 | 0.1 |
| B · Item 2 | Critical seat x, in | 31 | 31 | 31 | 0.01 |
| B · Item 2 | Shear to left, lbf | 86.31 | 86.30770261 | 86.30770261 | 0.1 |
| B · Item 2 | Shear to right, lbf | -332.48 | -332.4808089 | -332.4808089 | 0.1 |
| B · Item 2 | Peak moment, lbf·in | 13575.44 | 13575.44152 | 13575.44152 | 1 |
| B · Item 2 | Planar stress, psi | 71550.56 | 71550.56239 | 71550.56239 | 5 |
| B · Item 2 | Free lateral stress, psi | 78870.12 | 78870.12392 | 78870.12392 | 5 |
| B · Item 2 | Average shear, psi | 492.74 | 492.7385204 | 492.7385204 | 5 |
| B · Item 2 | Deflection, in | 0.219699 | 0.2196994931 | 0.2196994931 | 0.0001 |
| B · Item 2 | Deflection peak x, in | 30.14948 | 30.14948008 | 30.14948008 | 0.01 |
| B · Item 2 | Bending utilization | 4.87845 | 4.878447436 | 4.878447436 | 0.0001 |
| A · Item 2 | Peak moment, lbf·in | 13344.83 | 13344.83105 | 13344.83105 | 1 |
| A · Item 2 | Planar stress, psi | 70335.11 | 70335.10953 | 70335.10953 | 5 |
| B · Item 3 | A (in-based) | 1.875 | 1.875 | 1.875 | 1e-08 |
| B · Item 3 | I (in-based) | 0.166015625 | 0.166015625 | 0.166015625 | 1e-08 |
| B · Item 3 | ctop (in-based) | 0.875 | 0.875 | 0.875 | 1e-08 |
| B · Item 3 | Stop (in-based) | 0.189732143 | 0.1897321429 | 0.1897321429 | 1e-08 |
| B · Item 3 | Sbottom (in-based) | 0.442708333 | 0.4427083333 | 0.4427083333 | 1e-08 |
| B · Item 3 | Centroid from underside, in | 0.375 | 0.375 | 0.375 | 1e-08 |
| B · Item 3 | Net height, in | 1.25 | 1.25 | 1.25 | 1e-08 |
| B · Item 3 | Left support, lbf | 755.1924 | 755.1923979 | 755.1923979 | 0.1 |
| B · Item 3 | Right support, lbf | 919.9616 | 919.9616483 | 919.9616483 | 0.1 |
| B · Item 3 | Critical seat x, in | 25.625 | 25.625 | 25.625 | 0.01 |
| B · Item 3 | Shear to left, lbf | 336.4 | 336.4038863 | 336.4038863 | 0.1 |
| B · Item 3 | Shear to right, lbf | -82.38 | -82.38462522 | -82.38462522 | 0.1 |
| B · Item 3 | Peak moment, lbf·in | 13575.44 | 13575.44152 | 13575.44152 | 1 |
| B · Item 3 | Planar stress, psi | 71550.56 | 71550.56239 | 71550.56239 | 5 |
| B · Item 3 | Free lateral stress, psi | 78870.12 | 78870.12392 | 78870.12392 | 5 |
| B · Item 3 | Average shear, psi | 490.65 | 490.6462124 | 490.6462124 | 5 |
| B · Item 3 | Deflection, in | 0.21987 | 0.2198704561 | 0.2198704561 | 0.0001 |
| B · Item 3 | Deflection peak x, in | 26.52014 | 26.52013872 | 26.52013872 | 0.01 |
| B · Item 3 | Bending utilization | 4.87845 | 4.878447436 | 4.878447436 | 0.0001 |
| A · Item 3 | Peak moment, lbf·in | 13344.83 | 13344.83105 | 13344.83105 | 1 |
| A · Item 3 | Planar stress, psi | 70335.11 | 70335.10953 | 70335.10953 | 5 |
| Illustrative only | Torque, lbf·in | 418.79 | 418.7885115 | 418.7885115 | 0.01 |
| Illustrative only | Angle estimate, psi | 1340 | 1340.123237 | 1340.123237 | 5 |
| 18 seats | Left support, lbf | 7257.019 | 7257.018865 | 7257.018865 | 0.1 |
| 18 seats | Right support, lbf | 7253.981 | 7253.981135 | 7253.981135 | 0.1 |
| 18 seats | Peak moment, lbf·ft | 13780.47 | 13780.46812 | 13780.46812 | 0.083333 |
| 18 seats | Planar stress, psi | 11211.23 | 11211.2283 | 11211.2283 | 5 |
| 18 seats | Deflection, in | 0.068951 | 0.0689506727 | 0.0689506727 | 0.0001 |

## Interpretation

The KFR bending result uses the calculated moment before rounding. Using the rounded report moment of 13,800 lbf·ft gives a different stress. Each example checks a defined calculation method. The results do not verify any actual lift.

Run `python verification/check_simplified.py` to repeat these checks. The standard test suite also checks unequal shares, partial beam selection, overhangs, local cuts, force duplication and separate stress peaks.

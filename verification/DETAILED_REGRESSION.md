# Detailed frame regression

Phase 3 reproduced all 3,427 recorded values from nine Phase 2 cases exactly on this test system. Repeating the comparison with inactive simplified settings saved alongside the detailed design gave identical results. Both runs included a design JSON round trip and a project save, reload and restore for every case.

The baseline comes from the original Engineering_Calculators_Phase2.zip, SHA-256 `203361ae9231dd2f227650a93ffe21c3c978fc26f69b6bb0da6d1cabc9c2e0a3`. The detailed solver ran directly from that archive. The current solver used its own copies of the same four test designs. The ninth case adds unequal coil shares, a prescribed frame share, a load factor, point and distributed loads, and five lateral restraints. All comparisons use full precision before display rounding.

| Fixture | Bending | Phase 2 peak stress (psi) | Phase 3 peak stress (psi) |
| --- | --- | ---: | ---: |
| Two layers | Planar | 25,780.03 | 25,780.03 |
| Two layers | Free lateral | 29,511.98 | 29,511.98 |
| Four layers | Planar | 121,062.99 | 121,062.99 |
| Four layers | Free lateral | 130,816.59 | 130,816.59 |
| Partial-length weldment | Planar | 2,431.48 | 2,431.48 |
| Partial-length weldment | Free lateral | 2,663.08 | 2,663.08 |
| Blocks | Planar | 36,258.37 | 36,258.37 |
| Blocks | Free lateral | 39,179.58 | 39,179.58 |
| Two layers with additional loads | Braced lateral | 53,561.21 | 53,561.21 |

The script also checks reactions, total loads, equilibrium residuals, contact forces and gaps, rod tension and stress, beam shear extrema, bending moments, extreme fibre stresses and displacements. Absolute comparison tolerances are 0.005 psi, 0.001 lbf, 0.01 lbf·in and 0.00000001 in. These are software regression tolerances. The comparisons establish continuity with Phase 2 for these cases only. Some cases intentionally exceed the elastic range and are unsuitable as design examples.

## Reproduce

From the application directory, use the installed runtime dependencies and the included detailed_phase2.json baseline.

```sh
python verification/check_detailed.py
python verification/check_detailed.py --inactive
```

To check the baseline directly against the original archive, provide its path.

```sh
python verification/check_detailed.py --phase2 Engineering_Calculators_Phase2.zip
```

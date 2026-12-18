"""Regression cases for straight-lift hole checks and combined stresses.

Run from the app directory with
    python -m unittest discover -s tests -p test_lug_numeric.py -v

Expected results are static fixtures. No user interface, numerical packages or
network access are needed. A passing local check is not an assembly rating.
"""
import json
import math
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import lug_engine  # noqa: E402

FIXTURES = json.loads((HERE / 'lug_fixtures' / 'local_holes.json').read_text(encoding='utf-8'))
CASES = {case['id']: case for case in FIXTURES['cases']}


def model_for(case):
    """Translate a unit-explicit fixture to an isolated engineering model."""
    inputs = case['inputs'].copy()
    # All reference strengths already use this category's design factor.
    if inputs.pop('Nd') != 3:
        raise ValueError('This suite covers Design Category B only.')
    model = lug_engine.new_model()
    model.update(material='Custom', pin_verified=True)
    model.update(inputs)
    return model


class LocalHoleChecks(unittest.TestCase):
    def check_case(self, name):
        case = CASES[name]
        expected = case['expected']
        state = lug_engine.calculate(model_for(case))
        actual = state['critical']
        self.assertEqual(state['P'], case['inputs']['load'], name)
        self.assertEqual(state['local_status'], 'PASS' if expected['pass'] else 'FAIL', name)
        self.assertEqual(actual['gov'], expected['gov'], name)
        # Compare intermediate checks too. A correct minimum cannot conceal
        # a bad calculation in a non-governing mode.
        for key, reference in expected.items():
            if key in ('gov', 'pass'):
                continue
            observed = actual[key]
            self.assertTrue(
                math.isclose(observed, reference, rel_tol=5e-10, abs_tol=1e-11),
                f'{name} {key}: expected {reference!r}, got {observed!r}',
            )

    def check_group(self, names):
        for name in names:
            with self.subTest(case=name):
                self.check_case(name)

    def test_report_examples_and_small_pin_sensitivity(self):
        self.check_group(['report3_assumed_arc', 'report3_original_flat', 'report12_14',
                          'report3_sensitive_only', 'report12_sensitive_only'])

    def test_angle_holes_with_end_corners(self):
        # Here both shear planes intersect the flat surface before the corner.
        for thickness in (0.375, 0.5):
            for diameter in (1.125, 1.25):
                name = f'angle_t{thickness}_p{diameter}'
                with self.subTest(case=name):
                    self.check_case(name)

    def test_pin_to_hole_ratio_cutoff(self):
        # At exactly 0.90 the reduction still applies. In binary arithmetic,
        # 1.08 / 1.2 can round above 0.90 even though it equals 0.90 exactly.
        self.check_group(['ratio_1.799999', 'ratio_1.8', 'ratio_1.800001',
                          'exact_decimal_ratio_at_0.90', 'ratio_2'])

    def test_governing_modes_and_effective_width_caps(self):
        self.check_group(['tension_governs', 'shear_governs', 'fracture_governs',
                          'weaker_pin', 'four_t_cap'])

    def test_bearing_boundary_before_rounding(self):
        # All three utilizations display as 100.00% with two decimals.
        # The force one centipound above the allowable must still fail.
        self.check_group(['below_limit', 'exact_limit', 'above_limit'])

    def test_arc_geometry(self):
        self.check_group(['larger_arc', 'arc_and_shear'])

    def test_radius_that_cannot_meet_the_sides_is_rejected(self):
        model = model_for(CASES['larger_arc'])
        model['r'] = 4.0  # The side intersects the circle. No tangent exists.
        with self.assertRaises(ValueError):
            lug_engine.calculate(model)

    def test_asymmetric_shear_loss_at_a_rounded_corner(self):
        # The shear line is 0.4950542254 in from the center. The rounded
        # corner starts 0.350 in from it. Only the free end loses material
        # on the angle. A centered plate loses the same strip twice.
        loss = 0.007534822092116461
        for kind, right_loss, area, capacity in (
            ('angle', 0.0, 0.8126079470961299, 10112.454452751838),
            ('plate', loss, 0.8097823888115862, 10077.291949655295),
        ):
            with self.subTest(kind=kind):
                model = model_for(CASES['angle_t0.375_p1.25'])
                model.update(kind=kind, r=1.4)
                if kind == 'plate':
                    model.update(B=None, be=1.09375)
                g = lug_engine.calculate(model)['critical']
                self.assertAlmostEqual(g['z_left'], loss, places=11)
                self.assertAlmostEqual(g['z_right'], right_loss, places=11)
                self.assertAlmostEqual(g['Av'], area, places=11)
                self.assertAlmostEqual(g['Pv'], capacity, places=7)

    def test_frame_reactions_and_per_hole_demand(self):
        for mode, position, left, right, expected_status in (
            ('equal', None, 20000, 20000, 'PASS'),
            ('offset', 20, 20000, 20000, 'PASS'),
            ('offset', 10, 30000, 10000, 'FAIL'),
            ('offset', 30, 10000, 30000, 'FAIL'),
        ):
            with self.subTest(mode=mode, position=position):
                model = model_for(CASES['report3_assumed_arc'])
                model.update(load_mode=mode, span=40, position=position, load=40000)
                result = lug_engine.calculate(model)
                self.assertEqual(list(result['reactions']), [left, right])
                self.assertEqual(result['P'], max(left, right))
                self.assertEqual(result['local_status'], expected_status)
                self.assertAlmostEqual(result['critical']['fp'], max(left, right) / 1.5)

    def test_invalid_reaction_locations(self):
        for position in (None, -0.1, 0, 40, 40.1):
            with self.subTest(position=position):
                model = model_for(CASES['report3_assumed_arc'])
                model.update(load_mode='offset', span=40, position=position)
                with self.assertRaises(ValueError):
                    lug_engine.calculate(model)

    def test_actual_and_comparison_pins_keep_both_cases(self):
        model = model_for(CASES['angle_t0.375_p1.25'])
        model.update(load=8000, Dsmall=1.125)
        result = lug_engine.calculate(model)
        self.assertEqual(result['local_status'], 'FAIL')
        self.assertEqual(result['critical']['Dp'], 1.125)
        actual, comparison = result['cases']
        self.assertEqual(actual['Dp'], 1.25)
        self.assertGreater(actual['limit'], 8000)
        self.assertLess(comparison['limit'], 8000)
        self.assertEqual(comparison['Dactual'], 1.25)
        for pin, case_name in ((actual, 'angle_t0.375_p1.25'),
                               (comparison, 'angle_t0.375_p1.125')):
            for field in ('Cr', 'Av', 'Pt', 'Pb', 'Pv', 'Pbr'):
                self.assertAlmostEqual(pin[field], CASES[case_name]['expected'][field], places=7)

    def test_pin_strength_above_plate_yield_has_no_effect(self):
        base = CASES['report12_14']
        model = model_for(base)
        model['FyPin'] = 105000
        values = lug_engine.calculate(model)['critical']
        self.assertAlmostEqual(values['Pbr'], base['expected']['Pbr'], places=7)

    def test_proportional_scaling_of_load_and_strengths(self):
        model = model_for(CASES['report3_assumed_arc'])
        for strength_scale in (0.5, 2.0):
            with self.subTest(strength_scale=strength_scale):
                revised = model.copy()
                for strength in ('Fy', 'Fu', 'FyPin'):
                    revised[strength] *= strength_scale
                revised['load'] *= strength_scale
                result = lug_engine.calculate(revised)['critical']
                original = CASES['report3_assumed_arc']['expected']
                for mode in ('Pt', 'Pb', 'Pv', 'Pbr'):
                    self.assertAlmostEqual(result[mode], original[mode] * strength_scale, places=6)
                self.assertAlmostEqual(result['utilPct'], original['utilPct'], places=7)


class CombinedStressChecks(unittest.TestCase):
    """Check signed stresses and prevent incomplete cases from receiving PASS."""

    def setUp(self):
        # Synthetic stresses in psi, colocated in the same local axes. These
        # values do not represent measured or calculated member stresses in
        # the source report.
        self.model = model_for(CASES['report3_assumed_arc'])
        self.model.update(member='stresses', member_confirmed=True,
                          basis='Unit test for a single critical point.',
                          sx=6000, sy=-2000, tau=2000,
                          lx=-3000, ly=-2000, lt=3000, interaction=98)

    def evaluate(self, **changes):
        return lug_engine.calculate({**self.model, **changes})

    def test_signed_same_point_superposition(self):
        result = self.evaluate()
        self.assertEqual(result['status'], 'PASS')
        combined = result['combined']
        self.assertEqual((combined['fx'], combined['fy'], combined['fv']),
                         (3000, -4000, 5000))
        # 3^2 - 3*(-4) + (-4)^2 + 3*5^2 = 112 ksi^2.
        self.assertAlmostEqual(combined['vm'], 10583.005244258362, places=7)
        self.assertAlmostEqual(combined['allow'], 14666.666666666666, places=7)
        self.assertAlmostEqual(combined['utilPct'], 72.1568539381252, places=7)

    def test_combined_and_member_checks_can_fail_independently(self):
        self.assertEqual(self.evaluate(interaction=100)['status'], 'PASS')
        for change in (dict(sx=15000), dict(interaction=100.001)):
            with self.subTest(change=change):
                result = self.evaluate(**change)
                self.assertEqual(result['local_status'], 'PASS')
                self.assertEqual(result['status'], 'FAIL')
                self.assertEqual(result['combined']['vm'] > result['combined']['allow'],
                                 'sx' in change)

    def test_review_required_for_incomplete_assessment(self):
        missing = [{field: None} for field in
                   ('sx', 'sy', 'tau', 'lx', 'ly', 'lt', 'interaction')]
        missing.extend([dict(pin_verified=False), dict(member='unknown'),
                        dict(basis='  '), dict(member_confirmed=False),
                        dict(member='negligible', member_confirmed=False),
                        dict(member='negligible', basis='')])
        for change in missing:
            with self.subTest(change=change):
                result = self.evaluate(**change)
                self.assertEqual(result['local_status'], 'PASS')
                self.assertEqual(result['status'], 'REVIEW')
                self.assertTrue(result['reasons'])

    def test_explicit_zeros_and_exact_stress_boundary(self):
        same = dict(Fy=45000, sx=15000, sy=0, tau=0, lx=0, ly=0, lt=0)
        exact = self.evaluate(**same)
        self.assertEqual(exact['combined']['vm'], 15000)
        self.assertEqual(exact['status'], 'PASS')
        self.assertEqual(self.evaluate(**{**same, 'sx': 15000.01})['status'], 'FAIL')

    def test_known_failure_has_priority_over_review(self):
        for change in (dict(load=30000, member='unknown'),
                       dict(sx=15000, pin_verified=False),
                       dict(interaction=105, lt=None)):
            with self.subTest(change=change):
                self.assertEqual(self.evaluate(**change)['status'], 'FAIL')

    def test_angle_requires_load_path_confirmation(self):
        model = model_for(CASES['angle_t0.5_p1.25'])
        model.update(member='negligible', basis='Unit test assumption.',
                     member_confirmed=True, side_verified=False)
        self.assertEqual(lug_engine.calculate(model)['status'], 'REVIEW')
        model['side_verified'] = True
        self.assertEqual(lug_engine.calculate(model)['status'], 'PASS')

    def test_invalid_member_interaction_is_rejected(self):
        with self.assertRaises(ValueError):
            self.evaluate(interaction=-1)


if __name__ == '__main__':
    unittest.main()

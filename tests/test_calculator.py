import unittest
from srs_engine import (
    SRSInputs,
    calculate_sg_resident_tax,
    calculate_upfront_srs_tax_savings,
    evaluate_srs_strategy,
)


class TestSRSCalculator(unittest.TestCase):
    def test_sg_resident_tax_brackets(self):
        self.assertEqual(calculate_sg_resident_tax(20_000), 0.0)
        self.assertEqual(calculate_sg_resident_tax(30_000), 200.0)
        self.assertEqual(calculate_sg_resident_tax(40_000), 550.0)
        self.assertEqual(calculate_sg_resident_tax(80_000), 3_350.0)
        self.assertEqual(calculate_sg_resident_tax(120_000), 7_950.0)

    def test_upfront_relief_respects_foreigner_and_80k_caps(self):
        savings_high, relief_high = calculate_upfront_srs_tax_savings(160_000, 50_000, other_personal_reliefs=0)
        self.assertEqual(relief_high, 35_700.0)
        self.assertGreater(savings_high, 0.0)

        # Overall 80k cap: if other reliefs = 60k, only 20k SRS relief room remains
        _, relief_capped = calculate_upfront_srs_tax_savings(160_000, 35_700, other_personal_reliefs=60_000)
        self.assertEqual(relief_capped, 20_000.0)

    def test_three_return_scenarios_ordering(self):
        res = evaluate_srs_strategy(SRSInputs(
            current_srs_balance=20_000,
            is_current_balance_invested=True,
            annual_contribution=15_000,
            contribution_years=10,
            annual_chargeable_income=180_000,
            will_be_sg_resident_at_retirement=False,
        ))
        self.assertEqual([s.name for s in res.scenarios], ["Conservative", "Base", "Optimistic"])
        cons, base, opt = res.scenarios
        self.assertLess(cons.final_srs_balance, base.final_srs_balance)
        self.assertLess(base.final_srs_balance, opt.final_srs_balance)

    def test_uninvested_current_balance_reduces_wealth(self):
        invested = evaluate_srs_strategy(SRSInputs(
            current_srs_balance=100_000,
            is_current_balance_invested=True,
            annual_contribution=0,
            contribution_years=10,
        ))
        uninvested = evaluate_srs_strategy(SRSInputs(
            current_srs_balance=100_000,
            is_current_balance_invested=False,
            annual_contribution=0,
            contribution_years=10,
        ))
        self.assertGreater(invested.scenarios[1].final_srs_balance, uninvested.scenarios[1].final_srs_balance)
        self.assertTrue(any("uninvested" in w.lower() for w in uninvested.warnings))

    def test_early_exit_under_10_years_triggers_penalty(self):
        res = evaluate_srs_strategy(SRSInputs(
            current_srs_balance=0,
            annual_contribution=35_700,
            contribution_years=5,
            years_since_first_contribution=0,
            annual_chargeable_income=160_000,
            will_be_sg_resident_at_retirement=False,
        ))
        base = res.scenarios[1]
        self.assertFalse(base.qualifies_for_10yr_concession)
        self.assertGreater(base.early_withdrawal_penalty, 0.0)

    def test_form_ir37b1_concession_vs_24pct_wht(self):
        under_200k = evaluate_srs_strategy(SRSInputs(
            annual_contribution=12_000,
            contribution_years=10,
            annual_chargeable_income=160_000,
            will_be_sg_resident_at_retirement=False,
            has_other_sg_income_at_withdrawal=False,
        ))
        over_200k = evaluate_srs_strategy(SRSInputs(
            annual_contribution=35_700,
            contribution_years=10,
            annual_chargeable_income=240_000,
            will_be_sg_resident_at_retirement=False,
            has_other_sg_income_at_withdrawal=False,
        ))
        self.assertTrue(under_200k.scenarios[1].qualifies_for_ir37b1_15pct)
        self.assertEqual(under_200k.scenarios[1].withholding_rate_applied, 0.15)
        self.assertFalse(over_200k.scenarios[1].qualifies_for_ir37b1_15pct)
        self.assertEqual(over_200k.scenarios[1].withholding_rate_applied, 0.24)

    def test_resident_staggered_withdrawal_beats_non_resident(self):
        common = dict(
            annual_contribution=20_000,
            contribution_years=10,
            annual_chargeable_income=180_000,
        )
        res_stay = evaluate_srs_strategy(SRSInputs(will_be_sg_resident_at_retirement=True, **common))
        res_leave = evaluate_srs_strategy(SRSInputs(will_be_sg_resident_at_retirement=False, **common))
        self.assertGreater(
            res_stay.scenarios[1].pv_net_tax_savings,
            res_leave.scenarios[1].pv_net_tax_savings,
        )

    def test_resident_retirement_other_income_increases_exit_tax(self):
        no_other = evaluate_srs_strategy(SRSInputs(
            annual_contribution=20_000,
            contribution_years=10,
            annual_chargeable_income=180_000,
            will_be_sg_resident_at_retirement=True,
            retirement_other_taxable_income=0.0,
        ))
        with_rental = evaluate_srs_strategy(SRSInputs(
            annual_contribution=20_000,
            contribution_years=10,
            annual_chargeable_income=180_000,
            will_be_sg_resident_at_retirement=True,
            retirement_other_taxable_income=60_000.0,
        ))
        self.assertGreater(
            with_rental.scenarios[1].exit_final_tax_liability,
            no_other.scenarios[1].exit_final_tax_liability,
        )


if __name__ == "__main__":
    unittest.main()

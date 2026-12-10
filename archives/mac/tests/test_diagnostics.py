import unittest

import numpy as np

from chmm_repro.config import rng
from chmm_repro.diagnostics import acf, diagnose, summarize_conditions


class DiagnosticTests(unittest.TestCase):
    def test_independent_shifted_and_autocorrelated_chains(self):
        generator = rng("unit", "diagnostics")
        independent = generator.normal(size=(4, 4000))
        iid = diagnose(independent)
        self.assertLess(iid["rhat"], 1.01)
        self.assertGreater(iid["bulk_ess"], 5000)
        shifted = independent + np.arange(4)[:, None]
        self.assertGreater(diagnose(shifted)["rhat"], 1.1)
        ar = independent.copy()
        for step in range(1, ar.shape[1]):
            ar[:, step] += .95 * ar[:, step-1]
        result = diagnose(ar)
        self.assertGreater(acf(ar[0])[1], .9)
        self.assertGreater(result["iat"], 12)
        self.assertLess(result["raw_ess"], iid["raw_ess"])
        self.assertEqual(diagnose(np.zeros((4,20)))["status"], "constant")

    def test_separate_source_sd_and_conditional_mcse(self):
        conditions = [{"accepted": True, "observables": {"test_loss": {"mean": value, "mcse": err}}}
                      for value, err in ((1., .1), (3., .2))]
        result = summarize_conditions(conditions, "test_loss")
        self.assertEqual(result["mean"], 2.)
        self.assertAlmostEqual(result["source_sd"], np.sqrt(2))
        self.assertAlmostEqual(result["conditional_mcse_of_mean"], np.sqrt(.05)/2)

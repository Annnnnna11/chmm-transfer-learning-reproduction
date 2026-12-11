from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from chmm_repro.config import DataConfig, load_config, seed_key
from chmm_repro.data import CHMM, generate, statistics


class DataTests(unittest.TestCase):
    def test_column_replacement_endpoints_and_teacher(self):
        config = DataConfig("endpoints", 10, 5, 16, 12, 8, 0)
        same = generate(config)
        np.testing.assert_array_equal(same.fs, same.ft)
        np.testing.assert_array_equal(same.theta_s, same.theta_t)
        all_replaced = generate(replace(config, rho=1, q_teacher=0))
        np.testing.assert_array_equal(all_replaced.ft, all_replaced.feature_noise)
        np.testing.assert_array_equal(all_replaced.theta_t, all_replaced.teacher_noise)
        mid = generate(replace(config, rho=.3, eta_feature=.8, q_teacher=-1))
        np.testing.assert_array_equal(mid.ft[:, :2], mid.feature_noise[:, :2])
        np.testing.assert_allclose(mid.ft[:, 2:], .8 * mid.fs[:, 2:] + .6 * mid.feature_noise[:, 2:])
        np.testing.assert_array_equal(mid.theta_t, -mid.theta_s)
        self.assertFalse(np.array_equal(same.ct, same.ctest[:len(same.ct)]))

    def test_saved_instance_and_statistics(self):
        config = DataConfig("statistics", 100, 50, 500, 200, 100, .37, .8, .6)
        data = generate(config)
        with TemporaryDirectory() as work:
            path = Path(work) / "data.npz"
            data.save(path)
            restored = CHMM.load(path, config)
            for name in data.arrays:
                np.testing.assert_array_equal(data.arrays[name], restored.arrays[name])
            stats = statistics(restored, work)
            self.assertLess(abs(stats["feature_relationship"]["cross_moment_z"]), 5)
            self.assertEqual(stats["train_test"]["latent_row_overlap"], 0)
            with self.assertRaises(ValueError):
                CHMM.load(path, replace(config, eta_feature=1))
            restored.ctest[0] = restored.ct[0]
            restored.x_test[0] = restored.xt[0]
            restored.y_test[0] = restored.yt[0]
            with self.assertRaisesRegex(ValueError, "duplicate"):
                restored.validate()

    def test_reference_config_and_random_streams(self):
        reference = load_config("studies/01_reference_reproduction/configs/chmm_reference.json")
        self.assertEqual((reference.data.ps, reference.data.pt, reference.data.n0, reference.data.latent),
                         (800, 200, 500, 300))
        self.assertEqual(reference.ratios, {"alpha_s": 1.6, "alpha_t": .4})
        self.assertNotEqual(seed_key("source_latent"), seed_key("target_latent"))

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from chmm_repro.config import Prior, rng
from chmm_repro.model import GibbsEnergy, Weights, features, frozen_observables, frozen_posterior
from chmm_repro.sampling import ChainPlan, langevin_step, run_chain


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.rng = rng("unit", "energy")
        self.x, self.y = self.rng.normal(size=(7, 3)), self.rng.normal(size=7)
        self.prior = Prior(.19, 1.4, .8)
        self.ws = self.rng.normal(size=(4, 3))
        self.weights = Weights.initialize(4, 3, self.prior, self.rng)

    def test_data_prior_coupling_and_combined_gradients(self):
        model = GibbsEnergy(self.x, self.y, self.prior, 2.1, self.ws)
        independent = GibbsEnergy(self.x, self.y, self.prior)
        _, data_w, data_v = model.data_loss_gradient(self.weights)
        total_w, total_v = model.gradient(self.weights)
        prior_w, prior_v = independent.gradient(self.weights)
        np.testing.assert_allclose(prior_w-data_w, .19*1.4*self.weights.hidden, atol=1e-12)
        np.testing.assert_allclose(prior_v-data_v, .19*.8*self.weights.readout, atol=1e-12)
        np.testing.assert_allclose(total_w-prior_w, .19*2.1*(self.weights.hidden-self.ws), atol=1e-12)
        np.testing.assert_array_equal(total_v, prior_v)
        for param, analytic, data_grad in ((self.weights.hidden, total_w, data_w),
                                          (self.weights.readout, total_v, data_v)):
            for index in np.ndindex(param.shape):
                initial = param[index]
                param[index] = initial + 1e-5
                plus = model.observables(self.weights)
                param[index] = initial - 1e-5
                minus = model.observables(self.weights)
                param[index] = initial
                self.assertAlmostEqual((plus["energy"]-minus["energy"])/2e-5, analytic[index], places=8)
                self.assertAlmostEqual((plus["train_loss"]-minus["train_loss"])/2e-5, data_grad[index], places=8)

    def test_frozen_f27_dual_and_update(self):
        design = features(self.x, self.ws)
        dual = design @ design.T / self.prior.readout + self.prior.temperature * np.eye(len(self.x))
        mu, covariance = frozen_posterior(self.x, self.y, self.ws, self.prior)
        np.testing.assert_allclose(mu, design.T @ np.linalg.solve(dual, self.y) / self.prior.readout, atol=1e-12)
        np.testing.assert_allclose(covariance, np.eye(len(mu))/self.prior.readout
                                   - design.T @ np.linalg.solve(dual, design)/self.prior.readout**2, atol=1e-12)
        observed = frozen_observables(self.x, self.y, self.ws, mu, covariance)
        self.assertGreater(observed["test_loss"], 0)
        model = GibbsEnergy(self.x, self.y, self.prior, source=self.ws, frozen=True)
        weights = Weights(self.ws.copy(), mu.copy())
        noise = rng("unit", "noise")
        expected = mu + np.sqrt(2*self.prior.temperature*.001) * rng("unit", "noise").standard_normal(mu.shape)
        langevin_step(model, weights, .001, noise)
        np.testing.assert_allclose(weights.readout, expected, atol=1e-12)
        np.testing.assert_array_equal(weights.hidden, self.ws)

    def test_checkpoint_restores_weights_samples_and_rng(self):
        plan = ChainPlan(5, 16, 3, 2, .001, 7)
        model = GibbsEnergy(self.x, self.y, self.prior, 1, self.ws)
        baseline_source = self.ws.copy()
        labels = ("test", "resume")
        with TemporaryDirectory() as work:
            one, two = (Path(work) / f"{i}.npz" for i in (1, 2))
            run_chain(model, self.weights, plan, labels, one, self.x, self.y)
            run_chain(model, self.weights, plan, labels, two, self.x, self.y, stop_after=21)
            run_chain(model, self.weights, plan, labels, two, self.x, self.y)
            with np.load(one) as a, np.load(two) as b:
                for key in a.files:
                    np.testing.assert_array_equal(a[key], b[key])
            with self.assertRaisesRegex(ValueError, "mismatch"):
                run_chain(model, self.weights, plan, ("wrong",), two, self.x, self.y)
        np.testing.assert_array_equal(model.source, baseline_source)
        np.testing.assert_array_equal(self.ws, baseline_source)

    def test_budget_extension_matches_uninterrupted(self):
        plan = ChainPlan(5, 8, 3, 2, .001, 7)
        extended = replace(plan, retained=16)
        model = GibbsEnergy(self.x, self.y, self.prior)
        labels = ("test", "extend")
        with TemporaryDirectory() as work:
            first, second = (Path(work) / f"{i}.npz" for i in (1, 2))
            run_chain(model, self.weights, plan, labels, first, self.x, self.y)
            run_chain(model, self.weights, extended, labels, first, self.x, self.y)
            run_chain(model, self.weights, extended, labels, second, self.x, self.y)
            with np.load(first) as a, np.load(second) as b:
                for key in a.files:
                    np.testing.assert_array_equal(a[key], b[key])

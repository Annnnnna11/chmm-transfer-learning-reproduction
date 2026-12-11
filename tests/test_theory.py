from dataclasses import replace
import unittest

import numpy as np
from scipy.special import erf

from chmm_repro.config import load_config, rng
from chmm_repro.data import generate
from chmm_repro.theory import (SourceAction, TransferAction, covariance_scales, erf_kernel,
                               gram, solve_points)


class TheoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = load_config("studies/01_reference_reproduction/configs/chmm_diagnostic.json")
        cls.data = generate(cls.config.data)
        cls.report, cls.predictions = solve_points(cls.data, cls.config)

    def test_gram_kernel_and_replica_limits(self):
        x = self.data.xt
        np.testing.assert_allclose(gram(x, x)[0, 1], x[0]@x[1]/x.shape[1])
        self.assertEqual(covariance_scales(1, 1, 0), (1, 1, 0, 0))
        self.assertEqual(covariance_scales(2, 1, "freeze"), (.5,)*4)
        self.assertAlmostEqual(covariance_scales(1, 1, 1)[1], .75)
        for coupling in (.5, 2):
            a_s, a_t, a_st, a_tt = covariance_scales(1.2, .8, coupling)
            cov = np.array([[a_t, a_tt, a_st], [a_tt, a_t, a_st], [a_st, a_st, a_s]])
            sample = rng("unit", "kernel", coupling).multivariate_normal(np.zeros(3), cov, size=100000)
            activated = erf(sample)
            for i,j in ((0,1),(0,2),(0,0)):
                truth = erf_kernel(cov[i:i+1,j:j+1], np.array([cov[i,i]]), np.array([cov[j,j]]))[0,0]
                product = activated[:,i]*activated[:,j]
                self.assertLess(abs(product.mean()-truth), 5*product.std()/np.sqrt(len(product)))

    def test_source_and_transfer_action_derivatives(self):
        d, cfg = self.data, self.config
        source = SourceAction(d.xs, d.ys, cfg.width, cfg.source)
        state = source.solve()
        q, bar = 1.3, -.12
        _, lhs, rhs, _, _ = source.evaluate(q, bar)
        expected = lhs-rhs
        h = 1e-5
        finite = [(source.evaluate(q+h,bar)[0]-source.evaluate(q-h,bar)[0])/(2*h),
                  (source.evaluate(q,bar+h)[0]-source.evaluate(q,bar-h)[0])/(2*h)]
        np.testing.assert_allclose(expected, finite, atol=1e-8)
        action = TransferAction(source, state, d.xt, d.yt, cfg.target, 1)
        z = np.array([1.4,.2,.13,-.1,-.05,-.03])
        _, lhs, rhs, _, _ = action.evaluate(z)
        expected = (lhs-rhs)[[4,5,3,1,2,0]] * [1,-1,2,1,-1,2]
        finite = [(action.evaluate(z+direction*h)[0]-action.evaluate(z-direction*h)[0])/(2*h)
                  for direction in np.eye(6)]
        np.testing.assert_allclose(expected, finite, atol=1e-8)

    def test_sm70_full_block_and_batched_observables(self):
        d, cfg = self.data, self.config
        s = SourceAction(d.xs,d.ys,cfg.width,cfg.source)
        state = s.solve()
        action = TransferAction(s,state,d.xt,d.yt,cfg.target,1)
        vector = self.report["points"][1]["root"]
        q,r,c,*_ = vector
        x_test, y_test = d.x_test[:6], d.y_test[:6]
        results, mean, var = action.observables(vector,x_test,y_test,batch_size=2)
        combined = np.vstack([d.xt,x_test])
        ts = len(d.xt)
        a_t, a_tt = action.scales[1], action.scales[3]
        C = gram(combined,combined)
        vt = a_t*np.diag(C)
        Ktt = erf_kernel(a_tt*C,vt,vt)
        delta = q*erf_kernel(a_t*C,vt,vt)-r*Ktt
        B = action.cross_source(combined)
        S = cfg.source.temperature*np.eye(len(d.xs))+state.q*s.ks
        P = np.linalg.inv(cfg.target.temperature*np.eye(ts)+delta[:ts,:ts])
        cross = delta[:ts,ts:]
        J = np.vstack([-P@cross,np.eye(len(x_test))])
        M = J@J.T
        uy = d.ys @ np.linalg.solve(S,B)
        test_residual = y_test-cross.T@P@d.yt
        L = (np.trace(delta[ts:,ts:]-cross.T@P@cross)+test_residual@test_residual
             +r*np.trace(M@Ktt) - c**2*np.trace(np.linalg.solve(S,B@M@B.T))
             +c**2*uy@M@uy -2*c*uy@M@np.r_[d.yt,y_test])/(2*len(y_test))
        self.assertAlmostEqual(results["test_loss"], L, places=11)
        self.assertTrue(np.all(var >= 0))

        # Independent derivative with a fictitious test precision.
        Re = r*Ktt - c*c*B.T@np.linalg.solve(S,B)
        residual = np.r_[d.yt,y_test] - c*uy
        def phi(tau):
            precision = np.diag(np.r_[np.full(ts,1/cfg.target.temperature), np.full(len(y_test),tau)])
            system = np.eye(len(combined)) + precision@delta
            H = np.linalg.solve(system,precision)
            return np.linalg.slogdet(system)[1] + np.trace(H@Re) + residual@H@residual
        h = 1e-5
        self.assertAlmostEqual((phi(h)-phi(-h))/(4*h*len(y_test)), L, places=8)

        def target_action(readout_precision):
            prior = replace(cfg.target, readout=readout_precision)
            return TransferAction(s,state,d.xt,d.yt,prior,1).evaluate(vector)[0]
        lam = cfg.target.readout
        numerical_norm = -(target_action(lam+h)-target_action(lam-h))/(2*h)
        self.assertAlmostEqual(action.norm(vector), numerical_norm, places=8)

    def test_decoupling_freeze_and_continuation(self):
        points = self.report["points"]
        self.assertEqual([point["status"] for point in points], ["accepted"]*3)
        zero = points[0]["root"]
        np.testing.assert_allclose(np.asarray(zero)[[1,2,4,5]], 0, atol=1e-10)
        cfg, d = self.config, self.data
        changed, _ = solve_points(replace(d, ys=-d.ys), replace(cfg, couplings=(0,)))
        self.assertAlmostEqual(points[0]["test_loss"], changed["points"][0]["test_loss"], places=11)
        self.assertGreaterEqual(points[-1]["variance_min"], 0)
        accepted = [attempt["scaled_residual"] for attempt in self.report["attempts"]
                    if attempt["method"] == "tolerance_check"]
        self.assertEqual(len(accepted), 3)
        self.assertLess(max(accepted), 1e-10)

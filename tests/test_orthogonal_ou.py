from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from chmm_repro.config import Prior, rng
from chmm_repro.model import GibbsEnergy, Weights, predict
from chmm_repro.orthogonal_ou import OrthogonalOU
from experiments import slow_mixing as experiment


class OrthogonalOUTests(unittest.TestCase):
    def test_actual_b1_projection_and_gradient(self):
        projectors = {}
        for role, expected_rank in zip(experiment.ROLES, (40,10,10)):
            model, _, _, initial, split = experiment.build(role,0)
            q,u=split.q,split.u
            p=q@q.T
            assert q.shape[1]==expected_rank
            projectors[role]=p
            np.testing.assert_allclose(p@p,p,atol=1e-13)
            np.testing.assert_allclose(q.T@u,0,atol=1e-13)
            np.testing.assert_allclose(p+u@u.T,np.eye(len(p)),atol=1e-13)
            active,orth=split.split(initial)
            joined=split.reconstruct(active,orth)
            np.testing.assert_allclose(joined.hidden,initial.hidden,atol=1e-12)
            replaced=split.reconstruct(active,orth+2)
            np.testing.assert_allclose(predict(model.x,replaced),predict(model.x,initial),atol=1e-12)
            loss,_,_=model.data_loss_gradient(initial)
            np.testing.assert_allclose(split.reduced.data_loss_gradient(active)[0],loss,atol=1e-12)
            gw,gv=model.gradient(initial)
            ga,va=split.reduced.gradient(active)
            np.testing.assert_allclose(ga,gw@q,atol=1e-12)
            np.testing.assert_allclose(va,gv,atol=1e-12)
            np.testing.assert_allclose(model.gradient(replaced)[0]@q,ga,atol=1e-12)
            np.testing.assert_allclose(model.gradient(replaced)[1],va,atol=1e-12)
            np.testing.assert_allclose(gw@u,model.prior.temperature*split.precision*(orth-split.center),atol=1e-12)
        self.assertGreater(np.linalg.norm(projectors["source"]-projectors["scratch"]),1)
        np.testing.assert_array_equal(projectors["scratch"],projectors["gamma1"])

    def test_exact_ou_joint_gaussian(self):
        split=OrthogonalOU(GibbsEnergy(np.array([[1.,0.,0.]]),np.zeros(1),Prior()),.001)
        gen=rng("ou_unit","transition")
        previous=split.refresh((100000,2),gen)
        updated=previous.copy()
        split.evolve(updated,gen)
        residual=(updated-split.decay*previous)/split.innovation
        np.testing.assert_allclose(residual.mean(axis=0),0,atol=.011)
        np.testing.assert_allclose(np.cov(residual,rowvar=False),np.eye(2),atol=.014)
        np.testing.assert_allclose((previous*residual).mean(axis=0),0,atol=.011)
        expected=np.exp(-.00001)
        np.testing.assert_allclose(np.var(updated-previous,axis=0),2*(1-expected),rtol=.018)
        np.testing.assert_allclose(split.innovation**2/(1-split.decay**2),1,atol=1e-10)
        # Transition autocorrelation uses a noise-normalized estimator to resolve the small fixed-step decrement.
        rho=1-np.var(updated-previous,axis=0)/(np.var(previous,axis=0)+np.var(updated,axis=0))
        np.testing.assert_allclose((1-rho)/(1-expected),1,atol=.02)

    def test_conditional_exact_refresh(self):
        x=np.array([[1.,0.,0.]])
        source=np.array([[2.,3.,4.]])
        for gamma in (0,1):
            split=OrthogonalOU(GibbsEnergy(x,np.zeros(1),Prior(),gamma,source),.001)
            gen=rng("ou_unit","conditional",gamma)
            values=split.refresh((100000,2),gen)
            np.testing.assert_allclose(values.mean(axis=0),gamma*(source@split.u)[0]/(1+gamma),atol=.009)
            np.testing.assert_allclose(np.cov(values,rowvar=False),np.eye(2)/(1+gamma),atol=.014)
            again=split.refresh((100000,2),gen)
            np.testing.assert_allclose(((values-values.mean(axis=0))*(again-again.mean(axis=0))).mean(axis=0),0,atol=.01)

    def test_all_methods_checkpoint_replay(self):
        def tiny(*_):
            x=np.array([[1.,0.,0.]])
            model=GibbsEnergy(x,np.zeros(1),Prior())
            return model,np.array([[0.,1.,0.],[1.,0.,1.]]),np.zeros(2),Weights(
                np.array([[.2,.1,-.2]]),np.array([.25])),OrthogonalOU(model,.001)
        for method in experiment.METHODS:
            with self.subTest(method=method), tempfile.TemporaryDirectory() as directory, patch.object(
                    experiment,"build",tiny), patch.object(experiment,"BLOCK",1000), patch.object(
                    experiment,"INTERVAL",100):
                entries=[]
                for group,stages in (("whole",(2000,)),("resume",(1000,2000))):
                    root=Path(directory)/group
                    with patch.object(experiment,"ROOT",root):
                        for end in stages:
                            experiment.worker("toy",method,0,end,float("inf"))
                    with np.load(root/"chains/toy"/method/"lane0.npz",allow_pickle=False) as cp:
                        entries.append({k:cp[k] for k in ("hidden","readout","orthogonal","rng","ou_rng","trace")})
                for key,values in entries[0].items():
                    if key=="trace":
                        np.testing.assert_array_equal(values[:,2:],entries[1][key][:,2:])
                    else:
                        np.testing.assert_array_equal(values,entries[1][key])

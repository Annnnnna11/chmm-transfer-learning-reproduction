"""Run regression and exact Gaussian validation, and archive distribution draws."""
import io
import unittest
from pathlib import Path

from experiments.slow_mixing import ROOT, DT
import numpy as np

from chmm_repro.config import Prior, rng, write_json
from chmm_repro.formal_chains import save_npz
from chmm_repro.model import GibbsEnergy
from chmm_repro.orthogonal_ou import OrthogonalOU


if __name__=="__main__":
    suite=unittest.defaultTestLoader.discover("tests")
    stream=io.StringIO()
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    rows={}
    arrays={}
    for gamma in (0,1):
        source=np.array([[2.,3.,4.]])
        model=GibbsEnergy(np.array([[1.,0.,0.]]),np.zeros(1),Prior(),gamma,source)
        split=OrthogonalOU(model,DT)
        gen=rng("slow_mixing","validation",gamma)
        initial=split.refresh((50000,2),gen)
        after=initial.copy()
        split.evolve(after,gen)
        refreshed=split.refresh(after.shape,gen)
        arrays.update({f"gamma{gamma}_{key}":value for key,value in
                       (("exact_ou",after),("refresh",refreshed),("previous",initial))})
        rows[str(gamma)]={"expected_mean":np.broadcast_to(split.center,(1,2))[0],
                         "expected_variance":1/split.precision,"expected_lag1":split.decay,
                         "ou_mean":after.mean(axis=0),"ou_cov":np.cov(after,rowvar=False),
                         "refresh_mean":refreshed.mean(axis=0),"refresh_cov":np.cov(refreshed,rowvar=False),
                         "ou_empirical_lag1":[np.corrcoef(a,b)[0,1] for a,b in zip(initial.T,after.T)],
                         "refresh_empirical_cross_correlation":[np.corrcoef(a,b)[0,1] for a,b in zip(initial.T,refreshed.T)]}
    save_npz(ROOT/"gaussian_validation.npz",**arrays)
    write_json(ROOT/"slow_mixing_validation_tests.json",{"passed":result.wasSuccessful(),
               "tests_run":result.testsRun,"failures":len(result.failures),"errors":len(result.errors),
               "log":stream.getvalue(),"analytic_gaussian":rows})
    print(stream.getvalue())
    if not result.wasSuccessful():
        raise SystemExit(1)

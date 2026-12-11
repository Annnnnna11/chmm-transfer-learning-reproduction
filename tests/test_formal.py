from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import Mock, patch

import numpy as np

from chmm_repro.config import load_config
from chmm_repro.data import generate
from chmm_repro.formal import FormalRun, StopRun
from chmm_repro.formal_chains import advance, get_draws


class FormalRunTests(unittest.TestCase):
    def test_checkpoint_shards_resume_exactly_and_deadline_stops(self):
        config = load_config("studies/01_reference_reproduction/configs/chmm_diagnostic.json")
        config = replace(config, width=4, data=replace(config.data, ps=8,pt=5,test=12,n0=5,latent=4))
        data = generate(config.data)
        with TemporaryDirectory() as directory:
            one, two = [Path(directory)/label/"chain_0" for label in ("one","two")]
            for path, steps in ((one,1030),(one,2040),(two,2040)):
                advance(path,"source",0,.001,steps,time.time()+60,config,data,"test-data")
            with np.load(one/"latest.npz") as a,np.load(two/"latest.npz") as b:
                for key in ("step","hidden","readout","rng_state","trace"):
                    np.testing.assert_array_equal(a[key],b[key])
            draws = [get_draws(path.parent,0,[1000,2000]) for path in (one,two)]
            for step in (1000,2000):
                for first,second in zip(draws[0][step],draws[1][step]):
                    np.testing.assert_array_equal(first,second)
            stopped=advance(one,"source",0,.001,3000,time.time()+1,config,data,"test-data")
            self.assertEqual(stopped["step"],2040)

    def test_gate_two_never_starts_on_failed_gate_one(self):
        with TemporaryDirectory() as directory:
            run=FormalRun.__new__(FormalRun)
            run.root=Path(directory)
            run.paths={"gate1":"Incomplete","gate2":"Incomplete"}
            run.config=run.data=run.budget=None
            run.initialize=Mock()
            run.theory=Mock(return_value={"points":[]})
            run.gate1=Mock(side_effect=StopRun("source did not pass"))
            run.gate2=Mock()
            run.compare=Mock(return_value={"actual_paired_k":0})
            with patch("chmm_repro.formal.statistics"),patch("chmm_repro.formal.progress"),patch("chmm_repro.formal_report.finalize") as finish:
                run.run()
            run.gate2.assert_not_called()
            self.assertEqual(run.paths["gate1"],"Incomplete")
            self.assertEqual(run.paths["reason"],"source did not pass")
            finish.assert_called_once()

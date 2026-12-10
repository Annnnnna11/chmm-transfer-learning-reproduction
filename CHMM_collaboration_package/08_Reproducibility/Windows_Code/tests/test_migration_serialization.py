from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
import numpy as np

from chmm_repro.config import write_json
from chmm_repro.formal import active_budget, create_budget


class MigrationTests(unittest.TestCase):
    def test_numpy_values_keep_native_json_types(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)/"d.json"
            write_json(path,{"train_loss":{"accepted":np.bool_(True)},
                             "n":np.int64(5),"x":np.float32(.5),"arr":np.array([1,2]),"bools":np.array([False,True])})
            data=json.loads(path.read_text())
            self.assertIs(data["train_loss"]["accepted"],True)
            self.assertEqual(data["n"],5)
            self.assertEqual(data["x"],.5)
            self.assertEqual(data["arr"],[1,2])
            self.assertEqual(data["bools"],[False,True])
            for value in (np.float32(np.nan),np.array([np.inf]),np.float64(-np.inf)):
                with self.assertRaises(ValueError):
                    write_json(path,{"nested":[value]})
            self.assertEqual(json.loads(path.read_text()),data)

    def test_budget_keeps_history_and_requires_timezone(self):
        with TemporaryDirectory() as temp:
            p=Path(temp)
            f=p/"budget.json"
            original=b'{"compute_deadline_unix": 0}'
            f.write_bytes(original)
            with self.assertRaises(ValueError):
                create_budget(p,None,"2999-01-01T00:00:00")
            create_budget(p,3,None)
            self.assertEqual(f.read_bytes(),original)
            budget=active_budget(p)
            self.assertEqual(budget["compute_deadline_unix"]-budget["started_unix"],7200)
            self.assertEqual(budget["report_deadline_unix"]-budget["compute_deadline_unix"],3600)

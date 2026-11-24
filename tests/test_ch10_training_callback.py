"""Run with the independent ML Python; core environment skips heavy imports."""
import importlib.util
from types import SimpleNamespace
import unittest

HAS_ML = bool(importlib.util.find_spec("torch") and importlib.util.find_spec("transformers"))
if HAS_ML:
    import torch
    from scripts.ch10.train import BestInMemory


@unittest.skipUnless(HAS_ML, "requires project ML environment")
class TrainingCallbackTests(unittest.TestCase):
    def test_best_weights_are_independent_and_plateau_stops(self):
        model = torch.nn.Linear(1, 1, bias=False)
        with torch.no_grad():
            model.weight.fill_(1)
        callback = BestInMemory(model)
        control = SimpleNamespace(should_training_stop=False)
        callback.on_evaluate(None, None, control, {"eval_micro_f1": 0.8})
        with torch.no_grad():
            model.weight.fill_(2)
        callback.on_evaluate(None, None, control, {"eval_micro_f1": 0.7})
        self.assertFalse(control.should_training_stop)
        callback.on_evaluate(None, None, control, {"eval_micro_f1": 0.8})
        self.assertTrue(control.should_training_stop)
        self.assertEqual(callback.best_state["weight"].item(), 1)

    def test_improvement_resets_patience(self):
        callback = BestInMemory(torch.nn.Linear(1, 1))
        control = SimpleNamespace(should_training_stop=False)
        for score in (0.5, 0.4, 0.6, 0.55):
            callback.on_evaluate(None, None, control, {"eval_micro_f1": score})
        self.assertFalse(control.should_training_stop)
        self.assertEqual(callback.best_metric, 0.6)


if __name__ == "__main__":
    unittest.main()

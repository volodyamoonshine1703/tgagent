import unittest

from core.classifier import PromptClassifier
from core.cost import adjusted_cost, estimate_cost
from core.tokens import predict_output_tokens


class CoreTests(unittest.TestCase):
    def test_cost(self):
        self.assertEqual(estimate_cost(1_000_000, 1_000_000, 10, 20), 30)
        self.assertEqual(adjusted_cost(10, 100), 0.1)

    def test_prediction(self):
        self.assertEqual(predict_output_tokens(100, 1.2), 120)

    def test_heuristic(self):
        c = PromptClassifier(None, None, 0.65)._heuristic("Напиши функцию на Python, исправь bug")
        self.assertEqual(c.category, "coding")


if __name__ == "__main__":
    unittest.main()

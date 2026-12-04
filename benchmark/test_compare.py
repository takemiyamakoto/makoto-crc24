import csv
import io
import unittest

from compare import gate_summary
from layout_control import CASES


def samples(wall=(20,) * 4, cpu=(20,) * 4, cases=CASES):
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(("mode", "bytes", "chunk", "pair", "makoto_wall_ns", "rust_wall_ns",
                     "makoto_cpu_ns", "rust_cpu_ns"))
    for mode, size, chunk in sorted(cases):
        for pair, (rust_wall, rust_cpu) in enumerate(zip(wall, cpu)):
            writer.writerow((mode, size, chunk, pair, 10, rust_wall, 10, rust_cpu))
    return stream.getvalue()


class PerformanceGateTest(unittest.TestCase):
    def test_intel_short_gate_only_applies_to_historical_policy(self):
        data = samples(wall=(5,) * 4)
        for model, policy in (("Intel", "historical"), ("Intel", "throughput"), ("AMD", "historical")):
            summary = gate_summary(data, 4, model, policy)
            self.assertEqual(len(summary), len(CASES))
            for row in summary:
                size = row["bytes"]
                expected = size >= 64 or (model == "Intel" and policy == "historical"
                                          and (size == 0 or size >= 3))
                self.assertEqual(row["gate"], "fail" if expected else "observed")

    def test_required_workload_needs_both_medians_and_three_quarters_elapsed_wins(self):
        scenarios = [
            ((9, 12, 13, 14), (20,) * 4, "pass"),
            ((9, 10, 13, 14), (20,) * 4, "fail"),
            ((20,) * 4, (10,) * 4, "fail"),
            ((10,) * 4, (20,) * 4, "fail"),
        ]
        for wall, cpu, expected in scenarios:
            with self.subTest(wall=wall, cpu=cpu):
                for row in gate_summary(samples(wall, cpu), 4, "Intel", "throughput"):
                    if row["bytes"] >= 64:
                        self.assertEqual(row["gate"], expected)

    def test_incomplete_or_invalid_measurements_fail_under_either_policy(self):
        for policy in ("historical", "throughput"):
            for data in (samples(cases=CASES - {("raw", 0, 0)}),
                         samples(wall=(20,) * 3), samples(cpu=(20, 20, 20, 0))):
                with self.assertRaises(ValueError):
                    gate_summary(data, 4, "Intel", policy)


if __name__ == "__main__":
    unittest.main()

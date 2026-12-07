"""Agent-27-owned synthetic controls; no shared test edits. Run from repo root."""
import importlib.util
import pathlib
import sys
import tempfile
import unittest
import json

ROOT = pathlib.Path(__file__).resolve().parents[5]
spec = importlib.util.spec_from_file_location('gate79', ROOT / 'scripts/ci_check_junit_gates.py')
gate = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = gate
spec.loader.exec_module(gate)


class RunnerControls(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.xml = self.root / 'report.xml'
        self.xml.write_text('<testsuite><testcase classname="tests.a" name="test_ok"/></testsuite>')
        self.manifest = self.root / 'manifest.json'
        self.write_manifest([{'gate_id': 'G', 'junit_id': 'tests.a::test_ok', 'required_for_release': True}])

    def write_manifest(self, rows):
        self.manifest.write_text(json.dumps({'gates': rows}))

    def run_gate(self, *args):
        return gate.main([str(self.xml), '--release-gate', '--gate-manifest', str(self.manifest), *args])

    def test_positive_complete_pass(self):
        self.assertEqual(self.run_gate(), 0)

    def test_missing_manifest_is_rejected(self):
        self.assertEqual(gate.main([str(self.xml), '--release-gate']), 1)

    def test_zero_required_is_rejected(self):
        self.write_manifest([{'gate_id': 'G', 'required_for_release': False}])
        self.assertEqual(self.run_gate(), 1)

    def test_duplicate_gate_id_is_rejected(self):
        row = {'gate_id': 'G', 'junit_id': 'tests.a::test_ok'}
        self.write_manifest([row, row])
        self.assertEqual(self.run_gate(), 1)

    def test_pass_does_not_hide_same_node_error(self):
        self.xml.write_text('<testsuite><testcase classname="tests.a" name="test_ok"/><testcase classname="tests.a" name="test_ok"><error message="teardown failed"/></testcase></testsuite>')
        report = gate.analyze_junit_xml(self.xml)
        self.assertEqual(gate.evaluate_gate_manifest(report, self.manifest)['not_passed_count'], 1)
        self.assertEqual(self.run_gate(), 1)

    def test_xfail_is_not_pass(self):
        self.xml.write_text('<testsuite><testcase classname="tests.a" name="test_ok"><skipped type="pytest.xfail"/></testcase></testsuite>')
        self.assertNotEqual(self.run_gate(), 0)

    def test_null_node_is_rejected(self):
        self.write_manifest([{'gate_id': 'G', 'junit_id': None}])
        self.assertEqual(self.run_gate(), 1)

    def test_forbidden_skip_is_rejected(self):
        self.assertEqual(self.run_gate('--allow-skip', 'tests.a::*'), 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)

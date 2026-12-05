import unittest
from unittest.mock import Mock, patch
from team_memory.answering import routing


class RoutingTest(unittest.TestCase):
    @patch.object(routing, '_predict')
    def test_scope(self, predict):
        adapter = Mock()
        snapshot = {'id': 's'}
        with routing.classify(adapter, snapshot, 'q'):
            self.assertIsNone(routing.route())
        predict.assert_not_called()
        with routing.enabled():
            for label in ('fact', 'operation', 'official', 'mixed', 'pair'):
                predict.return_value = '{"intent":"%s"}' % label
                with routing.classify(adapter, snapshot, 'q'):
                    self.assertEqual(routing.route(), label)
                self.assertIsNone(routing.route())
            for invalid in ('bad', '{"intent":"other"}', '{"intent":"fact","extra":1}', TimeoutError()):
                predict.side_effect = [invalid]
                with routing.classify(adapter, snapshot, 'q'):
                    self.assertEqual(routing.route(), 'mixed')
                self.assertTrue(adapter.diagnostics.put.call_args.args[1]['fallback'])
            with self.assertRaises(RuntimeError), routing.classify(adapter, snapshot, 'q'):
                raise RuntimeError()
        self.assertIsNone(routing.route())

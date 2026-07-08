"""Tests: dropped-transaction auto-expiry and manual-review pendings not
freezing review wakes."""
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import scripts.execution as ex
import scripts.market_watch as mw


def pending_record(age_hours=12.0, status='unknown', manual=True):
    return {
        'idempotency_key': 'k1', 'operation_key': 'op1', 'action': 'close',
        'pool': 'POOL', 'position': 'POS', 'status': status, 'step': None,
        'transaction_count': 1, 'next_index': 1,
        'signatures': [{'index': 0, 'signature': 'sig1', 'status': 'unknown', 'confirmation': None}],
        'created_at_ms': int(time.time() * 1000) - int(age_hours * 3600 * 1000),
        'manual_review_required': manual,
    }


def rebalance_record(age_hours=12.0, status='unknown', step='remove'):
    record = pending_record(age_hours=age_hours, status=status)
    record.update({
        'idempotency_key': 'rebalance-1',
        'operation_key': 'rebalance-op',
        'action': 'rebalance',
        'step': step,
    })
    return record


class PendingExpiryTests(unittest.TestCase):
    def run_reconcile(self, record, rpc_status):
        with tempfile.TemporaryDirectory() as td:
            old = ex.ROOT
            ex.ROOT = Path(td)
            (ex.ROOT / 'state').mkdir(); (ex.ROOT / 'logs').mkdir(); (ex.ROOT / 'config').mkdir()
            (ex.ROOT / 'state/pending_transactions.json').write_text(json.dumps([record]))
            (ex.ROOT / 'config/trading_limits.json').write_text(json.dumps({
                'max_usd_per_position': 250, 'emergency_stop_path': 'state/emergency_stop',
                'max_data_age_seconds': 180, 'max_source_price_disagreement_bps': 75,
                'min_sol_fee_reserve': 0.25}))
            try:
                with mock.patch.object(ex, 'rpc_signature_status', return_value=rpc_status):
                    retained = ex.reconcile_pending()
                queue = []
                qp = ex.ROOT / 'state/attention_queue.jsonl'
                if qp.exists():
                    queue = [json.loads(l) for l in qp.read_text().splitlines() if l.strip()]
                archived = []
                lp = ex.ROOT / 'logs/executions.jsonl'
                if lp.exists():
                    archived = [json.loads(l) for l in lp.read_text().splitlines() if l.strip()]
                return retained, queue, archived
            finally:
                ex.ROOT = old

    def run_reconcile_rpc(self, record, rpc_call):
        with tempfile.TemporaryDirectory() as td:
            old = ex.ROOT
            ex.ROOT = Path(td)
            (ex.ROOT / 'state').mkdir(); (ex.ROOT / 'logs').mkdir(); (ex.ROOT / 'config').mkdir()
            (ex.ROOT / 'state/pending_transactions.json').write_text(json.dumps([record]))
            (ex.ROOT / 'config/trading_limits.json').write_text(json.dumps({
                'max_usd_per_position': 250, 'emergency_stop_path': 'state/emergency_stop',
                'max_data_age_seconds': 180, 'max_source_price_disagreement_bps': 75,
                'min_sol_fee_reserve': 0.25}))
            try:
                with mock.patch.object(ex, 'rpc_call', side_effect=rpc_call):
                    retained = ex.reconcile_pending()
                archived = []
                lp = ex.ROOT / 'logs/executions.jsonl'
                if lp.exists():
                    archived = [json.loads(l) for l in lp.read_text().splitlines() if l.strip()]
                return retained, archived
            finally:
                ex.ROOT = old

    def run_reconcile_signature_mock(self, record, rpc_side_effect):
        with tempfile.TemporaryDirectory() as td:
            old = ex.ROOT
            ex.ROOT = Path(td)
            (ex.ROOT / 'state').mkdir(); (ex.ROOT / 'logs').mkdir(); (ex.ROOT / 'config').mkdir()
            (ex.ROOT / 'state/pending_transactions.json').write_text(json.dumps([record]))
            (ex.ROOT / 'config/trading_limits.json').write_text(json.dumps({
                'max_usd_per_position': 250, 'emergency_stop_path': 'state/emergency_stop',
                'max_data_age_seconds': 180, 'max_source_price_disagreement_bps': 75,
                'min_sol_fee_reserve': 0.25}))
            try:
                with mock.patch.object(ex, 'rpc_signature_status', side_effect=rpc_side_effect) as rpc:
                    retained = ex.reconcile_pending()
                queue = []
                qp = ex.ROOT / 'state/attention_queue.jsonl'
                if qp.exists():
                    queue = [json.loads(l) for l in qp.read_text().splitlines() if l.strip()]
                archived = []
                lp = ex.ROOT / 'logs/executions.jsonl'
                if lp.exists():
                    archived = [json.loads(l) for l in lp.read_text().splitlines() if l.strip()]
                return retained, queue, archived, rpc.call_count
            finally:
                ex.ROOT = old

    def test_old_not_found_pending_expires_and_queues_attention(self):
        retained, queue, archived = self.run_reconcile(pending_record(age_hours=12), rpc_status=None)
        self.assertEqual(retained, [], 'dropped record must leave pending')
        self.assertEqual(len(queue), 1)
        self.assertEqual(queue[0]['kind'], 'pending_expired_dropped')
        self.assertTrue(any(a.get('record', {}).get('status') == 'expired_dropped' for a in archived))

    def test_old_rebalance_remove_not_found_expires_once_and_archives(self):
        retained, queue, archived = self.run_reconcile(rebalance_record(age_hours=12), rpc_status=None)
        self.assertEqual(retained, [], 'expired rebalance remove must leave pending')
        self.assertEqual(len(queue), 1)
        self.assertEqual(queue[0]['kind'], 'pending_expired_dropped')
        self.assertTrue(any(a.get('record', {}).get('status') == 'expired_dropped' for a in archived))

    def test_already_expired_dropped_rebalance_archives_without_attention(self):
        record = rebalance_record(age_hours=12, status='expired_dropped')
        record['signatures'][0]['status'] = 'not_found'
        record['resolution'] = {'kind': 'expired_dropped'}

        retained, queue, archived, signature_calls = self.run_reconcile_signature_mock(
            record,
            AssertionError('terminal records must not query signature status'),
        )

        self.assertEqual(retained, [])
        self.assertEqual(queue, [])
        self.assertEqual(signature_calls, 0)
        self.assertTrue(any(a.get('record', {}).get('status') == 'expired_dropped' for a in archived))

    def test_rebalance_add_ready_is_still_retained(self):
        record = rebalance_record(age_hours=12, status='rebalance_add_ready', step='add')
        record['signatures'] = []
        record['transaction_count'] = None

        retained, queue, archived, signature_calls = self.run_reconcile_signature_mock(
            record,
            AssertionError('ready rebalance add should not query signature status'),
        )

        self.assertEqual(len(retained), 1)
        self.assertEqual(retained[0]['status'], 'rebalance_add_ready')
        self.assertEqual(queue, [])
        self.assertEqual(archived, [])
        self.assertEqual(signature_calls, 0)

    def test_terminal_non_rebalance_confirmed_archives_without_signature_query(self):
        record = pending_record(age_hours=1, status='confirmed')

        retained, queue, archived, signature_calls = self.run_reconcile_signature_mock(
            record,
            AssertionError('terminal records must not query signature status'),
        )

        self.assertEqual(retained, [])
        self.assertEqual(queue, [])
        self.assertEqual(signature_calls, 0)
        self.assertTrue(any(a.get('record', {}).get('status') == 'confirmed' for a in archived))

    def test_fresh_not_found_pending_is_retained(self):
        retained, queue, _ = self.run_reconcile(pending_record(age_hours=1), rpc_status=None)
        self.assertEqual(len(retained), 1, 'fresh unknown must be retained')
        self.assertEqual(queue, [])

    def test_found_but_unconfirmed_never_expires(self):
        retained, queue, _ = self.run_reconcile(
            pending_record(age_hours=48), rpc_status={'confirmationStatus': 'processed', 'err': None})
        self.assertEqual(len(retained), 1, 'a signature the chain knows about must never be auto-expired')
        self.assertEqual(queue, [])

    def test_confirmed_signature_records_transaction_fee(self):
        def rpc(method, _params):
            if method == 'getSignatureStatuses':
                return {'result': {'value': [{'confirmationStatus': 'confirmed', 'err': None}]}}
            if method == 'getTransaction':
                return {'result': {'meta': {'fee': 5000}}}
            raise AssertionError(method)

        retained, archived = self.run_reconcile_rpc(pending_record(age_hours=1), rpc)
        self.assertEqual(retained, [])
        record = archived[0]['record']
        self.assertEqual(record['signatures'][0]['fee_lamports'], 5000)
        self.assertEqual(record['total_fee_lamports'], 5000)

    def test_already_confirmed_signature_records_transaction_fee(self):
        record = pending_record(age_hours=1, status='confirmed')
        record['signatures'][0]['status'] = 'confirmed'

        def rpc(method, _params):
            if method == 'getTransaction':
                return {'result': {'meta': {'fee': 5000}}}
            raise AssertionError(method)

        retained, archived = self.run_reconcile_rpc(record, rpc)
        self.assertEqual(retained, [])
        record = archived[0]['record']
        self.assertEqual(record['signatures'][0]['fee_lamports'], 5000)
        self.assertEqual(record['total_fee_lamports'], 5000)

    def test_fee_fetch_failure_does_not_block_reconcile(self):
        def rpc(method, _params):
            if method == 'getSignatureStatuses':
                return {'result': {'value': [{'confirmationStatus': 'confirmed', 'err': None}]}}
            if method == 'getTransaction':
                raise RuntimeError('rpc down')
            raise AssertionError(method)

        retained, archived = self.run_reconcile_rpc(pending_record(age_hours=1), rpc)
        self.assertEqual(retained, [])
        record = archived[0]['record']
        self.assertEqual(record['status'], 'confirmed')
        self.assertIsNone(record['signatures'][0].get('fee_lamports'))
        self.assertNotIn('total_fee_lamports', record)

    def test_already_confirmed_fee_fetch_failure_leaves_fee_unchanged(self):
        record = pending_record(age_hours=1, status='confirmed')
        record['signatures'][0]['status'] = 'confirmed'
        original_signature = dict(record['signatures'][0])

        def rpc(method, _params):
            if method == 'getTransaction':
                raise RuntimeError('rpc down')
            raise AssertionError(method)

        retained, archived = self.run_reconcile_rpc(record, rpc)
        self.assertEqual(retained, [])
        record = archived[0]['record']
        self.assertEqual(record['status'], 'confirmed')
        self.assertEqual(record['signatures'][0], original_signature)
        self.assertNotIn('total_fee_lamports', record)

    def test_existing_sol_delta_is_not_refilled(self):
        record = pending_record(age_hours=1, status='confirmed')
        record['sol_balance_before_lamports'] = 1000
        record['sol_balance_after_lamports'] = 880
        record['sol_delta_lamports'] = -120

        with mock.patch.object(ex, 'wallet_sol_balance_lamports', return_value=500) as balance:
            ex.fill_sol_delta_lamports(record)

        balance.assert_not_called()
        self.assertEqual(record['sol_balance_after_lamports'], 880)
        self.assertEqual(record['sol_delta_lamports'], -120)

    def test_record_result_logs_confirmed_fee(self):
        with tempfile.TemporaryDirectory() as td:
            old = ex.ROOT
            ex.ROOT = Path(td)
            (ex.ROOT / 'state').mkdir(); (ex.ROOT / 'logs').mkdir()
            (ex.ROOT / 'state/pending_transactions.json').write_text(json.dumps([{
                'idempotency_key': 'k1',
                'signatures': [{'index': 0, 'signature': 'sig1', 'status': 'confirmed'}],
            }]))
            try:
                with mock.patch.object(ex, 'rpc_call', return_value={'result': {'meta': {'fee': 5000}}}):
                    ex.record_result(
                        'close',
                        {'submitted': True, 'confirmed': True, 'signatures': ['sig1'], 'signatureStatuses': ['confirmed']},
                        {'intentId': 'k1'},
                    )
                event = json.loads((ex.ROOT / 'logs/executions.jsonl').read_text().splitlines()[0])
                self.assertEqual(event['fee_lamports'], 5000)
                self.assertNotIn('sol_price_used', event)
                self.assertNotIn('fee_usd', event)
            finally:
                ex.ROOT = old

    def test_record_result_logs_single_confirmed_signature_fee(self):
        with tempfile.TemporaryDirectory() as td:
            old = ex.ROOT
            ex.ROOT = Path(td)
            (ex.ROOT / 'state').mkdir(); (ex.ROOT / 'logs').mkdir()
            (ex.ROOT / 'state/pending_transactions.json').write_text(json.dumps([{
                'idempotency_key': 'k1',
                'signatures': [{'index': 0, 'signature': 'sig1', 'status': 'confirmed'}],
            }]))
            try:
                with mock.patch.object(ex, 'rpc_call', return_value={'result': {'meta': {'fee': 5000}}}):
                    ex.record_result(
                        'swap',
                        {'submitted': True, 'confirmed': True, 'signature': 'sig1', 'status': 'confirmed'},
                        {'intentId': 'k1'},
                    )
                event = json.loads((ex.ROOT / 'logs/executions.jsonl').read_text().splitlines()[0])
                self.assertEqual(event['fee_lamports'], 5000)
            finally:
                ex.ROOT = old

    def test_record_result_persists_summed_confirmed_fees(self):
        with tempfile.TemporaryDirectory() as td:
            old = ex.ROOT
            ex.ROOT = Path(td)
            (ex.ROOT / 'state').mkdir(); (ex.ROOT / 'logs').mkdir()
            (ex.ROOT / 'state/pending_transactions.json').write_text(json.dumps([{
                'idempotency_key': 'k1',
                'action': 'close',
                'status': 'confirmed',
                'signatures': [
                    {'index': 0, 'signature': 'sig1', 'status': 'confirmed'},
                    {'index': 1, 'signature': 'sig2', 'status': 'confirmed'},
                ],
            }]))

            def rpc(method, params):
                if method == 'getTransaction':
                    return {'result': {'meta': {'fee': 5000 if params[0] == 'sig1' else 7000}}}
                raise AssertionError(method)

            try:
                with mock.patch.object(ex, 'rpc_call', side_effect=rpc):
                    ex.record_result(
                        'close',
                        {'submitted': True, 'confirmed': True, 'signatures': ['sig1', 'sig2'], 'signatureStatuses': ['confirmed', 'confirmed']},
                        {'intentId': 'k1'},
                    )
                event = json.loads((ex.ROOT / 'logs/executions.jsonl').read_text().splitlines()[0])
                rows = json.loads((ex.ROOT / 'state/pending_transactions.json').read_text())
                self.assertEqual(event['total_fee_lamports'], 12000)
                self.assertEqual(rows[0]['total_fee_lamports'], 12000)
                self.assertEqual(rows[0]['signatures'][0]['fee_lamports'], 5000)
                self.assertEqual(rows[0]['signatures'][1]['fee_lamports'], 7000)
            finally:
                ex.ROOT = old

    def test_record_result_fee_fetch_failure_leaves_fee_absent(self):
        with tempfile.TemporaryDirectory() as td:
            old = ex.ROOT
            ex.ROOT = Path(td)
            (ex.ROOT / 'state').mkdir(); (ex.ROOT / 'logs').mkdir()
            (ex.ROOT / 'state/pending_transactions.json').write_text(json.dumps([{
                'idempotency_key': 'k1',
                'action': 'close',
                'status': 'confirmed',
                'signatures': [{'index': 0, 'signature': 'sig1', 'status': 'confirmed'}],
            }]))
            try:
                with mock.patch.object(ex, 'rpc_call', side_effect=RuntimeError('rpc down')):
                    ex.record_result(
                        'close',
                        {'submitted': True, 'confirmed': True, 'signatures': ['sig1'], 'signatureStatuses': ['confirmed']},
                        {'intentId': 'k1'},
                    )
                event = json.loads((ex.ROOT / 'logs/executions.jsonl').read_text().splitlines()[0])
                rows = json.loads((ex.ROOT / 'state/pending_transactions.json').read_text())
                self.assertIsNone(event['fee_lamports'])
                self.assertNotIn('total_fee_lamports', event)
                self.assertNotIn('fee_lamports', rows[0]['signatures'][0])
                self.assertNotIn('total_fee_lamports', rows[0])
            finally:
                ex.ROOT = old

    def test_execute_with_intent_records_sol_delta(self):
        with tempfile.TemporaryDirectory() as td:
            old = ex.ROOT
            old_pub = os.environ.get('SOLANA_PUBLIC_KEY')
            os.environ['SOLANA_PUBLIC_KEY'] = 'PUB'
            ex.ROOT = Path(td)
            (ex.ROOT / 'state').mkdir(); (ex.ROOT / 'logs').mkdir()
            ex.save_pending([{
                'idempotency_key': 'k1',
                'action': 'close',
                'status': 'intent_prepared',
                'transaction_count': None,
                'signatures': [],
            }])

            def helper(_mode, _payload):
                rows = ex.pending()
                rows[0].update({
                    'status': 'confirmed',
                    'transaction_count': 1,
                    'signatures': [{'index': 0, 'signature': 'sig1', 'status': 'confirmed'}],
                })
                ex.save_pending(rows)
                return {'ok': True, 'submitted': True, 'confirmed': True, 'signatures': ['sig1'], 'signatureStatuses': ['confirmed']}

            balances = iter([1000, 880])

            def rpc(method, _params):
                if method == 'getBalance':
                    return {'result': {'value': next(balances)}}
                if method == 'getTransaction':
                    return {'result': {'meta': {'fee': 5000}}}
                raise AssertionError(method)

            try:
                with mock.patch.object(ex, 'run_helper', side_effect=helper), mock.patch.object(ex, 'rpc_call', side_effect=rpc):
                    ex.execute_with_intent('dlmm', 'close', {'intentId': 'k1', 'submit': True}, 'k1')
                events = [json.loads(line) for line in (ex.ROOT / 'logs/executions.jsonl').read_text().splitlines()]
                self.assertEqual(events[0]['sol_delta_lamports'], -120)
                self.assertEqual(events[1]['action'], 'close')
                self.assertEqual(events[1]['record']['sol_delta_lamports'], -120)
            finally:
                ex.ROOT = old
                if old_pub is None:
                    os.environ.pop('SOLANA_PUBLIC_KEY', None)
                else:
                    os.environ['SOLANA_PUBLIC_KEY'] = old_pub


class ManualReviewWakeTests(unittest.TestCase):
    def packet(self):
        return {'ts_ms': 1, 'sources': {'binance': {'ok': True}},
                'derived': {'market': {'price_returns_bps': {'5m': 0, '15m': 0}, 'volume_growth_ratio': 0, 'volume_usd_5m': 0},
                            'price_source_disagreement_bps': 1,
                            'positions': [{'position': 'P1', 'pool': 'POOL', 'in_range': True, 'edge_pct': 50}],
                            'pools': [], 'fee_generation': {}}}

    def eval_with_pending(self, pending_rows):
        with tempfile.TemporaryDirectory() as td:
            old = mw.ROOT
            mw.ROOT = Path(td)
            (mw.ROOT / 'state').mkdir()
            (mw.ROOT / 'state/pending_transactions.json').write_text(json.dumps(pending_rows))
            try:
                pol = {'schema_version': 1, 'cooldown_seconds': 0,
                       'enabled_conditions': ['active_portfolio_review', 'pending_transaction'],
                       'active_portfolio_review_wakes': True, 'pending_tx_wakes': True,
                       'active_portfolio_review_interval_seconds': 0}
                return mw.evaluate(self.packet(), pol, {'max_data_age_seconds': 180, 'max_source_price_disagreement_bps': 75}, apply_cd=False)
            finally:
                mw.ROOT = old

    def test_manual_review_pending_does_not_block_portfolio_review(self):
        ev = self.eval_with_pending([{'status': 'unknown', 'manual_review_required': True, 'idempotency_key': 'k'}])
        codes = {r['code'] for r in ev['reasons']}
        self.assertIn('active_portfolio_review', codes, 'manual-review pending must not freeze reviews')
        self.assertIn('pending_transaction', codes, 'agent must still be told about the pending')

    def test_inflight_pending_still_blocks_reviews(self):
        ev = self.eval_with_pending([{'status': 'submitted', 'manual_review_required': False, 'idempotency_key': 'k'}])
        codes = {r['code'] for r in ev['reasons']}
        self.assertNotIn('active_portfolio_review', codes, 'true in-flight pending should still defer reviews')
        self.assertIn('pending_transaction', codes)


if __name__ == '__main__':
    unittest.main()

import unittest
from unittest import mock

from domain import mono

DAY = 86400


def fake_statement(responses):
    calls = []

    def statement(account, from_ts, to_ts):
        calls.append((from_ts, to_ts))
        return responses(from_ts, to_ts)

    return statement, calls


def one_item(from_ts, to_ts):
    return {"data": [{"id": str(to_ts), "time": to_ts, "amount": -100}]}


class StatementWindowsTest(unittest.TestCase):
    def test_covers_period_backwards_with_windows_within_limit(self):
        statement, calls = fake_statement(one_item)
        with mock.patch.object(mono, "statement", statement):
            resp = mono.statement_windows("acc", 1_000_000, 1_000_000 + 92 * DAY)

        self.assertEqual(resp["windows"], 3)
        self.assertEqual(len(resp["data"]), 3)
        self.assertNotIn("stopped_by", resp)
        self.assertEqual(calls[0][1], 1_000_000 + 92 * DAY)
        self.assertEqual(calls[-1][0], 1_000_000)
        for (start, end), (_, older_end) in zip(calls, calls[1:]):
            self.assertEqual(start, older_end)
        for start, end in calls:
            self.assertLessEqual(end - start, mono.MAX_WINDOW_SEC)

    def test_rate_limit_mid_way_returns_what_was_collected(self):
        limited = mono.fail("rate_limited", "Too many requests", http_status=429)
        statement, calls = fake_statement(
            lambda f, t: one_item(f, t) if len(calls) == 1 else limited)
        with mock.patch.object(mono, "statement", statement):
            resp = mono.statement_windows("acc", 1_000_000, 1_000_000 + 92 * DAY)

        self.assertEqual(resp["windows"], 1)
        self.assertEqual(len(resp["data"]), 1)
        self.assertEqual(resp["stopped_by"]["error"], "rate_limited")
        self.assertEqual(resp["covered_from"], calls[0][0])
        self.assertEqual(len(calls), 2)

    def test_error_on_first_window_is_returned_as_is(self):
        limited = mono.fail("rate_limited", "Too many requests", http_status=429)
        statement, _ = fake_statement(lambda f, t: limited)
        with mock.patch.object(mono, "statement", statement):
            resp = mono.statement_windows("acc", 1_000_000, 1_000_000 + 92 * DAY)

        self.assertEqual(resp, limited)

    def test_transaction_on_window_border_is_counted_once(self):
        statement, _ = fake_statement(
            lambda f, t: {"data": [{"id": "border", "time": f, "amount": -100}]})
        with mock.patch.object(mono, "statement", statement):
            resp = mono.statement_windows("acc", 1_000_000, 1_000_000 + 40 * DAY)

        self.assertEqual(resp["windows"], 2)
        self.assertEqual(len(resp["data"]), 1)


if __name__ == "__main__":
    unittest.main()

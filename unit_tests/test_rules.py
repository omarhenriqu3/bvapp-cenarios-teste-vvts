"""Testes unitários das regras do backend, sem Django ou WebDriver."""
import unittest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from bvapp.rules import (
    MANAGER, OPERATOR, TECHNICIAN, TREASURER, CollectionPolicy,
    may_delete_invoice, may_write_invoice, measurement_timestamp, next_cycle, parse_period, validate_nonnegative,
)

CYCLE = datetime(2026, 3, 1, 13, tzinfo=timezone.utc)


class InvoiceRulesTest(unittest.TestCase):
    def test_parse_period_uses_first_day(self):
        self.assertEqual(parse_period("2026-03"), date(2026, 3, 1))

    def test_parse_period_rejects_invalid_formats_and_months(self):
        for value in ("03/2026", "2026-3", "2026-00", "2026-13", "0000-03", ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_period(value)

    def test_validate_zero_and_positive_amounts(self):
        for amount in (Decimal("0"), Decimal("42.75")):
            with self.subTest(amount=amount):
                self.assertEqual(validate_nonnegative(amount), amount)

    def test_reject_negative_and_nonfinite_amounts(self):
        for amount in (Decimal("-0.01"), Decimal("NaN"), Decimal("Infinity")):
            with self.subTest(amount=amount), self.assertRaises(ValueError):
                validate_nonnegative(amount)

    def test_only_treasurer_can_write_an_invoice(self):
        self.assertTrue(may_write_invoice({TREASURER}))
        for groups in ({MANAGER}, {OPERATOR}, {TECHNICIAN}, set()):
            with self.subTest(groups=groups):
                self.assertFalse(may_write_invoice(groups))

    def test_only_manager_can_delete_an_invoice(self):
        self.assertTrue(may_delete_invoice({MANAGER}))
        for groups in ({TREASURER}, {OPERATOR}, {TECHNICIAN}, set()):
            with self.subTest(groups=groups):
                self.assertFalse(may_delete_invoice(groups))


class CollectionRulesTest(unittest.TestCase):
    def test_measurement_timestamp_uses_fixed_offset_and_whole_second(self):
        utc_time = datetime(2026, 3, 1, 1, 2, 3, 456789, tzinfo=timezone.utc)
        self.assertEqual(measurement_timestamp(utc_time), "2026-02-28T22:02:03-03:00")

    def test_next_cycle_is_fifteen_minutes_after_reference(self):
        self.assertEqual(next_cycle(CYCLE, CYCLE), CYCLE + timedelta(minutes=15))

    def test_late_polling_keeps_the_original_cycle_alignment(self):
        self.assertEqual(next_cycle(CYCLE, CYCLE + timedelta(minutes=17)),
                         CYCLE + timedelta(minutes=30))

    def test_retry_uses_configured_delay(self):
        policy = CollectionPolicy(timeout=2, retry_interval=90, retries=2)
        self.assertEqual(policy.retry_at(CYCLE, CYCLE, 0), CYCLE + timedelta(seconds=90))

    def test_retry_limit_and_overlap(self):
        policy = CollectionPolicy(timeout=2, retry_interval=60, retries=2)
        self.assertIsNone(policy.retry_at(CYCLE, CYCLE, 2))
        self.assertIsNone(policy.retry_at(CYCLE, CYCLE + timedelta(minutes=14), 0))

    def test_invalid_policy_is_rejected(self):
        for args in ((0, 60, 2), (2, 0, 2), (2, 60, -1)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                CollectionPolicy(*args)

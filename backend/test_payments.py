import unittest

from backend.payments_flow import PaymentRuleError, approve, new_instruction, reject, screen


def _row(**overrides):
    row = new_instruction("Northwind Supplies", "USD", "250.50", "Demonstration USD account", created_by=1)
    row.update(overrides)
    return row


class PaymentInstructionTests(unittest.TestCase):
    def test_happy_path_reaches_sent_only_after_two_approvals_and_a_person(self):
        row = _row()
        approve(row, actor_id=2)
        approve(row, actor_id=3)
        self.assertEqual(row["status"], "awaiting_screening")
        screen(row, actor_id=2, decision="release")
        self.assertEqual(row["status"], "sent")
        self.assertFalse(row["flagged"])

    def test_same_person_cannot_approve_twice(self):
        row = _row()
        approve(row, actor_id=2)
        with self.assertRaises(PaymentRuleError):
            approve(row, actor_id=2)
        self.assertEqual(row["status"], "awaiting_second")

    def test_submitter_cannot_approve(self):
        row = _row()
        with self.assertRaises(PaymentRuleError):
            approve(row, actor_id=1)

    def test_rejection_stops_the_instruction(self):
        row = _row()
        reject(row, actor_id=2)
        self.assertEqual(row["status"], "rejected")
        with self.assertRaises(PaymentRuleError):
            approve(row, actor_id=3)

    def test_flagged_name_cannot_be_sent_without_a_person(self):
        row = new_instruction("Sample Sanction", "EUR", "10", "Demonstration EUR account", created_by=1)
        self.assertTrue(row["flagged"])
        self.assertEqual(row["status"], "submitted")
        approve(row, actor_id=2)
        approve(row, actor_id=3)
        with self.assertRaises(PaymentRuleError):
            screen(row, actor_id=1, decision="release")
        self.assertEqual(row["status"], "awaiting_screening")
        screen(row, actor_id=4, decision="hold")
        self.assertEqual(row["status"], "returned")

    def test_one_approval_cannot_send(self):
        row = _row()
        approve(row, actor_id=2)
        with self.assertRaises(PaymentRuleError):
            screen(row, actor_id=3, decision="release")
        self.assertEqual(row["status"], "awaiting_second")


if __name__ == "__main__":
    unittest.main()

"""Rules for a demonstration payment instruction.

Nothing in this module sends money. A flagged name stays waiting until a
person chooses release or hold. The software never clears a payment alone.
"""

from decimal import Decimal, InvalidOperation

CURRENCIES = {"USD", "EUR", "GBP"}
WATCHLIST = {"sample sanction", "hold list"}


class PaymentRuleError(ValueError):
    pass


def name_is_flagged(name: str) -> bool:
    return " ".join(name.lower().split()) in WATCHLIST


def parse_amount(raw: str) -> str:
    try:
        amount = Decimal(str(raw).strip())
    except (InvalidOperation, ValueError) as error:
        raise PaymentRuleError("Enter an amount with up to two decimal places.") from error
    if amount != amount.quantize(Decimal("0.01")) or amount <= 0 or amount > Decimal("1000000"):
        raise PaymentRuleError("Amount must be greater than zero and at most 1,000,000.00.")
    return f"{amount:.2f}"


def new_instruction(beneficiary: str, currency: str, amount: str, source_label: str, created_by: int) -> dict:
    beneficiary = " ".join(beneficiary.split())
    source_label = " ".join(source_label.split())
    currency = currency.strip().upper()
    if len(beneficiary) < 2:
        raise PaymentRuleError("Enter the name of the person or company being paid.")
    if currency not in CURRENCIES:
        raise PaymentRuleError("Currency must be USD, EUR, or GBP.")
    if len(source_label) < 3:
        raise PaymentRuleError("Name the demonstration account the money would come from.")
    return {
        "beneficiary_name": beneficiary,
        "currency": currency,
        "amount": parse_amount(amount),
        "source_label": source_label,
        "status": "submitted",
        "flagged": name_is_flagged(beneficiary),
        "created_by": created_by,
        "first_approver_id": None,
        "second_approver_id": None,
        "screening_decision": None,
        "screening_by": None,
    }


def approve(row: dict, actor_id: int) -> dict:
    if row["status"] == "submitted":
        if actor_id == row["created_by"]:
            raise PaymentRuleError("The person who submitted the instruction cannot approve it.")
        row["status"] = "awaiting_second"
        row["first_approver_id"] = actor_id
        return row
    if row["status"] == "awaiting_second":
        if actor_id in {row["created_by"], row["first_approver_id"]}:
            raise PaymentRuleError("A second, different person must approve it.")
        row["status"] = "awaiting_screening"
        row["second_approver_id"] = actor_id
        return row
    raise PaymentRuleError("This instruction is not waiting for approval.")


def reject(row: dict, actor_id: int) -> dict:
    if row["status"] not in {"submitted", "awaiting_second"}:
        raise PaymentRuleError("This instruction can no longer be rejected.")
    if actor_id == row["created_by"]:
        raise PaymentRuleError("The person who submitted the instruction cannot reject it.")
    row["status"] = "rejected"
    return row


def screen(row: dict, actor_id: int, decision: str) -> dict:
    if row["status"] != "awaiting_screening":
        raise PaymentRuleError("Screening starts only after two different people have approved.")
    if actor_id == row["created_by"]:
        raise PaymentRuleError("The customer cannot clear the screening step.")
    if decision == "hold":
        row["status"] = "returned"
    elif decision == "release":
        row["status"] = "sent"
    else:
        raise PaymentRuleError("Choose release or hold.")
    row["screening_decision"] = decision
    row["screening_by"] = actor_id
    return row

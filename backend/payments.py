"""HTTP routes for demonstration payment instructions."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend import models
from backend.payments_flow import PaymentRuleError, approve, new_instruction, reject, screen
from backend.portal import _application_for_org, _audit, _membership
from backend.security import get_current_user, get_db, get_employee

router = APIRouter()


class InstructionBody(BaseModel):
    beneficiary_name: str = Field(min_length=2, max_length=200)
    currency: str = Field(min_length=3, max_length=3)
    amount: str = Field(min_length=1, max_length=20)
    source_label: str = Field(min_length=3, max_length=120)


class DecisionBody(BaseModel):
    decision: str


def _row_dict(item: models.PaymentInstruction) -> dict:
    return {
        "beneficiary_name": item.beneficiary_name,
        "currency": item.currency,
        "amount": item.amount,
        "source_label": item.source_label,
        "status": item.status,
        "flagged": item.flagged,
        "created_by": item.created_by,
        "first_approver_id": item.first_approver_id,
        "second_approver_id": item.second_approver_id,
        "screening_decision": item.screening_decision,
        "screening_by": item.screening_by,
    }


def _public(item: models.PaymentInstruction) -> dict:
    payload = _row_dict(item)
    payload["id"] = item.id
    payload["reference"] = item.reference
    payload["notice"] = "Demonstration data. This instruction does not move money."
    return payload


def _apply(item: models.PaymentInstruction, updated: dict) -> None:
    item.status = updated["status"]
    item.first_approver_id = updated["first_approver_id"]
    item.second_approver_id = updated["second_approver_id"]
    item.screening_decision = updated["screening_decision"]
    item.screening_by = updated["screening_by"]


def _get(db: Session, instruction_id: int) -> models.PaymentInstruction:
    item = db.query(models.PaymentInstruction).filter(models.PaymentInstruction.id == instruction_id).one_or_none()
    if item is None:
        raise HTTPException(status_code=404, detail="Payment instruction not found.")
    return item


@router.get("/customer/payments")
def list_own_payments(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.portal_role != "customer":
        raise HTTPException(status_code=403, detail="Customer access is required.")
    membership = _membership(db, user)
    rows = (
        db.query(models.PaymentInstruction)
        .filter(models.PaymentInstruction.organisation_id == membership.organisation_id)
        .order_by(models.PaymentInstruction.id.desc())
        .all()
    )
    return [_public(row) for row in rows]


@router.post("/customer/payments")
def create_payment(
    body: InstructionBody,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.portal_role != "customer":
        raise HTTPException(status_code=403, detail="Customer access is required.")
    membership = _membership(db, user)
    application = _application_for_org(db, membership.organisation_id)
    try:
        draft = new_instruction(body.beneficiary_name, body.currency, body.amount, body.source_label, user.id)
    except PaymentRuleError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    item = models.PaymentInstruction(
        organisation_id=membership.organisation_id,
        application_id=application.id,
        reference="PENDING",
        **draft,
    )
    db.add(item)
    db.flush()
    item.reference = f"PAY-{item.id:04d}"
    _audit(db, user.id, application.id, "payment_submitted", item.reference)
    db.commit()
    db.refresh(item)
    return _public(item)


@router.get("/employee/payments")
def list_payments(user: models.User = Depends(get_employee), db: Session = Depends(get_db)):
    rows = db.query(models.PaymentInstruction).order_by(models.PaymentInstruction.id.desc()).all()
    return [_public(row) for row in rows]


def _act(instruction_id: int, user: models.User, db: Session, action: str, decision: str | None = None):
    item = _get(db, instruction_id)
    current = _row_dict(item)
    try:
        if action == "approve":
            updated = approve(current, user.id)
            event = "payment_approved"
        elif action == "reject":
            updated = reject(current, user.id)
            event = "payment_rejected"
        else:
            updated = screen(current, user.id, decision or "")
            event = "payment_screened"
    except PaymentRuleError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    _apply(item, updated)
    _audit(db, user.id, item.application_id, event, f"{item.reference} {item.status}")
    db.commit()
    db.refresh(item)
    return _public(item)


@router.post("/employee/payments/{instruction_id}/approve")
def approve_payment(instruction_id: int, user: models.User = Depends(get_employee), db: Session = Depends(get_db)):
    return _act(instruction_id, user, db, "approve")


@router.post("/employee/payments/{instruction_id}/reject")
def reject_payment(instruction_id: int, user: models.User = Depends(get_employee), db: Session = Depends(get_db)):
    return _act(instruction_id, user, db, "reject")


@router.post("/employee/payments/{instruction_id}/screen")
def screen_payment(
    instruction_id: int,
    body: DecisionBody,
    user: models.User = Depends(get_employee),
    db: Session = Depends(get_db),
):
    return _act(instruction_id, user, db, "screen", body.decision)

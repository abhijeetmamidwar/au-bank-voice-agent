"""The hand-off record: what a human team sees when the call is transferred.

Built from the gate's own records, not from the model's words. Warnings come first. The model's summary is
included only under a label that says it is unverified. It says how the caller was verified and what that covers,
so the caller is not asked to tell their story twice, and it never repeats the story for them: anything sensitive
is checked again by the human team.
"""

from __future__ import annotations

from .session import Session
from .store import iso

TEAM_LABEL = {
    "cards": "Cards", "accounts": "Accounts", "deposits": "Deposits", "loans": "Loans",
    "investments_insurance": "Investments and insurance", "complaints": "Complaints", "fraud": "Fraud",
}


def build(s: Session, team: str, reason: str, otp_failures: int, now) -> dict:
    warnings: list[str] = []
    if s.fraud_reason:
        warnings.append(f"Fraud sign on this call: {s.fraud_reason.replace('_', ' ')}.")
    if otp_failures:
        warnings.append(f"{otp_failures} wrong or expired verification code attempt(s) on this call.")
    if s.bank_status_unknown:
        warnings.append("BLOCK OR CHANGE STATUS UNKNOWN: the bank did not answer, so it is not known whether the change was made.")
    if s.invalid_handles:
        warnings.append(f"The caller or the model named {s.invalid_handles} account(s) or card(s) that are not this customer's.")
    if s.guard_drops:
        warnings.append(f"{s.guard_drops} spoken sentence(s) were stopped by the speech guard.")

    if s.auth_level >= 3:
        verification = {"level": "card actions",
                        "how": "A one-time code sent to the mobile number registered with the bank was entered correctly on this call; the caller ID matched.",
                        "covers": "Reading account details, and blocking a card or changing its online, shop or ATM use on this call.",
                        "does_not_cover": "Anything else. Your own bank checks still apply to this request."}
    elif s.auth_level == 2:
        verification = {"level": "account details",
                        "how": "A one-time code sent to the mobile number registered with the bank was entered correctly on this call; the caller ID matched.",
                        "covers": "Reading account details on this call.",
                        "does_not_cover": "Any change. Your own bank checks still apply to this request."}
    else:
        verification = {"level": "none", "how": "The caller was not verified.", "covers": "Nothing. No account detail was shared.",
                        "does_not_cover": "Everything. Verify the caller yourself."}
    return {
        "team": team, "team_label": TEAM_LABEL.get(team, team), "created_at": iso(now), "call_id": s.call_id,
        "language": s.lang, "caller_number_last4": s.caller_last4,
        "customer": ({"cif": s.cif, "first_name": s.first_name} if s.auth_level else None),
        "warnings": warnings,
        "verification": verification,
        "what_the_caller_asked": s.caller_turns[-6:],
        "gate_decisions": s.decisions[-12:],
        "ai_summary": {"text": reason, "label": "AI summary of what the caller said, not verified"},
    }

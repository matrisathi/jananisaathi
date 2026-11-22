"""Who may do what: the single role-capability table (F004, T005).

Every role-dependent check in the API asks `has_capability`; nothing else
compares role names. The table below reproduces the rules in force before it
existed (only DOCTOR records clinical decisions; every facility member does
the rest), so introducing it changed no behaviour.

The doctor's M008 answers (ANM as its own role, what an ASHA may do and see)
and the tech lead's D04 review change this table, not the routers.

Capabilities are checked against the caller's role *at the record's
facility*, live on every request. A capability never grants access to a
facility the caller is not a member of: facility membership is checked first,
separately (deps.require_facility_membership).
"""

import enum
from collections.abc import Iterable, Mapping


class Capability(str, enum.Enum):
    # --- clinical decisions (recorded by a person, never computed) ---
    CONFIRM_DATING = "CONFIRM_DATING"  # confirm or correct pregnancy dating (F005)
    PUBLISH_CARE_PLAN = "PUBLISH_CARE_PLAN"  # publish, replace or cancel a care plan (F005)
    REVIEW_REPORT = "REVIEW_REPORT"  # mark a received report reviewed (F009)
    REVIEW_PRESCRIPTION = "REVIEW_PRESCRIPTION"  # transcribe or flag an instruction (F010)
    RECORD_CLINICAL_FINDING = "RECORD_CLINICAL_FINDING"  # clinician-entered finding (F012)
    CREATE_REFERRAL = "CREATE_REFERRAL"  # destination and urgency (F011)
    CHOOSE_REFERRAL_SITE = "CHOOSE_REFERRAL_SITE"  # referral site on the birth plan (F013)
    SET_RISK_STATUS = "SET_RISK_STATUS"  # a doctor's recorded risk status; never computed (registration)
    # --- clinical care (doctor, nurse, ANM; decided 15 Nov 2026) ---
    RECORD_INITIAL_ASSESSMENT = "RECORD_INITIAL_ASSESSMENT"  # vitals, exam, tests, lifestyle at registration
    VIEW_SENSITIVE_RESULTS = "VIEW_SENSITIVE_RESULTS"  # HIV, syphilis, hepatitis B results; lifestyle
    # --- everyday work ---
    REGISTER_MOTHER = "REGISTER_MOTHER"  # register a person, open an episode (F002)
    VIEW_REPORTED_HISTORY = "VIEW_REPORTED_HISTORY"  # reported history and allergies (M008 Q12)
    MANAGE_CAREGIVER_GRANTS = "MANAGE_CAREGIVER_GRANTS"  # record and revoke family access (F015)
    HAND_OVER_WORK = "HAND_OVER_WORK"  # move an unavailable person's open work (F008, F038)
    # --- messaging (SG3) ---
    SEND_MESSAGES = "SEND_MESSAGES"  # queue reminders, reply to linked inbox items (F017, F018)
    MANAGE_CONTACT_PREFERENCES = "MANAGE_CONTACT_PREFERENCES"  # consent, opt-out, language, hours (F016, F020)
    # The unlinked queue shows messages from numbers nobody has confirmed yet,
    # so only coordinators see it and link items after an identity check (M018).
    TRIAGE_UNLINKED_INBOX = "TRIAGE_UNLINKED_INBOX"
    # --- SG4 birth and early postpartum ---
    RECORD_DISCHARGE = "RECORD_DISCHARGE"  # a clinician's discharge decision per subject (F023)
    CONFIRM_OUTCOME = "CONFIRM_OUTCOME"  # confirm a reported loss and its source (F026)
    RECORD_READMISSION = "RECORD_READMISSION"  # clinician-supplied readmission/special care (F028)
    LIFT_MESSAGE_PAUSE = "LIFT_MESSAGE_PAUSE"  # resume messages after a loss pause (F026)
    RECORD_FAMILY_PLANNING_NOTE = "RECORD_FAMILY_PLANNING_NOTE"  # record and read FP notes (W4-B3)
    RECORD_BIRTH = "RECORD_BIRTH"  # birth event, outcomes, children (F021, F022)
    REQUEST_TRANSFER = "REQUEST_TRANSFER"  # start, cancel, accept or decline a handover (F027)
    VIEW_PRIVATE_CONCERNS = "VIEW_PRIVATE_CONCERNS"  # private concerns not owned by the caller (F025)
    REPORT_LOSS = "REPORT_LOSS"  # report a loss: pauses messages at once (F026)
    MANAGE_FOLLOW_UP = "MANAGE_FOLLOW_UP"  # postnatal/newborn contacts (F024)
    RECORD_CONCERN = "RECORD_CONCERN"  # record a private concern and route it (F025)
    # --- SG5 part 1 child care, offline drafts, content ---
    APPROVE_CHILD_PLAN = "APPROVE_CHILD_PLAN"  # clinician-approved, versioned child plan (W5-A2)
    VERIFY_VACCINE_DOSE = "VERIFY_VACCINE_DOSE"  # verify a dose's evidence (F029)
    VERIFY_GUARDIAN = "VERIFY_GUARDIAN"  # verify, change or revoke guardian authority (F032)
    APPROVE_CONTENT = "APPROVE_CONTENT"  # clinical approval and publishing (F034)
    EDIT_CONTENT = "EDIT_CONTENT"  # prepare content versions (F034)
    WITHDRAW_CONTENT = "WITHDRAW_CONTENT"  # withdraw a published version (F034)
    RECORD_CHILD_CARE = "RECORD_CHILD_CARE"  # reported doses, raw measurements, milestones (F029-F031)
    RESOLVE_SYNC_CONFLICT = "RESOLVE_SYNC_CONFLICT"  # decide on an offline draft that conflicted (T016)


CLINICAL: frozenset[Capability] = frozenset(
    {
        Capability.CONFIRM_DATING,
        Capability.PUBLISH_CARE_PLAN,
        Capability.REVIEW_REPORT,
        Capability.REVIEW_PRESCRIPTION,
        Capability.RECORD_CLINICAL_FINDING,
        Capability.CREATE_REFERRAL,
        Capability.CHOOSE_REFERRAL_SITE,
        Capability.SET_RISK_STATUS,
        # SG4/SG5 (decided 2026-11-21 for the at-risk build; doctor review M031)
        Capability.RECORD_DISCHARGE,
        Capability.CONFIRM_OUTCOME,
        Capability.RECORD_READMISSION,
        Capability.LIFT_MESSAGE_PAUSE,
        Capability.APPROVE_CHILD_PLAN,
        Capability.APPROVE_CONTENT,
    }
)
CLINICAL_CARE: frozenset[Capability] = frozenset(
    {
        Capability.RECORD_INITIAL_ASSESSMENT,
        Capability.VIEW_SENSITIVE_RESULTS,
        Capability.RECORD_FAMILY_PLANNING_NOTE,
        Capability.VERIFY_VACCINE_DOSE,
    }
)
COORDINATION: frozenset[Capability] = frozenset({Capability.TRIAGE_UNLINKED_INBOX})
# Facility work that an ASHA does not do on her own: births, handovers,
# reading private concerns routed to someone else, guardian verification.
FACILITY_CARE: frozenset[Capability] = frozenset(
    {
        Capability.RECORD_BIRTH,
        Capability.REQUEST_TRANSFER,
        Capability.VIEW_PRIVATE_CONCERNS,
        Capability.VERIFY_GUARDIAN,
        Capability.RESOLVE_SYNC_CONFLICT,
    }
)
# Content editors (F034): prepare and withdraw; only clinicians approve.
CONTENT_EDITING: frozenset[Capability] = frozenset({Capability.EDIT_CONTENT, Capability.WITHDRAW_CONTENT})
EVERYDAY: frozenset[Capability] = (
    frozenset(Capability) - CLINICAL - COORDINATION - CLINICAL_CARE - FACILITY_CARE - CONTENT_EDITING
)

# Role -> capabilities. ANM starts identical to NURSE until the doctor answers
# M008 question 9; ASHA keeps every everyday capability until questions 11-12.
ROLE_CAPABILITIES: Mapping[str, frozenset[Capability]] = {
    "DOCTOR": CLINICAL | CLINICAL_CARE | FACILITY_CARE | CONTENT_EDITING | EVERYDAY,
    "NURSE": CLINICAL_CARE | FACILITY_CARE | EVERYDAY,
    "ANM": CLINICAL_CARE | FACILITY_CARE | EVERYDAY,
    "COORDINATOR": EVERYDAY | COORDINATION | FACILITY_CARE | CONTENT_EDITING,
    "ASHA": EVERYDAY,
}

# Shown to the user when a capability is missing. Clinical ones keep the
# wording staff already see.
DENIED_MESSAGE: Mapping[Capability, str] = {
    **{c: "Only a clinician can do this." for c in CLINICAL},
    Capability.CHOOSE_REFERRAL_SITE: "Only a clinician can choose the referral site.",
    Capability.REGISTER_MOTHER: "Your role cannot register mothers or open pregnancy records.",
    Capability.VIEW_REPORTED_HISTORY: "Your role cannot see reported history.",
    Capability.MANAGE_CAREGIVER_GRANTS: "Your role cannot change family access.",
    Capability.HAND_OVER_WORK: "Your role cannot hand over other people's work.",
    Capability.SEND_MESSAGES: "Your role cannot send messages.",
    Capability.MANAGE_CONTACT_PREFERENCES: "Your role cannot change contact preferences.",
    Capability.TRIAGE_UNLINKED_INBOX: "Only a coordinator can see and link messages from unconfirmed numbers.",
    Capability.SET_RISK_STATUS: "Only a doctor can record the risk status.",
    Capability.RECORD_INITIAL_ASSESSMENT: "Only a doctor, nurse or ANM can record the clinical assessment.",
    Capability.VIEW_SENSITIVE_RESULTS: "Only a doctor, nurse or ANM can see these results.",
    Capability.RECORD_DISCHARGE: "Only a clinician can record a discharge decision.",
    Capability.CONFIRM_OUTCOME: "Only a clinician can confirm the outcome.",
    Capability.LIFT_MESSAGE_PAUSE: "Only a clinician can resume messages after a reported loss.",
    Capability.RECORD_FAMILY_PLANNING_NOTE: "Only a doctor, nurse or ANM can record or see family-planning notes.",
    Capability.VERIFY_VACCINE_DOSE: "Only a doctor, nurse or ANM can verify a dose.",
    Capability.RECORD_BIRTH: "Your role cannot record a birth.",
    Capability.REQUEST_TRANSFER: "Your role cannot hand over records to another facility.",
    Capability.VIEW_PRIVATE_CONCERNS: "Only the assigned person, a coordinator or a clinician can see private concerns.",
    Capability.VERIFY_GUARDIAN: "Your role cannot verify guardians.",
    Capability.EDIT_CONTENT: "Your role cannot prepare content.",
    Capability.WITHDRAW_CONTENT: "Your role cannot withdraw content.",
    Capability.APPROVE_CONTENT: "Only a clinician can approve and publish content.",
    Capability.APPROVE_CHILD_PLAN: "Only a clinician can approve the child's plan.",
    Capability.REPORT_LOSS: "Your role cannot report a loss.",
    Capability.MANAGE_FOLLOW_UP: "Your role cannot plan or record follow-up contacts.",
    Capability.RECORD_CONCERN: "Your role cannot record a private concern.",
    Capability.RECORD_CHILD_CARE: "Your role cannot record child care.",
    Capability.RESOLVE_SYNC_CONFLICT: "Only a coordinator or clinician can resolve a conflicting offline draft.",
}


def capabilities_of(roles: Iterable[str]) -> frozenset[Capability]:
    out: frozenset[Capability] = frozenset()
    for role in roles:
        out |= ROLE_CAPABILITIES.get(role, frozenset())
    return out


def has_capability(roles: Iterable[str], capability: Capability) -> bool:
    return capability in capabilities_of(roles)

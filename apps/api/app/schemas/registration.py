"""Structured maternal registration: request and response shapes.

Validation enforces only the registration rules: what is mandatory, what a
conditional answer requires, formats (Indian phone, PIN code) and typing
guards (a date in the future, a weight of 5000 kg). It never judges a
clinical value: the measurement ranges below only catch typing mistakes.
"""

import re
from datetime import date, datetime, timedelta
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.dating import DatingEvidence
from app.models.identity import AgePrecision
from app.models.records import ObservationSource
from app.models.registration import (
    AllergySeverity,
    AllergyType,
    Answer,
    ConditionKind,
    ConfirmationSource,
    DeliveryPlace,
    DeliveryType,
    ExamFinding,
    FamilyCondition,
    LabTestKind,
    LabTestStatus,
    ObstetricComplication,
    PregnancyOutcome,
    PregnancyStatus,
    PregnancyType,
    ReferralNeed,
    RegistrationSource,
    RiskStatus,
    TreatmentStatus,
)

LANGUAGES = ("kn", "hi", "en", "te", "ta", "ur", "other")
_INDIAN_MOBILE = re.compile(r"^[6-9]\d{9}$")


def _today() -> date:
    return date.today()


def _not_future(value: date | None, label: str) -> date | None:
    if value is not None and value > _today():
        raise ValueError(f"{label} cannot be in the future")
    return value


def normalise_phone(value: str | None) -> str | None:
    """'+91 98xxx xxxxx' -> '+9198xxxxxxxx'. Indian numbers must be 10-digit
    mobiles starting 6-9. Other country codes: 8-15 digits."""
    if value is None or not value.strip():
        return None
    raw = value.strip()
    digits = "".join(ch for ch in raw if ch.isdigit())
    if raw.startswith("+") and not raw.startswith("+91"):
        if not 8 <= len(digits) <= 15:
            raise ValueError("enter a valid phone number with its country code")
        return "+" + digits
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    elif digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    if not _INDIAN_MOBILE.match(digits):
        raise ValueError("enter a 10-digit Indian mobile number starting with 6, 7, 8 or 9")
    return "+91" + digits


class _Clean(BaseModel):
    @field_validator("*", mode="before")
    @classmethod
    def _strip(cls, v: Any) -> Any:
        if isinstance(v, str):
            v = v.strip()
            return v or None
        return v


# --- Step 1 --------------------------------------------------------------------


class IdentityIn(_Clean):
    full_name: str = Field(min_length=1, max_length=200)
    age_precision: AgePrecision
    date_of_birth: date | None = None
    birth_year: int | None = Field(default=None, ge=1940)
    reported_age_years: int | None = Field(default=None, ge=8, le=70)
    phone: str | None = None
    alternate_phone: str | None = None
    preferred_language: Literal["kn", "hi", "en", "te", "ta", "ur", "other"] | None = None
    preferred_language_other: str | None = Field(default=None, max_length=50)
    address_line: str | None = Field(default=None, max_length=300)
    state: str | None = Field(default=None, max_length=100)
    district: str | None = Field(default=None, max_length=100)
    block: str | None = Field(default=None, max_length=100)
    village: str | None = Field(default=None, max_length=150)
    pin_code: str | None = None
    emergency_contact_name: str | None = Field(default=None, max_length=200)
    emergency_contact_relationship: str | None = Field(default=None, max_length=100)
    emergency_contact_phone: str | None = None
    rch_mcts_id: str | None = Field(default=None, max_length=50)
    abha_id: str | None = Field(default=None, max_length=50)
    mcp_card: Answer | None = None
    hospital_registration_number: str | None = Field(default=None, max_length=50)

    @field_validator("phone", "alternate_phone", "emergency_contact_phone")
    @classmethod
    def _phone(cls, v: str | None) -> str | None:
        return normalise_phone(v)

    @field_validator("pin_code")
    @classmethod
    def _pin(cls, v: str | None) -> str | None:
        if v is not None and not re.fullmatch(r"[1-9]\d{5}", v):
            raise ValueError("PIN code must be 6 digits")
        return v

    @field_validator("date_of_birth")
    @classmethod
    def _dob(cls, v: date | None) -> date | None:
        return _not_future(v, "date of birth")

    @model_validator(mode="after")
    def _age(self) -> "IdentityIn":
        expected = {
            AgePrecision.EXACT_DOB: "date_of_birth",
            AgePrecision.YEAR_ONLY: "birth_year",
            AgePrecision.APPROXIMATE_AGE: "reported_age_years",
            AgePrecision.UNKNOWN: None,
        }[self.age_precision]
        for name in ("date_of_birth", "birth_year", "reported_age_years"):
            value = getattr(self, name)
            if name == expected and value is None:
                raise ValueError(f"age: {name.replace('_', ' ')} is required for this age option")
            if name != expected and value is not None:
                raise ValueError(f"age: {name.replace('_', ' ')} must be empty for this age option")
        if self.birth_year is not None and self.birth_year > _today().year:
            raise ValueError("birth year cannot be in the future")
        if self.phone and self.alternate_phone and self.phone == self.alternate_phone:
            raise ValueError("the alternate number is the same as the primary number")
        if self.preferred_language == "other" and not self.preferred_language_other:
            raise ValueError("name the other language")
        return self


# --- Step 2 --------------------------------------------------------------------


class PregnancyIn(_Clean):
    pregnancy_status: PregnancyStatus
    confirmation_date: date | None = None
    confirmation_source: ConfirmationSource | None = None
    lmp_date: date | None = None
    # A due date from her card/scan; when given it is stored as recorded.
    edd: date | None = None
    edd_evidence: DatingEvidence = DatingEvidence.SELF_REPORTED
    pregnancy_type: PregnancyType = PregnancyType.UNKNOWN
    fetus_count: int | None = Field(default=None, ge=2, le=6)
    previously_registered: Answer | None = None
    registration_source: RegistrationSource
    registration_source_other: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def _rules(self) -> "PregnancyIn":
        _not_future(self.confirmation_date, "pregnancy confirmation date")
        _not_future(self.lmp_date, "last menstrual period")
        if self.lmp_date is not None and self.lmp_date < _today() - timedelta(days=44 * 7):
            raise ValueError("last menstrual period is more than 44 weeks ago: check the date")
        if self.pregnancy_type is PregnancyType.MULTIPLE and self.fetus_count is None:
            raise ValueError("number of fetuses is required for a multiple pregnancy")
        if self.pregnancy_type is not PregnancyType.MULTIPLE and self.fetus_count is not None:
            raise ValueError("number of fetuses applies only to a multiple pregnancy")
        if self.registration_source is RegistrationSource.OTHER and not self.registration_source_other:
            raise ValueError("describe the other registration source")
        return self


# --- Step 3 --------------------------------------------------------------------


class ObstetricIn(_Clean):
    gravida: int | None = Field(default=None, ge=0, le=20)
    para: int | None = Field(default=None, ge=0, le=20)
    living_children: int | None = Field(default=None, ge=0, le=20)
    abortions: int | None = Field(default=None, ge=0, le=20)
    gpla_unknown: bool = False
    complications: list[ObstetricComplication] = []
    complications_other: str | None = Field(default=None, max_length=300)
    previous_csection: Answer | None = None
    csection_count: int | None = Field(default=None, ge=1, le=10)
    last_csection_year: int | None = Field(default=None, ge=1960)
    csection_notes: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def _rules(self) -> "ObstetricIn":
        if self.gpla_unknown and any(v is not None for v in (self.gravida, self.para, self.living_children, self.abortions)):
            raise ValueError("G/P/L/A: either give the numbers or mark them unknown, not both")
        if self.previous_csection is Answer.YES and self.csection_count is None:
            raise ValueError("number of previous C-sections is required")
        if self.previous_csection is not Answer.YES and (self.csection_count or self.last_csection_year):
            raise ValueError("C-section details apply only when there was a previous C-section")
        if self.last_csection_year is not None and self.last_csection_year > _today().year:
            raise ValueError("C-section year cannot be in the future")
        if ObstetricComplication.OTHER in self.complications and not self.complications_other:
            raise ValueError("describe the other complication")
        return self


class PreviousPregnancyIn(_Clean):
    pregnancy_year: int | None = Field(default=None, ge=1960)
    outcome: PregnancyOutcome
    outcome_other: str | None = Field(default=None, max_length=200)
    delivery_date: date | None = None
    weeks_at_delivery: int | None = Field(default=None, ge=1, le=45)
    delivery_type: DeliveryType | None = None
    delivery_place: DeliveryPlace | None = None
    complications: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _rules(self) -> "PreviousPregnancyIn":
        _not_future(self.delivery_date, "delivery date")
        if self.pregnancy_year is not None and self.pregnancy_year > _today().year:
            raise ValueError("pregnancy year cannot be in the future")
        if self.outcome is PregnancyOutcome.OTHER and not self.outcome_other:
            raise ValueError("describe the other outcome")
        return self


# --- Step 4 --------------------------------------------------------------------


class ConditionIn(_Clean):
    condition: ConditionKind
    answer: Answer
    condition_name: str | None = Field(default=None, max_length=200)
    year_diagnosed: int | None = Field(default=None, ge=1950)
    treatment_status: TreatmentStatus | None = None
    treating_provider: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _rules(self) -> "ConditionIn":
        if self.condition is ConditionKind.OTHER and self.answer is Answer.YES and not self.condition_name:
            raise ValueError("name the other condition")
        if self.answer is not Answer.YES and any(
            (self.year_diagnosed, self.treatment_status, self.treating_provider)
        ):
            raise ValueError("condition details apply only when the answer is Yes")
        return self


class SurgeryIn(_Clean):
    surgery_name: str = Field(min_length=1, max_length=200)
    surgery_year: int | None = Field(default=None, ge=1950)
    details: str | None = Field(default=None, max_length=500)


class MedicationIn(_Clean):
    medicine_name: str = Field(min_length=1, max_length=200)
    dosage: str | None = Field(default=None, max_length=100)
    frequency: str | None = Field(default=None, max_length=100)
    start_date: date | None = None
    prescriber: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=500)


class AllergyIn(_Clean):
    allergy_type: AllergyType
    allergen: str = Field(min_length=1, max_length=200)
    reaction: str | None = Field(default=None, max_length=300)
    severity: AllergySeverity | None = None


class FamilyHistoryIn(_Clean):
    condition: FamilyCondition
    relationship: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def _other(self) -> "FamilyHistoryIn":
        if self.condition is FamilyCondition.OTHER and not self.notes:
            raise ValueError("describe the other family condition")
        return self


class MedicalIn(_Clean):
    conditions: list[ConditionIn] = []
    previous_surgery: Answer | None = None
    surgeries: list[SurgeryIn] = []
    previous_transfusion: Answer | None = None
    transfusion_when: str | None = Field(default=None, max_length=100)
    transfusion_reason: str | None = Field(default=None, max_length=300)
    medications: list[MedicationIn] = Field(default=[], max_length=30)
    known_allergies: Answer | None = None
    allergies: list[AllergyIn] = Field(default=[], max_length=30)
    family_history: Answer | None = None
    family: list[FamilyHistoryIn] = Field(default=[], max_length=20)

    @model_validator(mode="after")
    def _rules(self) -> "MedicalIn":
        kinds = [c.condition for c in self.conditions if c.condition is not ConditionKind.OTHER]
        if len(kinds) != len(set(kinds)):
            raise ValueError("each condition can be answered once")
        if self.surgeries and self.previous_surgery is not Answer.YES:
            raise ValueError("surgeries are listed only when previous surgery is Yes")
        if (self.transfusion_when or self.transfusion_reason) and self.previous_transfusion is not Answer.YES:
            raise ValueError("transfusion details apply only when there was a transfusion")
        if self.known_allergies is Answer.YES and not self.allergies:
            raise ValueError("list at least one allergy, or choose No known allergies")
        if self.allergies and self.known_allergies is not Answer.YES:
            raise ValueError("allergies are listed only when known allergies is Yes")
        if self.family and self.family_history is not Answer.YES:
            raise ValueError("family conditions are listed only when family history is Yes")
        return self


class LifestyleIn(_Clean):
    dietary_preference: Literal["VEGETARIAN", "NON_VEGETARIAN", "EGGETARIAN", "VEGAN", "OTHER"] | None = None
    nutritional_concerns: str | None = Field(default=None, max_length=500)
    tobacco_exposure: Answer | None = None
    smoking: Answer | None = None
    alcohol: Answer | None = None
    occupation: str | None = Field(default=None, max_length=100)
    nature_of_work: str | None = Field(default=None, max_length=300)
    wellbeing_concern: Answer | None = None
    wellbeing_note: str | None = Field(default=None, max_length=1000)
    household_support: Answer | None = None

    def is_empty(self) -> bool:
        return all(v is None for v in self.model_dump().values())


# --- Step 5 --------------------------------------------------------------------


class VitalsIn(_Clean):
    """Typing guards only; never a clinical threshold."""

    measured_on: date | None = None
    source: ObservationSource = ObservationSource.MEASURED_HERE
    height_cm: float | None = Field(default=None, ge=100, le=220)
    weight_kg: float | None = Field(default=None, ge=20, le=200)
    systolic: int | None = Field(default=None, ge=50, le=260)
    diastolic: int | None = Field(default=None, ge=30, le=160)
    pulse: int | None = Field(default=None, ge=30, le=220)
    respiratory_rate: int | None = Field(default=None, ge=5, le=60)
    temperature_c: float | None = Field(default=None, ge=30, le=45)

    @model_validator(mode="after")
    def _bp(self) -> "VitalsIn":
        _not_future(self.measured_on, "measurement date")
        if (self.systolic is None) != (self.diastolic is None):
            raise ValueError("blood pressure needs both systolic and diastolic")
        return self


class LabTestIn(_Clean):
    test: LabTestKind
    test_name: str | None = Field(default=None, max_length=200)
    test_date: date | None = None
    status: LabTestStatus
    result_text: str | None = Field(default=None, max_length=300)
    unit: str | None = Field(default=None, max_length=30)

    @model_validator(mode="after")
    def _rules(self) -> "LabTestIn":
        _not_future(self.test_date, "test date")
        if self.test is LabTestKind.OTHER and not self.test_name:
            raise ValueError("name the other test")
        if self.status is not LabTestStatus.COMPLETED and self.result_text:
            raise ValueError("a result is recorded only for a completed test")
        return self


class AssessmentIn(_Clean):
    assessed_on: date | None = None
    vitals: VitalsIn | None = None
    pallor: ExamFinding | None = None
    pedal_oedema: ExamFinding | None = None
    jaundice: ExamFinding | None = None
    other_findings: str | None = Field(default=None, max_length=1000)
    clinical_notes: str | None = Field(default=None, max_length=4000)
    labs: list[LabTestIn] = Field(default=[], max_length=30)
    ultrasound_done: Answer | None = None
    ultrasound_date: date | None = None
    ultrasound_weeks: int | None = Field(default=None, ge=0, le=44)
    ultrasound_days: int | None = Field(default=None, ge=0, le=6)
    ultrasound_notes: str | None = Field(default=None, max_length=1000)
    risk_factors: str | None = Field(default=None, max_length=1000)
    referral_required: ReferralNeed | None = None
    referral_reason: str | None = Field(default=None, max_length=500)
    referral_facility: str | None = Field(default=None, max_length=200)
    follow_up_recommendation: str | None = Field(default=None, max_length=500)
    # Doctor only. Omitted or NOT_ASSESSED records nothing.
    risk_status: RiskStatus | None = None
    risk_note: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _rules(self) -> "AssessmentIn":
        _not_future(self.assessed_on, "assessment date")
        _not_future(self.ultrasound_date, "scan date")
        if self.ultrasound_done is not Answer.YES and (self.ultrasound_date or self.ultrasound_weeks is not None):
            raise ValueError("scan details apply only when an ultrasound was done")
        if self.referral_required is ReferralNeed.YES and not self.referral_reason:
            raise ValueError("referral reason is required when a referral is needed")
        tests = [t.test for t in self.labs if t.test is not LabTestKind.OTHER]
        if len(tests) != len(set(tests)):
            raise ValueError("each test can be listed once")
        return self

    def has_content(self) -> bool:
        data = self.model_dump(exclude={"labs", "vitals", "risk_status", "risk_note"})
        return any(v is not None for v in data.values()) or bool(self.labs) or self.vitals is not None


# --- Step 6 --------------------------------------------------------------------


class AssignmentIn(_Clean):
    coordinator_staff_user_id: str | None = None
    doctor_staff_user_id: str | None = None
    nurse_staff_user_id: str | None = None
    asha_staff_user_id: str | None = None
    anganwadi_worker_name: str | None = Field(default=None, max_length=200)
    preferred_delivery_facility: str | None = Field(default=None, max_length=200)
    referral_facility: str | None = Field(default=None, max_length=200)


class RegistrationIn(BaseModel):
    facility_id: str
    # Register a new pregnancy for a mother already on record (no new identity).
    existing_person_id: str | None = None
    draft_id: str | None = None
    identity: IdentityIn | None = None
    pregnancy: PregnancyIn
    obstetric: ObstetricIn | None = None
    previous_pregnancies: list[PreviousPregnancyIn] = Field(default=[], max_length=20)
    medical: MedicalIn | None = None
    lifestyle: LifestyleIn | None = None
    assessment: AssessmentIn | None = None
    assignment: AssignmentIn | None = None

    @model_validator(mode="after")
    def _who(self) -> "RegistrationIn":
        if (self.identity is None) == (self.existing_person_id is None):
            raise ValueError("give the mother's details, or choose a mother already on record (not both)")
        return self


class PendingItem(BaseModel):
    code: str
    label: str


class RegistrationOut(BaseModel):
    person_id: str
    episode_id: str
    maternal_record_id: str
    episode_status: str
    pending: list[PendingItem]


# --- read side ------------------------------------------------------------------


class Attributed(BaseModel):
    recorded_by_name: str | None = None
    recorded_at: datetime | None = None


class RiskOut(BaseModel):
    status: RiskStatus
    note: str | None
    recorded_by_name: str | None
    recorded_at: datetime


class LabTestOut(BaseModel):
    id: str
    test: LabTestKind
    test_name: str | None
    test_date: date | None
    status: LabTestStatus
    result_text: str | None
    unit: str | None
    sensitive: bool
    # True when the caller's role may not see this result.
    withheld: bool
    entered_by_name: str | None
    verified_by_name: str | None
    verified_at: datetime | None
    version: int


class RegistrationSummaryOut(BaseModel):
    """Everything recorded at (and after) registration for one pregnancy,
    as the caller's role may see it. Lists are the mother's, across
    pregnancies; episode parts are this pregnancy's."""

    person_id: str
    episode_id: str
    maternal_record_id: str
    identity: dict[str, Any]
    pregnancy: dict[str, Any]
    obstetric: dict[str, Any] | None
    previous_pregnancies: list[dict[str, Any]]
    medical: dict[str, Any] | None
    history_withheld: bool
    lifestyle: dict[str, Any] | None
    lifestyle_withheld: bool
    assessment: dict[str, Any] | None
    vitals: list[dict[str, Any]]
    labs: list[LabTestOut]
    risk: RiskOut | None
    risk_history: list[RiskOut]
    assignment: dict[str, Any] | None
    pending: list[PendingItem]
    can_record_assessment: bool
    can_set_risk: bool


class RiskIn(BaseModel):
    status: RiskStatus
    note: str | None = Field(default=None, max_length=1000)


class AssignmentUpdateIn(AssignmentIn):
    expected_version: int | None = None


class AssessmentUpdateIn(AssessmentIn):
    expected_version: int | None = None


class LabUpdateIn(_Clean):
    expected_version: int
    status: LabTestStatus
    test_date: date | None = None
    result_text: str | None = Field(default=None, max_length=300)
    unit: str | None = Field(default=None, max_length=30)
    verify: bool = False

    @model_validator(mode="after")
    def _rules(self) -> "LabUpdateIn":
        _not_future(self.test_date, "test date")
        if self.status is not LabTestStatus.COMPLETED and self.result_text:
            raise ValueError("a result is recorded only for a completed test")
        return self


# --- drafts --------------------------------------------------------------------

MAX_DRAFT_BYTES = 200_000


class DraftIn(BaseModel):
    facility_id: str
    label: str = Field(min_length=1, max_length=200)
    current_step: int = Field(ge=1, le=6)
    data: dict[str, Any]


class DraftUpdateIn(BaseModel):
    expected_version: int
    label: str = Field(min_length=1, max_length=200)
    current_step: int = Field(ge=1, le=6)
    data: dict[str, Any]


class DraftOut(BaseModel):
    id: str
    facility_id: str
    label: str
    current_step: int
    status: str
    data: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    version: int


class DraftListItem(BaseModel):
    id: str
    facility_id: str
    label: str
    current_step: int
    updated_at: datetime

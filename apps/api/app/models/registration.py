"""Structured maternal registration (redesigned intake, Nov 2026).

What belongs to whom:
- The **mother** (person-level, kept across pregnancies): previous pregnancies,
  medical conditions, surgeries, transfusion, medications, allergies, family
  history, lifestyle. Identity, address, emergency contact and ID numbers are
  columns on `person`.
- The **pregnancy episode**: pregnancy details (columns on
  `pregnancy_episode`), the obstetric summary, the initial clinical
  assessment, test records, the doctor-recorded risk status, and the care
  team.

Answers distinguish "not asked / not assessed" (NULL) from "asked, and the
answer is unknown" (UNKNOWN). Nothing here is calculated, scored or
interpreted: every value is recorded by a named staff member as given.
The risk status is set only by a doctor and kept as an append-only history.
"""

import enum
import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, uuid_pk


def _fk(target: str, nullable: bool = False, **kw: Any) -> Any:
    return mapped_column(UUID(as_uuid=True), ForeignKey(target), nullable=nullable, **kw)


def _version() -> Any:
    return mapped_column(Integer, nullable=False, default=1, server_default="1")


def _enum(cls: type[enum.Enum], name: str, create: bool = True) -> Any:
    return Enum(cls, name=name, create_type=create)


# --- shared answer types -------------------------------------------------------


class Answer(str, enum.Enum):
    """NULL in a column means "not asked yet"; UNKNOWN means asked, not known."""

    YES = "YES"
    NO = "NO"
    UNKNOWN = "UNKNOWN"


# --- pregnancy-episode enums (columns live on pregnancy_episode) ---------------


class PregnancyStatus(str, enum.Enum):
    REPORTED = "REPORTED"
    CONFIRMED = "CONFIRMED"
    AWAITING_CONFIRMATION = "AWAITING_CONFIRMATION"


class ConfirmationSource(str, enum.Enum):
    HOSPITAL = "HOSPITAL"
    ULTRASOUND = "ULTRASOUND"
    URINE_TEST = "URINE_TEST"
    BLOOD_TEST = "BLOOD_TEST"
    REPORTED_BY_MOTHER = "REPORTED_BY_MOTHER"
    OTHER = "OTHER"


class PregnancyType(str, enum.Enum):
    SINGLETON = "SINGLETON"
    MULTIPLE = "MULTIPLE"
    UNKNOWN = "UNKNOWN"


class RegistrationSource(str, enum.Enum):
    WALK_IN = "WALK_IN"
    ASHA_REFERRAL = "ASHA_REFERRAL"
    HOSPITAL_REFERRAL = "HOSPITAL_REFERRAL"
    HEALTH_CAMP = "HEALTH_CAMP"
    OTHER = "OTHER"


class EddBasis(str, enum.Enum):
    CALCULATED_FROM_LMP = "CALCULATED_FROM_LMP"  # LMP + 280 days, provisional
    REPORTED = "REPORTED"  # from her card, a document or her own account
    CLINICAL = "CLINICAL"  # recorded by a clinician (e.g. from a scan)


class McpCard(str, enum.Enum):
    YES = "YES"
    NO = "NO"
    UNKNOWN = "UNKNOWN"


# --- obstetric history ---------------------------------------------------------


class ObstetricComplication(str, enum.Enum):
    GESTATIONAL_DIABETES = "GESTATIONAL_DIABETES"
    PREGNANCY_INDUCED_HYPERTENSION = "PREGNANCY_INDUCED_HYPERTENSION"
    PREECLAMPSIA = "PREECLAMPSIA"
    ECLAMPSIA = "ECLAMPSIA"
    SEVERE_ANAEMIA = "SEVERE_ANAEMIA"
    POSTPARTUM_HAEMORRHAGE = "POSTPARTUM_HAEMORRHAGE"
    PRETERM_DELIVERY = "PRETERM_DELIVERY"
    STILLBIRTH = "STILLBIRTH"
    RECURRENT_MISCARRIAGE = "RECURRENT_MISCARRIAGE"
    ECTOPIC_PREGNANCY = "ECTOPIC_PREGNANCY"
    OBSTRUCTED_LABOUR = "OBSTRUCTED_LABOUR"
    CONGENITAL_ANOMALY = "CONGENITAL_ANOMALY"
    OTHER = "OTHER"


class ObstetricSummary(Base, TimestampMixin):
    """G/P/L/A and previous complications as recorded at this pregnancy's
    registration. Never computed from the previous-pregnancy list."""

    __tablename__ = "obstetric_summary"
    __table_args__ = (
        CheckConstraint(
            "previous_csection IS DISTINCT FROM 'YES' OR (csection_count IS NOT NULL AND csection_count >= 1)",
            name="ck_obstetric_csection_count",
        ),
        CheckConstraint(
            "NOT ('OTHER' = ANY(complications)) OR complications_other IS NOT NULL",
            name="ck_obstetric_other_described",
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    episode_id: Mapped[uuid.UUID] = _fk("pregnancy_episode.id", unique=True)
    # NULL = not yet assessed. Each number is as told or as on her records.
    gravida: Mapped[int | None] = mapped_column(Integer, nullable=True)
    para: Mapped[int | None] = mapped_column(Integer, nullable=True)
    living_children: Mapped[int | None] = mapped_column(Integer, nullable=True)
    abortions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gpla_unknown: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    complications: Mapped[list[str]] = mapped_column(ARRAY(String(40)), nullable=False, default=list)
    complications_other: Mapped[str | None] = mapped_column(String(300), nullable=True)
    previous_csection: Mapped[Answer | None] = mapped_column(_enum(Answer, "answer"), nullable=True)
    csection_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_csection_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    csection_notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    recorded_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}


class PregnancyOutcome(str, enum.Enum):
    LIVE_BIRTH = "LIVE_BIRTH"
    STILLBIRTH = "STILLBIRTH"
    MISCARRIAGE = "MISCARRIAGE"
    ECTOPIC = "ECTOPIC"
    INDUCED_ABORTION = "INDUCED_ABORTION"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class DeliveryType(str, enum.Enum):
    VAGINAL = "VAGINAL"
    ASSISTED_VAGINAL = "ASSISTED_VAGINAL"
    CAESAREAN = "CAESAREAN"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    UNKNOWN = "UNKNOWN"


class DeliveryPlace(str, enum.Enum):
    GOVERNMENT_FACILITY = "GOVERNMENT_FACILITY"
    PRIVATE_FACILITY = "PRIVATE_FACILITY"
    HOME = "HOME"
    IN_TRANSIT = "IN_TRANSIT"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class PreviousPregnancy(Base, TimestampMixin):
    """One earlier pregnancy, as told or from her records. Belongs to the
    mother, so later pregnancies see it; never overwritten."""

    __tablename__ = "previous_pregnancy"
    __table_args__ = (Index("ix_previous_pregnancy_person", "person_id"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    person_id: Mapped[uuid.UUID] = _fk("person.id")
    recorded_in_episode_id: Mapped[uuid.UUID | None] = _fk("pregnancy_episode.id", nullable=True)
    pregnancy_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    outcome: Mapped[PregnancyOutcome] = mapped_column(_enum(PregnancyOutcome, "pregnancy_outcome"), nullable=False)
    outcome_other: Mapped[str | None] = mapped_column(String(200), nullable=True)
    delivery_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    weeks_at_delivery: Mapped[int | None] = mapped_column(Integer, nullable=True)
    delivery_type: Mapped[DeliveryType | None] = mapped_column(_enum(DeliveryType, "delivery_type"), nullable=True)
    delivery_place: Mapped[DeliveryPlace | None] = mapped_column(_enum(DeliveryPlace, "delivery_place"), nullable=True)
    complications: Mapped[str | None] = mapped_column(String(500), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    recorded_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    entered_in_error_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# --- medical and family history --------------------------------------------------


class ConditionKind(str, enum.Enum):
    DIABETES = "DIABETES"
    HYPERTENSION = "HYPERTENSION"
    THYROID = "THYROID"
    HEART_DISEASE = "HEART_DISEASE"
    KIDNEY_DISEASE = "KIDNEY_DISEASE"
    RESPIRATORY = "RESPIRATORY"
    TUBERCULOSIS = "TUBERCULOSIS"
    EPILEPSY = "EPILEPSY"
    BLOOD_DISORDER = "BLOOD_DISORDER"
    OTHER = "OTHER"


class TreatmentStatus(str, enum.Enum):
    ONGOING = "ONGOING"
    COMPLETED = "COMPLETED"
    NOT_ON_TREATMENT = "NOT_ON_TREATMENT"
    UNKNOWN = "UNKNOWN"


class MedicalCondition(Base, TimestampMixin):
    """Her answer for one condition (YES / NO / UNKNOWN), with details when YES."""

    __tablename__ = "medical_condition"
    __table_args__ = (
        Index("ix_medical_condition_person", "person_id"),
        CheckConstraint(
            "NOT (condition = 'OTHER' AND answer = 'YES') OR condition_name IS NOT NULL",
            name="ck_medical_condition_other_named",
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    person_id: Mapped[uuid.UUID] = _fk("person.id")
    condition: Mapped[ConditionKind] = mapped_column(_enum(ConditionKind, "condition_kind"), nullable=False)
    answer: Mapped[Answer] = mapped_column(_enum(Answer, "answer", create=False), nullable=False)
    condition_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    year_diagnosed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    treatment_status: Mapped[TreatmentStatus | None] = mapped_column(
        _enum(TreatmentStatus, "treatment_status"), nullable=True
    )
    treating_provider: Mapped[str | None] = mapped_column(String(200), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    recorded_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    entered_in_error_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MedicalHistorySummary(Base, TimestampMixin):
    """The yes/no/unknown headline answers for her history (one row per mother)."""

    __tablename__ = "medical_history_summary"

    id: Mapped[uuid.UUID] = uuid_pk()
    person_id: Mapped[uuid.UUID] = _fk("person.id", unique=True)
    previous_surgery: Mapped[Answer | None] = mapped_column(_enum(Answer, "answer", create=False), nullable=True)
    previous_transfusion: Mapped[Answer | None] = mapped_column(_enum(Answer, "answer", create=False), nullable=True)
    transfusion_when: Mapped[str | None] = mapped_column(String(100), nullable=True)
    transfusion_reason: Mapped[str | None] = mapped_column(String(300), nullable=True)
    # YES = has allergies (listed in allergy_record); NO = no known allergies.
    known_allergies: Mapped[Answer | None] = mapped_column(_enum(Answer, "answer", create=False), nullable=True)
    family_history: Mapped[Answer | None] = mapped_column(_enum(Answer, "answer", create=False), nullable=True)
    recorded_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}


class SurgicalHistory(Base, TimestampMixin):
    __tablename__ = "surgical_history"
    __table_args__ = (Index("ix_surgical_history_person", "person_id"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    person_id: Mapped[uuid.UUID] = _fk("person.id")
    surgery_name: Mapped[str] = mapped_column(String(200), nullable=False)
    surgery_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    details: Mapped[str | None] = mapped_column(String(500), nullable=True)
    recorded_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    entered_in_error_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MedicationRecord(Base, TimestampMixin):
    """A medicine she says she takes. A history record, not a prescription."""

    __tablename__ = "medication_record"
    __table_args__ = (Index("ix_medication_record_person", "person_id"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    person_id: Mapped[uuid.UUID] = _fk("person.id")
    medicine_name: Mapped[str] = mapped_column(String(200), nullable=False)
    dosage: Mapped[str | None] = mapped_column(String(100), nullable=True)
    frequency: Mapped[str | None] = mapped_column(String(100), nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    prescriber: Mapped[str | None] = mapped_column(String(200), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    recorded_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    entered_in_error_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AllergyType(str, enum.Enum):
    MEDICATION = "MEDICATION"
    FOOD = "FOOD"
    OTHER = "OTHER"


class AllergySeverity(str, enum.Enum):
    MILD = "MILD"
    MODERATE = "MODERATE"
    SEVERE = "SEVERE"
    UNKNOWN = "UNKNOWN"


class AllergyRecord(Base, TimestampMixin):
    __tablename__ = "allergy_record"
    __table_args__ = (Index("ix_allergy_record_person", "person_id"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    person_id: Mapped[uuid.UUID] = _fk("person.id")
    allergy_type: Mapped[AllergyType] = mapped_column(_enum(AllergyType, "allergy_type"), nullable=False)
    allergen: Mapped[str] = mapped_column(String(200), nullable=False)
    reaction: Mapped[str | None] = mapped_column(String(300), nullable=True)
    severity: Mapped[AllergySeverity | None] = mapped_column(_enum(AllergySeverity, "allergy_severity"), nullable=True)
    recorded_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    entered_in_error_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class FamilyCondition(str, enum.Enum):
    DIABETES = "DIABETES"
    HYPERTENSION = "HYPERTENSION"
    HEART_DISEASE = "HEART_DISEASE"
    GENETIC_DISORDER = "GENETIC_DISORDER"
    CONGENITAL_DISORDER = "CONGENITAL_DISORDER"
    MULTIPLE_PREGNANCY = "MULTIPLE_PREGNANCY"
    OTHER = "OTHER"


class FamilyHistoryEntry(Base, TimestampMixin):
    __tablename__ = "family_history_entry"
    __table_args__ = (
        Index("ix_family_history_person", "person_id"),
        CheckConstraint("condition <> 'OTHER' OR notes IS NOT NULL", name="ck_family_history_other_described"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    person_id: Mapped[uuid.UUID] = _fk("person.id")
    condition: Mapped[FamilyCondition] = mapped_column(_enum(FamilyCondition, "family_condition"), nullable=False)
    relationship: Mapped[str | None] = mapped_column(String(100), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    recorded_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    entered_in_error_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class LifestyleRecord(Base, TimestampMixin):
    """Optional, sensitive. Recorded and seen only by clinical staff
    (doctor, nurse, ANM). No screening score: a wellbeing concern is a
    yes/no with a note, for a person to follow up."""

    __tablename__ = "lifestyle_record"

    id: Mapped[uuid.UUID] = uuid_pk()
    person_id: Mapped[uuid.UUID] = _fk("person.id", unique=True)
    dietary_preference: Mapped[str | None] = mapped_column(String(50), nullable=True)
    nutritional_concerns: Mapped[str | None] = mapped_column(String(500), nullable=True)
    tobacco_exposure: Mapped[Answer | None] = mapped_column(_enum(Answer, "answer", create=False), nullable=True)
    smoking: Mapped[Answer | None] = mapped_column(_enum(Answer, "answer", create=False), nullable=True)
    alcohol: Mapped[Answer | None] = mapped_column(_enum(Answer, "answer", create=False), nullable=True)
    occupation: Mapped[str | None] = mapped_column(String(100), nullable=True)
    nature_of_work: Mapped[str | None] = mapped_column(String(300), nullable=True)
    wellbeing_concern: Mapped[Answer | None] = mapped_column(_enum(Answer, "answer", create=False), nullable=True)
    wellbeing_note: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    household_support: Mapped[Answer | None] = mapped_column(_enum(Answer, "answer", create=False), nullable=True)
    recorded_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}


# --- initial clinical assessment (episode) -------------------------------------


class ExamFinding(str, enum.Enum):
    PRESENT = "PRESENT"
    ABSENT = "ABSENT"
    NOT_EXAMINED = "NOT_EXAMINED"


class ReferralNeed(str, enum.Enum):
    YES = "YES"
    NO = "NO"
    PENDING = "PENDING"


class ClinicalAssessment(Base, TimestampMixin):
    """The first clinical assessment of this pregnancy, as recorded by a
    doctor, nurse or ANM. Vital signs are stored as observations (F012)."""

    __tablename__ = "clinical_assessment"
    __table_args__ = (
        CheckConstraint(
            "referral_required IS DISTINCT FROM 'YES' OR referral_reason IS NOT NULL",
            name="ck_assessment_referral_reason",
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    episode_id: Mapped[uuid.UUID] = _fk("pregnancy_episode.id", unique=True)
    assessed_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    pallor: Mapped[ExamFinding | None] = mapped_column(_enum(ExamFinding, "exam_finding"), nullable=True)
    pedal_oedema: Mapped[ExamFinding | None] = mapped_column(
        _enum(ExamFinding, "exam_finding", create=False), nullable=True
    )
    jaundice: Mapped[ExamFinding | None] = mapped_column(_enum(ExamFinding, "exam_finding", create=False), nullable=True)
    other_findings: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    clinical_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    ultrasound_done: Mapped[Answer | None] = mapped_column(_enum(Answer, "answer", create=False), nullable=True)
    ultrasound_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    ultrasound_weeks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ultrasound_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ultrasound_notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    ultrasound_file_id: Mapped[uuid.UUID | None] = _fk("file_object.id", nullable=True)
    risk_factors: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    referral_required: Mapped[ReferralNeed | None] = mapped_column(_enum(ReferralNeed, "referral_need"), nullable=True)
    referral_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    referral_facility: Mapped[str | None] = mapped_column(String(200), nullable=True)
    follow_up_recommendation: Mapped[str | None] = mapped_column(String(500), nullable=True)
    recorded_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}


class RiskStatus(str, enum.Enum):
    NOT_ASSESSED = "NOT_ASSESSED"
    LOW_RISK = "LOW_RISK"
    HIGH_RISK = "HIGH_RISK"
    FURTHER_EVALUATION = "FURTHER_EVALUATION"


class RiskStatusEntry(Base):
    """A doctor's recorded risk status. Append-only: the latest row is the
    current status. The app never sets, suggests or computes it."""

    __tablename__ = "risk_status_entry"
    __table_args__ = (Index("ix_risk_status_episode", "episode_id", "recorded_at"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    episode_id: Mapped[uuid.UUID] = _fk("pregnancy_episode.id")
    status: Mapped[RiskStatus] = mapped_column(_enum(RiskStatus, "risk_status"), nullable=False)
    note: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    recorded_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class LabTestKind(str, enum.Enum):
    HAEMOGLOBIN = "HAEMOGLOBIN"
    BLOOD_GROUP = "BLOOD_GROUP"
    RH_FACTOR = "RH_FACTOR"
    BLOOD_GLUCOSE = "BLOOD_GLUCOSE"
    URINE_EXAMINATION = "URINE_EXAMINATION"
    HIV = "HIV"
    SYPHILIS = "SYPHILIS"
    HEPATITIS_B = "HEPATITIS_B"
    THYROID_FUNCTION = "THYROID_FUNCTION"
    OTHER = "OTHER"


# Results of these are seen only by clinical staff (doctor, nurse, ANM).
SENSITIVE_TESTS = frozenset({LabTestKind.HIV, LabTestKind.SYPHILIS, LabTestKind.HEPATITIS_B})


class LabTestStatus(str, enum.Enum):
    NOT_DONE = "NOT_DONE"
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    DECLINED = "DECLINED"
    UNKNOWN = "UNKNOWN"


class LabTest(Base, TimestampMixin):
    """A test result as written on the report or told; never interpreted."""

    __tablename__ = "lab_test"
    __table_args__ = (
        Index("ix_lab_test_episode", "episode_id"),
        CheckConstraint("test <> 'OTHER' OR test_name IS NOT NULL", name="ck_lab_test_other_named"),
        CheckConstraint(
            "(verified_by_staff_user_id IS NULL) = (verified_at IS NULL)", name="ck_lab_test_verification_attributed"
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    episode_id: Mapped[uuid.UUID] = _fk("pregnancy_episode.id")
    facility_id: Mapped[uuid.UUID] = _fk("facility.id")
    test: Mapped[LabTestKind] = mapped_column(_enum(LabTestKind, "lab_test_kind"), nullable=False)
    test_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    test_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[LabTestStatus] = mapped_column(_enum(LabTestStatus, "lab_test_status"), nullable=False)
    result_text: Mapped[str | None] = mapped_column(String(300), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(30), nullable=True)
    file_object_id: Mapped[uuid.UUID | None] = _fk("file_object.id", nullable=True)
    entered_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    verified_by_staff_user_id: Mapped[uuid.UUID | None] = _fk("staff_user.id", nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}


class CareAssignment(Base, TimestampMixin):
    """Who looks after this pregnancy. Staff must work at the facility."""

    __tablename__ = "care_assignment"

    id: Mapped[uuid.UUID] = uuid_pk()
    episode_id: Mapped[uuid.UUID] = _fk("pregnancy_episode.id", unique=True)
    coordinator_staff_user_id: Mapped[uuid.UUID | None] = _fk("staff_user.id", nullable=True)
    doctor_staff_user_id: Mapped[uuid.UUID | None] = _fk("staff_user.id", nullable=True)
    nurse_staff_user_id: Mapped[uuid.UUID | None] = _fk("staff_user.id", nullable=True)
    asha_staff_user_id: Mapped[uuid.UUID | None] = _fk("staff_user.id", nullable=True)
    anganwadi_worker_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    preferred_delivery_facility: Mapped[str | None] = mapped_column(String(200), nullable=True)
    referral_facility: Mapped[str | None] = mapped_column(String(200), nullable=True)
    updated_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}


class DraftStatus(str, enum.Enum):
    OPEN = "OPEN"
    COMPLETED = "COMPLETED"
    DISCARDED = "DISCARDED"


class RegistrationDraft(Base, TimestampMixin):
    """A partly filled registration, private to the staff member who saved
    it. Kept server-side (never in the browser) so a shared device holds no
    patient data. Its content is cleared when completed or discarded."""

    __tablename__ = "registration_draft"
    __table_args__ = (Index("ix_registration_draft_owner", "created_by_staff_user_id", "status"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    facility_id: Mapped[uuid.UUID] = _fk("facility.id")
    created_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    status: Mapped[DraftStatus] = mapped_column(_enum(DraftStatus, "draft_status"), nullable=False)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    current_step: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    completed_episode_id: Mapped[uuid.UUID | None] = _fk("pregnancy_episode.id", nullable=True)
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}


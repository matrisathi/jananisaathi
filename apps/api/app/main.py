from fastapi import APIRouter, FastAPI
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError

from app.api.routers import (
    admin,
    auth,
    birth,
    care,
    caregivers,
    child_care,
    content,
    files,
    inbox,
    messaging,
    next_step,
    overview,
    people,
    pregnancies,
    public,
    records,
    registration,
    sync,
    webhooks,
    work,
)
from app.core.config import settings
from app.core.startup_checks import check_runtime_settings
from app.core.validation_errors import internal_validation_exception_handler, request_validation_exception_handler
from app.services.audit_service import AuditScopeMiddleware

# Outside development, refuse to start with committed defaults (JWT secret,
# migrator credentials in the API process, insecure cookies).
check_runtime_settings(settings)

app = FastAPI(title="MatriSathi API")

# F11 / pre-Week-4 F4: 422 responses never echo submitted values (secrets or
# patient data), and other validation failures are logged without values
# (app/core/validation_errors.py).
app.add_exception_handler(RequestValidationError, request_validation_exception_handler)  # type: ignore[arg-type]
app.add_exception_handler(ResponseValidationError, internal_validation_exception_handler)
app.add_exception_handler(ValidationError, internal_validation_exception_handler)

# SECURITY-02: each request starts with an empty audit scope (organisation
# isolation of the audit view must never depend on the caller's context).
app.add_middleware(AuditScopeMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", settings.csrf_header_name, "Idempotency-Key"],
)

api_v1 = APIRouter(prefix="/api/v1")
api_v1.include_router(auth.router)
api_v1.include_router(people.router)
api_v1.include_router(pregnancies.router)
api_v1.include_router(admin.router)
api_v1.include_router(files.router)
api_v1.include_router(care.router)
api_v1.include_router(records.router)
api_v1.include_router(next_step.router)
api_v1.include_router(overview.router)
api_v1.include_router(caregivers.router)
api_v1.include_router(birth.router)
api_v1.include_router(child_care.router)
api_v1.include_router(content.router)
api_v1.include_router(sync.router)
api_v1.include_router(work.router)
api_v1.include_router(public.router)
api_v1.include_router(registration.router)
api_v1.include_router(messaging.router)
api_v1.include_router(inbox.router)
api_v1.include_router(webhooks.router)
app.include_router(api_v1)


@app.get("/health")
def health() -> dict:
    # The environment label lets anyone confirm they are on staging, not a
    # real deployment. It is a label only, never a secret.
    return {"status": "ok", "env": settings.env}

from collections.abc import Callable
from datetime import datetime

from dependency_injector.containers import DeclarativeContainer, WiringConfiguration
from dependency_injector.providers import (
    Callable as ProviderCallable,
)
from dependency_injector.providers import (
    Container as NestedContainer,
)
from dependency_injector.providers import (
    ContextLocalResource,
    ContextLocalSingleton,
    Factory,
    List,
    Object,
    Provider,
    Resource,
    Singleton,
)
from sqlmodel import Session
from starlette.requests import Request

from moira.db.database import Database, database_lifecycle
from moira.db.session import request_session
from moira.repositories.container import Container as RepositoryContainer
from moira.schemas import User
from moira.services import (
    AuditLog,
    ContingentPhaseService,
    ContingentValueService,
    EntitlementService,
    JWTService,
    KeycloakService,
    LoginService,
    NBSAccessService,
    RequestService,
    ResourceAccessService,
    Security,
    SettingsService,
    TransactionService,
    UnitAccessService,
    ValidationService,
)
from moira.services.audit.file import file_audit_log_lifecycle
from moira.services.audit.recorder import AuditTrail, actor_name
from moira.services.contingent.repository import (
    RepositoryContingentPhaseService,
    RepositoryContingentValueService,
)
from moira.services.contingent.time import utc_now
from moira.services.jwt.pyjwt import PyJWTService
from moira.services.keycloak.keycloak import KeycloakOpenIDService
from moira.services.nbs_access.repository import RepositoryNBSAccessService
from moira.services.oidc.keycloak import (
    HPCNRWEntitlementService,
    KeycloakOIDCLoginService,
    OIDCTransactionService,
)
from moira.services.request.starlette import StarletteRequestService
from moira.services.resource_access.repository import RepositoryResourceAccessService
from moira.services.security.jwt import JwtSecurity
from moira.services.settings.pydantic import PydanticSettingsService
from moira.services.unit_access.repository import RepositoryUnitAccessService
from moira.services.validation import ParentValidation
from moira.services.validation.composite import CompositeValidationService
from moira.services.validation.contingent import (
    ContingentParentValidator,
    ContingentUnitValidator,
    ContingentValidation,
)
from moira.services.validation.nbs_contingent import (
    NBSContingentDistributionValidator,
    NBSContingentNBSValidator,
    NBSContingentResourceValidator,
    NBSContingentValidation,
)
from moira.services.validation.parent import (
    ParentCycleValidator,
    ParentScopeValidator,
    ParentSelfReferenceValidator,
)
from moira.services.validation.resource import (
    ResourceShortCodeValidator,
    ResourceValidation,
)
from moira.services.validation.short_code import (
    UnitShortCodeValidation,
    UnitShortCodeValidator,
)


class Container(DeclarativeContainer):
    wiring_config = WiringConfiguration(packages=[".api.endpoints"])

    # Core services
    settings_service: Provider[SettingsService] = Singleton(PydanticSettingsService)
    database: Provider[Database] = Singleton(
        Database, url=settings_service.provided.get.call(env="DATABASE_URL")
    )
    database_lifecycle: Provider[Database] = Resource(
        database_lifecycle, database=database
    )
    request_service: ContextLocalSingleton[RequestService] = ContextLocalSingleton(
        StarletteRequestService
    )
    request: Provider[Request] = request_service.provided.get.call()
    session_factory: Provider[Session] = Factory(Session, bind=database.provided.engine)

    # Auth services
    jwt_service: Provider[JWTService] = Singleton(
        PyJWTService,
        settings=settings_service,
    )
    security: ContextLocalSingleton[Security] = ContextLocalSingleton(
        JwtSecurity, jwt_service=jwt_service, request=request
    )
    current_user: Provider[User] = ProviderCallable(
        lambda security: security.get_user(), security=security
    )

    clock: Provider[Callable[[], datetime]] = Object(utc_now)
    audit_log: Provider[AuditLog] = Resource(
        file_audit_log_lifecycle,
        path=settings_service.provided.get.call(env="AUDIT_LOG_PATH"),
    )
    audit_trail: Provider[AuditTrail] = Factory(
        AuditTrail,
        log=audit_log,
        actor=ProviderCallable(actor_name, get_user=current_user.provider),
        clock=clock,
    )
    session = ContextLocalResource(
        request_session,
        session_factory=session_factory.provider,
        audit_trail=audit_trail.provider,
    )

    # Repositories
    repositories: RepositoryContainer = NestedContainer(
        RepositoryContainer, session=session
    )

    transaction_service: Provider[TransactionService] = Singleton(
        OIDCTransactionService, settings=settings_service
    )
    keycloak_service: Provider[KeycloakService] = Factory(
        KeycloakOpenIDService,
        settings=settings_service,
    )
    entitlement_service: Provider[EntitlementService] = Factory(
        HPCNRWEntitlementService
    )
    login_service: Provider[LoginService] = Factory(
        KeycloakOIDCLoginService,
        settings=settings_service,
        jwt_service=jwt_service,
        transactions=transaction_service,
        keycloak=keycloak_service,
        entitlements=entitlement_service,
    )

    # Business services
    nbs_access_service: Provider[NBSAccessService] = Factory(
        RepositoryNBSAccessService,
        repository=repositories.nbs,
    )
    unit_access_service: Provider[UnitAccessService] = Factory(
        RepositoryUnitAccessService,
        nbs_access_service=nbs_access_service,
        nbs_repository=repositories.nbs,
        org_unit_repository=repositories.org_unit,
    )
    org_unit_validator: Provider[ValidationService[ParentValidation]] = Factory(
        CompositeValidationService,
        validators=List(
            Factory(ParentSelfReferenceValidator),
            Factory(ParentScopeValidator, repository=repositories.org_unit),
            Factory(ParentCycleValidator, repository=repositories.org_unit),
        ),
    )
    unit_short_code_validator: Provider[ValidationService[UnitShortCodeValidation]] = (
        Factory(
            CompositeValidationService,
            validators=List(
                Factory(
                    UnitShortCodeValidator,
                    org_unit_repository=repositories.org_unit,
                    research_unit_repository=repositories.research_unit,
                ),
            ),
        )
    )
    resource_access_service: Provider[ResourceAccessService] = Factory(
        RepositoryResourceAccessService,
        repository=repositories.betreiberstandort,
        nbs_access_service=nbs_access_service,
    )
    resource_validator: Provider[ValidationService[ResourceValidation]] = Factory(
        CompositeValidationService,
        validators=List(
            Factory(ResourceShortCodeValidator, repository=repositories.resource),
        ),
    )
    nbs_contingent_validator: Provider[ValidationService[NBSContingentValidation]] = (
        Factory(
            CompositeValidationService,
            validators=List(
                Factory(
                    NBSContingentNBSValidator, repository=repositories.betreiberstandort
                ),
                Factory(
                    NBSContingentResourceValidator, repository=repositories.resource
                ),
                Factory(
                    NBSContingentDistributionValidator,
                    repository=repositories.contingent,
                ),
            ),
        )
    )
    contingent_unit_validator: Provider[ValidationService[ContingentValidation]] = (
        Factory(
            ContingentUnitValidator,
            org_unit_repository=repositories.org_unit,
            research_unit_repository=repositories.research_unit,
        )
    )
    contingent_validator: Provider[ValidationService[ContingentValidation]] = Factory(
        CompositeValidationService,
        validators=List(
            contingent_unit_validator,
            Factory(
                ContingentParentValidator,
                org_unit_repository=repositories.org_unit,
                research_unit_repository=repositories.research_unit,
                contingent_repository=repositories.contingent,
            ),
        ),
    )
    contingent_value_service: Provider[ContingentValueService] = Factory(
        RepositoryContingentValueService, repository=repositories.contingent
    )
    contingent_phase_service: Provider[ContingentPhaseService] = Factory(
        RepositoryContingentPhaseService, repository=repositories.contingent
    )

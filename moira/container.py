from collections.abc import Callable
from datetime import datetime

from dependency_injector.containers import DeclarativeContainer, WiringConfiguration
from dependency_injector.providers import (
    Callable as ProviderCallable,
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
from moira.repositories.betreiberstandort import BetreiberStandortRepository
from moira.repositories.contingent import ContingentRepository
from moira.repositories.nbs import NBSRepository
from moira.repositories.nbs_contingent import NBSContingentRepository
from moira.repositories.org_unit import OrgUnitRepository
from moira.repositories.research_unit import ResearchUnitRepository
from moira.repositories.research_unit_to_betreiberstandort import (
    ResearchUnitToBetreiberStandortRepository,
)
from moira.repositories.resource import ResourceRepository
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
    nbs_repository: Provider[NBSRepository] = Factory(NBSRepository, session=session)
    betreiberstandort_repository: Provider[BetreiberStandortRepository] = Factory(
        BetreiberStandortRepository, session=session
    )
    org_unit_repository: Provider[OrgUnitRepository] = Factory(
        OrgUnitRepository, session=session
    )
    research_unit_repository: Provider[ResearchUnitRepository] = Factory(
        ResearchUnitRepository, session=session
    )
    research_unit_to_betreiberstandort_repository: Provider[
        ResearchUnitToBetreiberStandortRepository
    ] = Factory(ResearchUnitToBetreiberStandortRepository, session=session)

    resource_repository: Provider[ResourceRepository] = Factory(
        ResourceRepository, session=session
    )

    nbs_contingent_repository: Provider[NBSContingentRepository] = Factory(
        NBSContingentRepository, session=session
    )

    contingent_repository: Provider[ContingentRepository] = Factory(
        ContingentRepository, session=session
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
        repository=nbs_repository,
    )
    unit_access_service: Provider[UnitAccessService] = Factory(
        RepositoryUnitAccessService,
        nbs_access_service=nbs_access_service,
        nbs_repository=nbs_repository,
        org_unit_repository=org_unit_repository,
    )
    org_unit_validator: Provider[ValidationService[ParentValidation]] = Factory(
        CompositeValidationService,
        validators=List(
            Factory(ParentSelfReferenceValidator),
            Factory(ParentScopeValidator, repository=org_unit_repository),
            Factory(ParentCycleValidator, repository=org_unit_repository),
        ),
    )
    unit_short_code_validator: Provider[ValidationService[UnitShortCodeValidation]] = (
        Factory(
            CompositeValidationService,
            validators=List(
                Factory(
                    UnitShortCodeValidator,
                    org_unit_repository=org_unit_repository,
                    research_unit_repository=research_unit_repository,
                ),
            ),
        )
    )
    resource_access_service: Provider[ResourceAccessService] = Factory(
        RepositoryResourceAccessService,
        repository=betreiberstandort_repository,
        nbs_access_service=nbs_access_service,
    )
    resource_validator: Provider[ValidationService[ResourceValidation]] = Factory(
        CompositeValidationService,
        validators=List(
            Factory(ResourceShortCodeValidator, repository=resource_repository),
        ),
    )
    nbs_contingent_validator: Provider[ValidationService[NBSContingentValidation]] = (
        Factory(
            CompositeValidationService,
            validators=List(
                Factory(
                    NBSContingentNBSValidator, repository=betreiberstandort_repository
                ),
                Factory(NBSContingentResourceValidator, repository=resource_repository),
                Factory(
                    NBSContingentDistributionValidator, repository=contingent_repository
                ),
            ),
        )
    )
    contingent_unit_validator: Provider[ValidationService[ContingentValidation]] = (
        Factory(
            ContingentUnitValidator,
            org_unit_repository=org_unit_repository,
            research_unit_repository=research_unit_repository,
        )
    )
    contingent_validator: Provider[ValidationService[ContingentValidation]] = Factory(
        CompositeValidationService,
        validators=List(
            contingent_unit_validator,
            Factory(
                ContingentParentValidator,
                org_unit_repository=org_unit_repository,
                research_unit_repository=research_unit_repository,
                contingent_repository=contingent_repository,
            ),
        ),
    )
    contingent_value_service: Provider[ContingentValueService] = Factory(
        RepositoryContingentValueService, repository=contingent_repository
    )
    contingent_phase_service: Provider[ContingentPhaseService] = Factory(
        RepositoryContingentPhaseService, repository=contingent_repository
    )

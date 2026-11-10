from dependency_injector.containers import DeclarativeContainer, WiringConfiguration
from dependency_injector.providers import (
    Callable as ProviderCallable,
)
from dependency_injector.providers import (
    Container as NestedContainer,
)
from dependency_injector.providers import (
    Factory,
    List,
    Provider,
    Resource,
)
from starlette.requests import Request

from moira.db.container import Container as DatabaseContainer
from moira.repositories.container import Container as RepositoryContainer
from moira.schemas import User
from moira.services import (
    AuditLog,
    ContingentPhaseService,
    ContingentValueService,
    NBSAccessService,
    ResourceAccessService,
    UnitAccessService,
    ValidationService,
)
from moira.services.audit.file import FileAuditLog
from moira.services.audit.recorder import AuditTrail, actor_name
from moira.services.container import Container as ServiceContainer
from moira.services.contingent.repository import (
    RepositoryContingentPhaseService,
    RepositoryContingentValueService,
)
from moira.services.nbs_access.repository import RepositoryNBSAccessService
from moira.services.resource_access.repository import RepositoryResourceAccessService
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

    services: ServiceContainer = NestedContainer(ServiceContainer)

    request: Provider[Request] = services.request_store.provided.get.call()
    # Bind after request is defined so security also honors main-container overrides.
    services.request.override(request)
    current_user: Provider[User] = ProviderCallable(
        lambda security: security.get_user(), security=services.security
    )

    audit_log: Provider[AuditLog] = Resource(
        FileAuditLog,
        path=services.settings.provided.get.call(env="AUDIT_LOG_PATH"),
    )
    audit_trail: Provider[AuditTrail] = Factory(
        AuditTrail,
        log=audit_log,
        actor=ProviderCallable(actor_name, get_user=current_user.provider),
        clock=services.clock,
    )
    db: DatabaseContainer = NestedContainer(
        DatabaseContainer,
        url=services.settings.provided.get.call(env="DATABASE_URL"),
        audit_trail=audit_trail,
    )

    repositories: RepositoryContainer = NestedContainer(
        RepositoryContainer, session=db.session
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

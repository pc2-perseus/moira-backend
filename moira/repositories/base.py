from abc import ABC, abstractmethod

from sqlmodel import Session, SQLModel


class Repository[T: SQLModel](ABC):
    def __init__(self, session: Session, model: type[T]):
        self.session = session
        self.model = model

    def find(self, id: int) -> T | None:
        return self.session.get(self.model, id)

    def save(self, entity: T) -> T:
        self.session.add(entity)
        self.session.commit()
        self.session.refresh(entity)
        return entity

    @abstractmethod
    def find_by(self) -> list[T]:
        """Return matching records; implementations declare optional keyword filters."""

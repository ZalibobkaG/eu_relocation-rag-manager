from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Vacancy(Base):
    """Вакансия работодателя-партнёра. Агент ищет по ней обычным SQL-запросом, без векторов."""

    __tablename__ = "vacancies"

    id: Mapped[int] = mapped_column(primary_key=True)
    country: Mapped[str]  # код страны, как в chunks.country: de, pl, ...
    city: Mapped[str]
    profession: Mapped[str]
    employer: Mapped[str]
    salary_eur: Mapped[int]  # в месяц до вычета налогов
    housing: Mapped[str]  # «предоставляется», «компенсация 200 EUR», «нет»
    requirements: Mapped[str] = mapped_column(Text)
    is_open: Mapped[bool]

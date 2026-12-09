from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.vacancy import Vacancy


async def search_open_vacancies(session: AsyncSession, country: str | None, profession: str | None) -> list[Vacancy]:
    stmt = select(Vacancy).where(Vacancy.is_open).order_by(Vacancy.country, Vacancy.salary_eur.desc())
    if country:
        stmt = stmt.where(Vacancy.country == country)
    if profession:
        # ILIKE: «сварщик» находит «Сварщик», «водитель фуры» — «Водитель фуры (CE)»
        stmt = stmt.where(Vacancy.profession.ilike(f"%{profession}%"))
    return list(await session.scalars(stmt))

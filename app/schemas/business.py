from pydantic import BaseModel, Field

from app.schemas.search import Country


class VacancySearchInput(BaseModel):
    """Аргументы инструмента search_vacancies, которые заполняет агент."""

    country: Country | None = Field(description="Страна вакансии: de, pl, lt, nl, fr, gr, gb. null — все страны")
    profession: str | None = Field(description="Профессия одним-двумя словами в именительном падеже: «сварщик», «водитель фуры». null — все профессии")


class StatedDetailsInput(BaseModel):
    """Аргументы инструмента save_client_details: то, что клиент сам написал в чате."""

    full_name: str = Field(description="ФИО клиента так, как он его написал")
    phone: str | None = Field(description="Телефон клиента так, как он его написал, например +7 700 123 45 67. null, если не написал")

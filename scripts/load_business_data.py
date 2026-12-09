"""Загружает выдуманные вакансии, клиентов и платежи из data/business/*.yaml. Старые записи этих таблиц удаляются.

Запуск: docker compose run --rm api python -m scripts.load_business_data
"""
import asyncio
from pathlib import Path

import yaml
from sqlalchemy import delete

from app.core.config import settings
from app.core.db import session_factory
from app.models.client import Client, Payment
from app.models.vacancy import Vacancy

BUSINESS_DIR = Path("data/business")


async def main():
    vacancies = yaml.safe_load((BUSINESS_DIR / "vacancies.yaml").read_text(encoding="utf-8"))
    clients = yaml.safe_load((BUSINESS_DIR / "clients.yaml").read_text(encoding="utf-8"))
    if settings.demo_client_phone:
        clients[0]["phone"] = settings.demo_client_phone

    async with session_factory() as session:
        await session.execute(delete(Vacancy))
        # payments удаляются каскадом
        await session.execute(delete(Client))
        session.add_all(Vacancy(**vacancy) for vacancy in vacancies)
        for client in clients:
            session.add(Client(
                full_name=client["full_name"],
                phone=client["phone"],
                payments=[Payment(**payment) for payment in client["payments"]],
            ))
        await session.commit()
    print(f"Вакансий: {len(vacancies)}, клиентов: {len(clients)}")


if __name__ == "__main__":
    asyncio.run(main())

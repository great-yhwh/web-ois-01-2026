import asyncio
import os
import httpx

API_URL = os.getenv("API_URL", "http://localhost:8000")


async def book_room(client: httpx.AsyncClient, index: int):
    payload = {
        "title": f"Конкурентное мероприятие {index}",
        "description": "Тест гонки за аудиторию",
        "club_id": 1,
        "room_id": 1,
        "starts_at": "2026-11-28T14:00:00+07:00",
        "ends_at": "2026-11-28T16:00:00+07:00",
        "capacity": 20,
    }
    try:
        response = await client.post(f"{API_URL}/api/events", json=payload)
        print(f"Запрос {index}: Код={response.status_code}, Ответ={response.text}")
    except Exception as exc:
        print(f"Запрос {index} завершился ошибкой: {exc}")


async def main():
    print(f"Запуск 3 одновременных запросов на бронирование аудитории 1...")
    async with httpx.AsyncClient(timeout=10.0) as client:
        tasks = [book_room(client, i) for i in range(1, 4)]
        await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())
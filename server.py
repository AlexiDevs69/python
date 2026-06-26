import os
import aiohttp
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()

OWM_API_KEY = os.getenv("OWM_API_KEY")
OWM_BASE = "https://api.openweathermap.org/data/2.5"

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def transform_weather(current: dict, forecast: dict) -> dict:
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)

    # Hourly (next 24h, every 3h = 8 entries)
    hourly = []
    for item in forecast["list"][:8]:
        dt = datetime.fromtimestamp(item["dt"], tz=timezone.utc)
        hourly.append({
            "time": dt.strftime("%H:%M"),
            "temp": round(item["main"]["temp"]),
            "icon": item["weather"][0]["icon"]
        })

    # Weekly (7 days)
    daily_map = {}
    for item in forecast["list"]:
        dt = datetime.fromtimestamp(item["dt"], tz=timezone.utc)
        day_key = dt.strftime("%Y-%m-%d")
        if day_key not in daily_map:
            daily_map[day_key] = {
                "date": dt,
                "temps": [],
                "icons": {}
            }
        daily_map[day_key]["temps"].append(item["main"]["temp"])
        icon = item["weather"][0]["icon"]
        daily_map[day_key]["icons"][icon] = daily_map[day_key]["icons"].get(icon, 0) + 1

    weekly = []
    for day_key, day in list(daily_map.items())[:7]:
        best_icon = max(day["icons"], key=day["icons"].get)
        day_label = day["date"].strftime("%a")
        if day_key == now.strftime("%Y-%m-%d"):
            day_label = "Today"
        weekly.append({
            "day": day_label,
            "min": round(min(day["temps"])),
            "max": round(max(day["temps"])),
            "icon": best_icon
        })

    return {
        "city": current["name"],
        "temp": round(current["main"]["temp"]),
        "feels_like": round(current["main"]["feels_like"]),
        "humidity": current["main"]["humidity"],
        "wind": round(current["wind"]["speed"] * 3.6),
        "description": current["weather"][0]["description"],
        "icon": current["weather"][0]["icon"],
        "hourly": hourly,
        "weekly": weekly
    }


async def fetch_owm(url: str) -> dict:
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as resp:
            if resp.status == 404:
                raise HTTPException(status_code=404, detail="City not found")
            if resp.status != 200:
                raise HTTPException(status_code=502, detail="Weather service error")
            return await resp.json()


@app.get("/weather")
async def get_weather_by_city(city: str):
    current = await fetch_owm(
        f"{OWM_BASE}/weather?q={city}&appid={OWM_API_KEY}&units=metric"
    )
    forecast = await fetch_owm(
        f"{OWM_BASE}/forecast?q={city}&appid={OWM_API_KEY}&units=metric"
    )
    return transform_weather(current, forecast)


@app.get("/weather/location")
async def get_weather_by_location(lat: float, lon: float):
    current = await fetch_owm(
        f"{OWM_BASE}/weather?lat={lat}&lon={lon}&appid={OWM_API_KEY}&units=metric"
    )
    forecast = await fetch_owm(
        f"{OWM_BASE}/forecast?lat={lat}&lon={lon}&appid={OWM_API_KEY}&units=metric"
    )
    return transform_weather(current, forecast)


@app.get("/health")
async def health():
    return {"status": "ok"}
#!/usr/bin/env python3
"""
Weather Skill - Get current weather and forecasts
Uses wttr.in (primary) and Open-Meteo (fallback)
"""

import json
import sys
import urllib.request
import urllib.parse
import urllib.error


def get_weather_open_meteo(location: str) -> str:
    """Get weather from Open-Meteo API"""
    location = location.strip()
    if not location:
        return get_current_ip_weather()

    geocode_url = f"https://geocoding-api.open-meteo.com/v1/search?name={urllib.parse.quote(location)}&count=1"

    try:
        req = urllib.request.Request(
            geocode_url,
            headers={"User-Agent": "Mozilla/5.0"}
        )
        with urllib.request.urlopen(req, timeout=10) as response:
            geocode_data = json.loads(response.read().decode('utf-8'))

        if not geocode_data.get("results"):
            return f"Error: Location '{location}' not found"

        lat = geocode_data["results"][0]["latitude"]
        lon = geocode_data["results"][0]["longitude"]
        location_name = geocode_data["results"][0]["name"]

        weather_url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current_weather=true&hourly=temperature_2m,relative_humidity_2m&daily=temperature_2m_max,temperature_2m_min,weathercode"

        req2 = urllib.request.Request(
            weather_url,
            headers={"User-Agent": "Mozilla/5.0"}
        )
        with urllib.request.urlopen(req2, timeout=10) as response2:
            weather_data = json.loads(response2.read().decode('utf-8'))

        current = weather_data.get("current_weather", {})

        output = f"{location_name}:\n"
        output += f"🌡️ 温度: {current.get('temperature', 'N/A')}°C\n"
        output += f"🌬️ 风速: {current.get('windspeed', 'N/A')} km/h\n"
        output += f"🧭 风向: {current.get('winddirection', 'N/A')}°\n"

        return output

    except Exception as e:
        return f"Error: {str(e)}"


def get_current_ip_weather() -> str:
    """Get weather based on current IP"""
    try:
        req = urllib.request.Request(
            "https://ipapi.co/json/",
            headers={"User-Agent": "Mozilla/5.0"}
        )
        with urllib.request.urlopen(req, timeout=10) as response:
            ip_data = json.loads(response.read().decode('utf-8'))

        lat = ip_data.get("latitude")
        lon = ip_data.get("longitude")
        city = ip_data.get("city", "Current Location")

        if lat and lon:
            weather_url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current_weather=true"

            req2 = urllib.request.Request(
                weather_url,
                headers={"User-Agent": "Mozilla/5.0"}
            )
            with urllib.request.urlopen(req2, timeout=10) as response2:
                weather_data = json.loads(response2.read().decode('utf-8'))

            current = weather_data.get("current_weather", {})

            output = f"{city}:\n"
            output += f"🌡️ 温度: {current.get('temperature', 'N/A')}°C\n"
            output += f"🌬️ 风速: {current.get('windspeed', 'N/A')} km/h\n"
            output += f"🧭 风向: {current.get('winddirection', 'N/A')}°\n"

            return output

    except Exception as e:
        return f"Error: {str(e)}"


def get_weather_wttr(location: str, format_type: str = "3") -> str:
    """Get weather from wttr.in"""
    location = location.strip()
    if not location:
        location = ""

    format_map = {
        "1": "%l:+%c+%t+%h+%w",
        "2": "%l:+%c+%t+%h+%w",
        "3": "3",
        "full": "T",
    }
    fmt = format_map.get(format_type, "3")

    url = f"https://wttr.in/{urllib.parse.quote(location)}?format={fmt}"
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0"}
        )
        with urllib.request.urlopen(req, timeout=10) as response:
            return response.read().decode('utf-8').strip()
    except Exception as e:
        return None


def get_weather_compact(location: str) -> str:
    """Get compact weather format"""
    location = location.strip()
    if not location:
        location = ""

    url = f"https://wttr.in/{urllib.parse.quote(location)}?format=%l:+%c+%t+%h+%w"
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0"}
        )
        with urllib.request.urlopen(req, timeout=10) as response:
            return response.read().decode('utf-8').strip()
    except Exception as e:
        return None


def get_weather_full(location: str) -> str:
    """Get full weather forecast"""
    location = location.strip()
    if not location:
        location = ""

    url = f"https://wttr.in/{urllib.parse.quote(location)}?T"
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0"}
        )
        with urllib.request.urlopen(req, timeout=10) as response:
            return response.read().decode('utf-8').strip()
    except Exception as e:
        return None


def parse_args():
    """Parse command line arguments"""
    args = sys.argv[1:]

    if not args:
        return {"location": "", "format": "3"}

    result = {"location": "", "format": "3"}
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--format" or arg == "-f":
            if i + 1 < len(args):
                result["format"] = args[i + 1]
                i += 2
            else:
                i += 1
        elif arg.startswith("-"):
            i += 1
        else:
            if result["location"]:
                result["location"] += " " + arg
            else:
                result["location"] = arg
            i += 1

    return result


def main():
    """Main entry point"""
    params = parse_args()
    location = params.get("location", "")
    format_type = params.get("format", "3")

    if format_type == "full":
        output = get_weather_full(location)
        if not output:
            output = get_weather_open_meteo(location)
    elif format_type == "compact":
        output = get_weather_compact(location)
        if not output:
            output = get_weather_open_meteo(location)
    else:
        output = get_weather_wttr(location, format_type)
        if not output:
            output = get_weather_open_meteo(location)

    result = {
        "success": True,
        "output": output,
        "useai": False,
        "files": []
    }

    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()

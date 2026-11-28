import io
import json
import urllib.parse
from server import (
    calculate_cpcb_aqi,
    clean_city_name,
    parse_coordinates,
    get_live_or_fallback_air_data,
    call_gemini_advisory,
    VayuMitraHandler
)

def test_unit_logic():
    print("=== TEST 1: CPCB AQI Calculation ===")
    aqi_res = calculate_cpcb_aqi(242.8, 418.0)
    print("PM2.5=242.8, PM10=418.0 -> AQI:", aqi_res["aqi"], "Category:", aqi_res["category"])
    assert aqi_res["aqi"] == 395
    assert aqi_res["category"] == "Very Poor"
    assert "WHO" in aqi_res["who_multiple_pm25"]

    print("\n=== TEST 2: City Cleaning & Coordinate Parsing ===")
    # Test cleaning repetitive station suffixes
    assert clean_city_name("Gantok Central Spcb Monitoring Station Central SPCB Monitoring Station") == "Gangtok"
    assert clean_city_name("Anand Vihar, Delhi - DPCC") == "Anand Vihar"
    assert clean_city_name("Mumbai BKC, Maharashtra") == "Mumbai Bkc"
    print("clean_city_name tests passed successfully!")

    # Format: lon,lat
    lat, lon = parse_coordinates("77.3152,28.6508")
    print("Parsed '77.3152,28.6508' (lon,lat) -> lat:", lat, "lon:", lon)
    assert abs(lat - 28.6508) < 0.001
    assert abs(lon - 77.3152) < 0.001

    # Format: lat,lon
    lat2, lon2 = parse_coordinates("28.6508,77.3152")
    assert abs(lat2 - 28.6508) < 0.001

    # City Name Parsing including Gangtok / Gantok
    lat_gt, lon_gt = parse_coordinates("Gantok Central Spcb Monitoring Station Central SPCB Monitoring Station")
    print("Parsed 'Gantok Central Spcb...' -> lat:", lat_gt, "lon:", lon_gt)
    assert abs(lat_gt - 27.3389) < 0.01
    assert abs(lon_gt - 88.6065) < 0.01

    lat_mum, lon_mum = parse_coordinates("Mumbai")
    assert abs(lat_mum - 19.0760) < 0.01

    lat_blr, lon_blr = parse_coordinates("Bengaluru")
    assert abs(lat_blr - 12.9716) < 0.01

    print("\n=== TEST 3: Himalayan & Hill Stations (Gangtok, Shimla, etc.) ===")
    gangtok_data = get_live_or_fallback_air_data(lat_gt, lon_gt, custom_city="Gantok Central Spcb Monitoring Station Central SPCB Monitoring Station")
    print("Gangtok Station Name:", gangtok_data["station"]["name"])
    print("Gangtok City:", gangtok_data["station"]["city"])
    print("Gangtok PM2.5:", gangtok_data["pollutants"]["pm25"], "PM10:", gangtok_data["pollutants"]["pm10"])
    print("Gangtok AQI:", gangtok_data["aqi"]["aqi"], "Category:", gangtok_data["aqi"]["category"])
    print("Gangtok Weather:", gangtok_data["weather"]["wind"], "|", gangtok_data["weather"]["temperature"])
    print("Gangtok Notice:", gangtok_data["weather"]["notice"])
    print("Gangtok Transit:", gangtok_data["transit_directive"]["title"])
    print("Gangtok Stations:", [s["name"] for s in gangtok_data["nearby_stations"]])

    # Assertions for Gangtok: Must be CLEAN Alpine Air ("Good" category), NOT 358 Very Poor!
    assert "Central SPCB Monitoring Station Central SPCB" not in gangtok_data["station"]["name"]
    assert gangtok_data["station"]["city"] == "Gangtok"
    assert gangtok_data["aqi"]["category"] == "Good"
    assert gangtok_data["aqi"]["aqi"] <= 50
    assert gangtok_data["pollutants"]["pm25"] <= 30.0
    assert "Alpine" in gangtok_data["weather"]["wind"] or "Breeze" in gangtok_data["weather"]["wind"]
    assert "Himalayan" in gangtok_data["weather"]["notice"] or "mountain" in gangtok_data["weather"]["notice"].lower()
    assert all("Gangtok" in s["name"] for s in gangtok_data["nearby_stations"])
    assert not any("Anand Vihar" in s["name"] for s in gangtok_data["nearby_stations"])

    # Test Shimla
    shimla_data = get_live_or_fallback_air_data(31.1048, 77.1734, custom_city="Shimla")
    assert shimla_data["station"]["city"] == "Shimla"
    assert shimla_data["aqi"]["category"] == "Good"
    assert shimla_data["aqi"]["aqi"] <= 50

    print("\n=== TEST 3B: Multi-City Specific Data Verification (Mumbai, Bengaluru, Pune) ===")
    # Mumbai
    mumbai_data = get_live_or_fallback_air_data(19.0760, 72.8777, custom_city="Mumbai")
    assert "Mumbai" in mumbai_data["station"]["city"]
    assert "Metro" in mumbai_data["transit_directive"]["title"]
    assert any("BKC" in s["name"] or "Worli" in s["name"] for s in mumbai_data["nearby_stations"])

    # Bengaluru
    blr_data = get_live_or_fallback_air_data(12.9716, 77.5946, custom_city="Bengaluru")
    assert "Bengaluru" in blr_data["station"]["city"]
    assert "Namma Metro" in blr_data["transit_directive"]["title"]

    # Pune
    pune_data = get_live_or_fallback_air_data(18.5204, 73.8567, custom_city="Pune")
    assert "Pune" in pune_data["station"]["city"]
    assert "Pune" in pune_data["transit_directive"]["title"]

    print("\n=== TEST 3C: Multi-Provider Verification ===")
    assert "providers_available" in gangtok_data
    assert "open_meteo" in gangtok_data["providers_available"]
    assert "waqi_token_configured" in gangtok_data["providers_available"]
    print("Multi-provider availability:", gangtok_data["providers_available"])

    from server import OpenMeteoClient, WaqiClient
    om = OpenMeteoClient()
    wq = WaqiClient()
    assert hasattr(om, "fetch_live_air_quality")
    assert hasattr(om, "fetch_live_weather")
    assert hasattr(wq, "fetch_city_feed")
    print("OpenMeteoClient and WaqiClient verified.")

    print("\n=== TEST 4: Gemini Advisory Engine for Good Air (Gangtok) ===")
    advisor_gt = call_gemini_advisory("Can Kabir play outside?", gangtok_data)
    print("Live AI active:", advisor_gt["live"])
    print("Gangtok Advisory excerpt:", advisor_gt["response"][:180], "...")
    assert "safe" in advisor_gt["response"].lower() or "outdoor" in advisor_gt["response"].lower()

    print("\n=== ALL UNIT LOGIC TESTS PASSED ===")

if __name__ == "__main__":
    test_unit_logic()

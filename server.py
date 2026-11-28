#!/usr/bin/env python3
"""
VayuMitra Sanctuary Backend Server
Multi-Provider Atmospheric Intelligence Engine:
1. Open-Meteo Air Quality & Weather API (100% Free, Zero-Key Required, Global CAMS & Ground Assimilation)
2. WAQI / aqicn.org (World Air Quality Index, Direct CPCB Ground Sensor Stations via free token)
3. data.gov.in (CPCB Real-time Air Quality Index API, Resource ID: 3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69)
4. Calibrated High-Fidelity Regional Atmospheric Simulation (Offline Fallback)
"""

import os
import sys
import re
import json
import time
import math
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import requests

# Try to load python-dotenv
try:
    from dotenv import load_dotenv, set_key
    load_dotenv()
except ImportError:
    def load_dotenv():
        env_path = os.path.join(os.path.dirname(__file__), ".env")
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        os.environ.setdefault(k.strip(), v.strip())
    load_dotenv()
    def set_key(dotenv_path, key, value):
        lines = []
        found = False
        if os.path.exists(dotenv_path):
            with open(dotenv_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
        new_lines = []
        for line in lines:
            if line.strip().startswith(f"{key}="):
                new_lines.append(f"{key}={value}\n")
                found = True
            else:
                new_lines.append(line)
        if not found:
            new_lines.append(f"{key}={value}\n")
        with open(dotenv_path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)

# Constants & Configuration
DEFAULT_PORT = int(os.environ.get("PORT", 8000))
DATA_GOV_IN_BASE_URL = "https://api.data.gov.in/resource/3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"
RESOURCE_ID = "3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

# In-memory cache for API requests (key: cache_key, value: (timestamp, data))
CACHE = {}
CACHE_TTL = 180  # 3 minutes

def clean_city_name(raw_name):
    """
    Cleans up redundant station suffixes, commas, and normalizes city names & aliases.
    Prevents repeated station titles like 'Gantok Central Spcb Monitoring Station Central SPCB Monitoring Station'.
    """
    if not raw_name:
        return "Delhi"
    name = str(raw_name).strip()
    # Remove station phrases and suffixes
    patterns_to_remove = [
        r"Central\s+SPCB\s+Monitoring\s+Station",
        r"SPCB\s+Monitoring\s+Station",
        r"Monitoring\s+Station",
        r"Central\s+Station",
        r"SPCB\s+Station",
        r"DPCC\s+Station",
        r"Station",
        r"-\s*[A-Z]+PCB.*",
        r",\s*.*"
    ]
    for p in patterns_to_remove:
        name = re.sub(p, "", name, flags=re.IGNORECASE)
    cleaned = name.strip().title()

    # Common aliases & misspellings
    alias_map = {
        "Gantok": "Gangtok",
        "Gangtok": "Gangtok",
        "Bangalore": "Bengaluru",
        "Banglore": "Bengaluru",
        "Calcutta": "Kolkata",
        "Bombay": "Mumbai",
        "Gurgon": "Gurugram",
        "Gurgaon": "Gurugram",
        "Simla": "Shimla",
        "Darjiling": "Darjeeling",
        "Banaras": "Varanasi",
        "Benares": "Varanasi",
        "Baroda": "Vadodara",
        "Trivandrum": "Thiruvananthapuram",
        "Cochin": "Kochi",
        "Pondicherry": "Puducherry"
    }
    return alias_map.get(cleaned, cleaned)

# Comprehensive geographic database of Indian cities & coordinates
KNOWN_LOCATIONS = {
    # Sikkim & Himalayan Hill Stations (Pristine air sanctuaries)
    "gangtok": (27.3389, 88.6065, "Gangtok", "Sikkim"),
    "gantok": (27.3389, 88.6065, "Gangtok", "Sikkim"),
    "darjeeling": (27.0410, 88.2663, "Darjeeling", "West Bengal"),
    "kalimpong": (27.0594, 88.4695, "Kalimpong", "West Bengal"),
    "shimla": (31.1048, 77.1734, "Shimla", "Himachal Pradesh"),
    "simla": (31.1048, 77.1734, "Shimla", "Himachal Pradesh"),
    "manali": (32.2432, 77.1892, "Manali", "Himachal Pradesh"),
    "dharamshala": (32.2190, 76.3234, "Dharamshala", "Himachal Pradesh"),
    "kullu": (31.9579, 77.1095, "Kullu", "Himachal Pradesh"),
    "leh": (34.1526, 77.5771, "Leh", "Ladakh"),
    "ladakh": (34.1526, 77.5771, "Leh", "Ladakh"),
    "srinagar": (34.0837, 74.7973, "Srinagar", "Jammu & Kashmir"),
    "jammu": (32.7266, 74.8570, "Jammu", "Jammu & Kashmir"),
    "dehradun": (30.3165, 78.0322, "Dehradun", "Uttarakhand"),
    "mussoorie": (30.4598, 78.0644, "Mussoorie", "Uttarakhand"),
    "nainital": (29.3919, 79.4542, "Nainital", "Uttarakhand"),
    "rishikesh": (30.0869, 78.2676, "Rishikesh", "Uttarakhand"),
    "shillong": (25.5788, 91.8933, "Shillong", "Meghalaya"),
    "aizawl": (23.7271, 92.7176, "Aizawl", "Mizoram"),
    "kohima": (25.6751, 94.1086, "Kohima", "Nagaland"),
    "imphal": (24.8170, 93.9368, "Imphal", "Manipur"),
    "agartala": (23.8315, 91.2868, "Agartala", "Tripura"),
    "itanagar": (27.0844, 93.6053, "Itanagar", "Arunachal Pradesh"),
    "ooty": (11.4102, 76.6950, "Ooty", "Tamil Nadu"),
    "kodaikanal": (10.2381, 77.4892, "Kodaikanal", "Tamil Nadu"),
    "munnar": (10.0889, 77.0595, "Munnar", "Kerala"),
    "coorg": (12.4244, 75.7382, "Coorg", "Karnataka"),
    "madikeri": (12.4244, 75.7382, "Coorg", "Karnataka"),

    # Delhi & NCR
    "delhi": (28.6508, 77.3152, "Delhi", "Delhi"),
    "new delhi": (28.6139, 77.2090, "Delhi", "Delhi"),
    "anand vihar": (28.6508, 77.3152, "Delhi", "Delhi"),
    "ito": (28.6318, 77.2489, "Delhi", "Delhi"),
    "lodhi road": (28.5888, 77.2215, "Delhi", "Delhi"),
    "rohini": (28.7495, 77.0565, "Delhi", "Delhi"),
    "dwarka": (28.5823, 77.0500, "Delhi", "Delhi"),
    "noida": (28.6245, 77.3639, "Noida", "Uttar Pradesh"),
    "sector 62": (28.6245, 77.3639, "Noida", "Uttar Pradesh"),
    "greater noida": (28.4744, 77.5040, "Greater Noida", "Uttar Pradesh"),
    "gurgaon": (28.4595, 77.0266, "Gurugram", "Haryana"),
    "gurugram": (28.4595, 77.0266, "Gurugram", "Haryana"),
    "ghaziabad": (28.6692, 77.3820, "Ghaziabad", "Uttar Pradesh"),
    "vasundhara": (28.6692, 77.3820, "Ghaziabad", "Uttar Pradesh"),
    "faridabad": (28.4089, 77.3178, "Faridabad", "Haryana"),

    # West & Central India
    "mumbai": (19.0760, 72.8777, "Mumbai", "Maharashtra"),
    "bombay": (19.0760, 72.8777, "Mumbai", "Maharashtra"),
    "bkc": (19.0657, 72.8687, "Mumbai", "Maharashtra"),
    "bandra": (19.0596, 72.8295, "Mumbai", "Maharashtra"),
    "worli": (19.0178, 72.8178, "Mumbai", "Maharashtra"),
    "colaba": (18.9067, 72.8147, "Mumbai", "Maharashtra"),
    "navi mumbai": (19.0330, 73.0297, "Navi Mumbai", "Maharashtra"),
    "thane": (19.2183, 72.9781, "Thane", "Maharashtra"),
    "pune": (18.5204, 73.8567, "Pune", "Maharashtra"),
    "nagpur": (21.1458, 79.0882, "Nagpur", "Maharashtra"),
    "nashik": (19.9975, 73.7898, "Nashik", "Maharashtra"),
    "ahmedabad": (23.0225, 72.5714, "Ahmedabad", "Gujarat"),
    "surat": (21.1702, 72.8311, "Surat", "Gujarat"),
    "vadodara": (22.3072, 73.1812, "Vadodara", "Gujarat"),
    "rajkot": (22.3039, 70.8022, "Rajkot", "Gujarat"),
    "indore": (22.7196, 75.8577, "Indore", "Madhya Pradesh"),
    "bhopal": (23.2599, 77.4126, "Bhopal", "Madhya Pradesh"),
    "gwalior": (26.2183, 78.1828, "Gwalior", "Madhya Pradesh"),
    "jabalpur": (23.1815, 79.9864, "Jabalpur", "Madhya Pradesh"),
    "raipur": (21.2514, 81.6296, "Raipur", "Chhattisgarh"),

    # South India
    "bengaluru": (12.9716, 77.5946, "Bengaluru", "Karnataka"),
    "bangalore": (12.9716, 77.5946, "Bengaluru", "Karnataka"),
    "whitefield": (12.9698, 77.7500, "Bengaluru", "Karnataka"),
    "mysuru": (12.2958, 76.6394, "Mysuru", "Karnataka"),
    "mysore": (12.2958, 76.6394, "Mysuru", "Karnataka"),
    "hyderabad": (17.3850, 78.4867, "Hyderabad", "Telangana"),
    "secunderabad": (17.4399, 78.4983, "Hyderabad", "Telangana"),
    "chennai": (13.0827, 80.2707, "Chennai", "Tamil Nadu"),
    "madras": (13.0827, 80.2707, "Chennai", "Tamil Nadu"),
    "coimbatore": (11.0168, 76.9558, "Coimbatore", "Tamil Nadu"),
    "madurai": (9.9252, 78.1198, "Madurai", "Tamil Nadu"),
    "kochi": (9.9312, 76.2673, "Kochi", "Kerala"),
    "cochin": (9.9312, 76.2673, "Kochi", "Kerala"),
    "thiruvananthapuram": (8.5241, 76.9366, "Thiruvananthapuram", "Kerala"),
    "visakhapatnam": (17.6868, 83.2185, "Visakhapatnam", "Andhra Pradesh"),
    "vijayawada": (16.5062, 80.6480, "Vijayawada", "Andhra Pradesh"),

    # East & North-East India
    "kolkata": (22.5726, 88.3639, "Kolkata", "West Bengal"),
    "calcutta": (22.5726, 88.3639, "Kolkata", "West Bengal"),
    "ballygunge": (22.5280, 88.3650, "Kolkata", "West Bengal"),
    "howrah": (22.5958, 88.2636, "Howrah", "West Bengal"),
    "patna": (25.5941, 85.1376, "Patna", "Bihar"),
    "gaya": (24.7955, 85.0002, "Gaya", "Bihar"),
    "ranchi": (23.3441, 85.3096, "Ranchi", "Jharkhand"),
    "jamshedpur": (22.8046, 86.2029, "Jamshedpur", "Jharkhand"),
    "bhubaneswar": (20.2961, 85.8245, "Bhubaneswar", "Odisha"),
    "cuttack": (20.4625, 85.8828, "Cuttack", "Odisha"),
    "guwahati": (26.1445, 91.7362, "Guwahati", "Assam"),

    # North India
    "lucknow": (26.8467, 80.9462, "Lucknow", "Uttar Pradesh"),
    "kanpur": (26.4499, 80.3319, "Kanpur", "Uttar Pradesh"),
    "varanasi": (25.3176, 82.9739, "Varanasi", "Uttar Pradesh"),
    "agra": (27.1767, 78.0081, "Agra", "Uttar Pradesh"),
    "prayagraj": (25.4358, 81.8463, "Prayagraj", "Uttar Pradesh"),
    "meerut": (28.9845, 77.7064, "Meerut", "Uttar Pradesh"),
    "bareilly": (28.3670, 79.4304, "Bareilly", "Uttar Pradesh"),
    "jaipur": (26.9124, 75.7873, "Jaipur", "Rajasthan"),
    "jodhpur": (26.2389, 73.0243, "Jodhpur", "Rajasthan"),
    "udaipur": (24.5854, 73.7125, "Udaipur", "Rajasthan"),
    "kota": (25.2138, 75.8648, "Kota", "Rajasthan"),
    "chandigarh": (30.7333, 76.7794, "Chandigarh", "Chandigarh"),
    "ludhiana": (30.9010, 75.8573, "Ludhiana", "Punjab"),
    "amritsar": (31.6340, 74.8723, "Amritsar", "Punjab"),
    "jalandhar": (31.3260, 75.5762, "Jalandhar", "Punjab")
}

# Detailed profiles for major Indian cities with authentic atmospheric conditions
CITY_PROFILES = {
    "Gangtok": {
        "city": "Gangtok",
        "state": "Sikkim",
        "region_tag": "v2.5 · Sikkim (SK)",
        "emergency_level": "Pristine Air Sanctuary (Good)",
        "station_name": "Zero Point, Gangtok - SPCB Sikkim",
        "station_id": "gangtok_zeropoint",
        "lat": 27.3389,
        "lon": 88.6065,
        "fallback_pm25": 18.2,
        "fallback_pm10": 34.0,
        "fallback_no2": 8.5,
        "fallback_o3": 14.2,
        "wind": "11 km/h Alpine Valley Breeze",
        "temp": "12°C Crisp Alpine",
        "humidity": "62% Mountain Mist",
        "notice": "Pristine Himalayan atmospheric conditions across Gangtok and Kanchenjunga foothills. Unrestricted vertical air dispersion.",
        "transit": {
            "title": "Enjoy Clean Himalayan Air & Walking Promenades",
            "desc": "Air quality in Gangtok is in the CPCB 'Good' sanctuary category. Ideal conditions for outdoor morning walks along MG Marg and Ridge Park for elders and children."
        },
        "synopsis": {
            "overview": "Himalayan alpine topography and zero heavy industrial combustion maintain exceptional air purity in Gangtok (18.2 µg/m³ PM2.5, AQI 32). Pristine breathing environment for Kabir and Dadi.",
            "soot_desc": "Zero severe particulate accumulation in Gangtok alpine basin"
        },
        "stations": [
            {"id": "gt_zeropoint", "name": "Zero Point, Gangtok - SPCB Sikkim", "locality": "Ridge Corridor", "distance_km": 0.8, "aqi": 32, "category": "Good", "latitude": 27.3389, "longitude": 88.6065},
            {"id": "gt_mgmarg", "name": "MG Marg Promenade, Gangtok", "locality": "Pedestrian Sanctuary", "distance_km": 1.2, "aqi": 28, "category": "Good", "latitude": 27.3315, "longitude": 88.6130},
            {"id": "gt_tadong", "name": "Tadong, Gangtok - SPCB Sikkim", "locality": "Lower Valley", "distance_km": 4.5, "aqi": 42, "category": "Good", "latitude": 27.3150, "longitude": 88.6010},
            {"id": "gt_deorali", "name": "Deorali, Gangtok - SPCB Sikkim", "locality": "Transit Hub", "distance_km": 2.8, "aqi": 38, "category": "Good", "latitude": 27.3220, "longitude": 88.6080}
        ]
    },
    "Delhi": {
        "city": "Delhi",
        "state": "Delhi",
        "region_tag": "v2.5 · NCR",
        "emergency_level": "GRAP Stage-IV Active",
        "station_name": "Anand Vihar, Delhi - DPCC",
        "station_id": "delhi_anand_vihar",
        "lat": 28.6508,
        "lon": 77.3152,
        "fallback_pm25": 242.8,
        "fallback_pm10": 418.0,
        "fallback_no2": 84.5,
        "fallback_o3": 32.1,
        "wind": "4 km/h Calm ENE",
        "temp": "14°C Chilled",
        "humidity": "82% Inversion Trap",
        "notice": "Low-level temperature boundary trap trapping heavy soot over Yamuna Basin until 11:30 AM IST. Mandatory indoor air scrubbing advised.",
        "transit": {
            "title": "Shift Transit to Delhi Metro Blue Line",
            "desc": "Bypass Anand Vihar flyover & Vikas Marg diesel stagnation. Board between 9:45 AM – 10:30 AM after temperature inversion lift. Keep Kabir indoors away from morning bus stops."
        },
        "synopsis": {
            "overview": "A stable cold layer at 14°C combined with calm wind (4 km/h) is trapping heavy vehicular soot from Ghazipur border and ISBT terminal near breathing height (242.8 µg/m³ PM2.5). Natural atmospheric dispersion won't initiate until 11:30 AM.",
            "soot_desc": "Kept off local Anand Vihar colony air"
        },
        "stations": [
            {"id": "delhi_anand_vihar", "name": "Anand Vihar, Delhi - DPCC", "locality": "East Delhi Traffic Hub", "distance_km": 1.2, "aqi": 384, "category": "Severe", "latitude": 28.6508, "longitude": 77.3152},
            {"id": "noida_sec62", "name": "Sector-62, Noida - UPPCB", "locality": "Border Industrial Belt", "distance_km": 4.8, "aqi": 395, "category": "Severe", "latitude": 28.6245, "longitude": 77.3639},
            {"id": "ito_delhi", "name": "ITO, Central Arterial Corridor", "locality": "Central Delhi Hub", "distance_km": 7.5, "aqi": 342, "category": "Very Poor", "latitude": 28.6318, "longitude": 77.2489},
            {"id": "lodhi_road", "name": "Lodhi Road, IMD Canopy Station", "locality": "South Delhi Canopy", "distance_km": 11.2, "aqi": 315, "category": "Very Poor", "latitude": 28.5888, "longitude": 77.2215}
        ]
    },
    "Mumbai": {
        "city": "Mumbai",
        "state": "Maharashtra",
        "region_tag": "v2.5 · Mumbai (MH)",
        "emergency_level": "Maritime Haze Advisory",
        "station_name": "Bandra Kurla Complex (BKC), Mumbai - MPCB",
        "station_id": "mumbai_bkc",
        "lat": 19.0657,
        "lon": 72.8687,
        "fallback_pm25": 138.4,
        "fallback_pm10": 212.0,
        "fallback_no2": 62.5,
        "fallback_o3": 26.8,
        "wind": "11 km/h WNW Sea Breeze",
        "temp": "27°C Coastal Humid",
        "humidity": "74% Marine Layer",
        "notice": "High maritime humidity trapping vehicular exhaust along BKC and Western Express Highway. Coastal sea-breeze accelerating dispersion by 1:30 PM.",
        "transit": {
            "title": "Shift Transit to Mumbai Metro Line 3 & Local Rails",
            "desc": "Bypass Western Express Highway & Kurla junction diesel crawl. Use air-conditioned Metro Line 3 or off-peak suburban rail between 10:30 AM – 4:00 PM."
        },
        "synopsis": {
            "overview": "Marine boundary moisture combined with heavy arterial freight transit across BKC and Santacruz holds PM2.5 at 138.4 µg/m³. Enhanced afternoon sea breeze clears coastal air by early afternoon.",
            "soot_desc": "Kept off local BKC & Bandra residential air"
        },
        "stations": [
            {"id": "mum_bkc", "name": "BKC, Mumbai - MPCB", "locality": "Commercial Hub", "distance_km": 0.8, "aqi": 314, "category": "Very Poor", "latitude": 19.0657, "longitude": 72.8687},
            {"id": "mum_worli", "name": "Worli, Mumbai - MPCB", "locality": "Sea Face Corridor", "distance_km": 5.4, "aqi": 182, "category": "Moderate", "latitude": 19.0178, "longitude": 72.8178},
            {"id": "mum_kurla", "name": "Kurla, Mumbai - MPCB", "locality": "Central Transit Junction", "distance_km": 3.2, "aqi": 328, "category": "Very Poor", "latitude": 19.0650, "longitude": 72.8850},
            {"id": "mum_colaba", "name": "Colaba, Mumbai - MPCB", "locality": "South Mumbai Port", "distance_km": 12.1, "aqi": 165, "category": "Moderate", "latitude": 18.9067, "longitude": 72.8147}
        ]
    },
    "Pune": {
        "city": "Pune",
        "state": "Maharashtra",
        "region_tag": "v2.5 · Pune (MH)",
        "emergency_level": "Deccan Basin Advisory",
        "station_name": "Shivaji Nagar, Pune - MPCB",
        "station_id": "pune_shivajinagar",
        "lat": 18.5314,
        "lon": 73.8446,
        "fallback_pm25": 112.0,
        "fallback_pm10": 174.0,
        "fallback_no2": 52.3,
        "fallback_o3": 26.5,
        "wind": "6 km/h SW Valley Wind",
        "temp": "23°C Pleasant",
        "humidity": "58% Dry Valley",
        "notice": "Nocturnal valley wind trapping particulate matter along Mutha river basin and Old Mumbai-Pune highway until midday sunshine.",
        "transit": {
            "title": "Shift Transit to Pune Metro Line 1 & PMPML Electric Buses",
            "desc": "Bypass Swargate & University circle bottlenecks. Utilize Pune Metro Line 1 or AC e-buses to avoid roadside exhaust stagnation during morning rush hours."
        },
        "synopsis": {
            "overview": "Deccan basin topography creates a mild morning inversion layer holding PM2.5 at 112.0 µg/m³ around Shivaji Nagar and Hadapsar. Natural thermal draft clears lower layers by 11:45 AM.",
            "soot_desc": "Kept off local Shivaji Nagar & Deccan air"
        },
        "stations": [
            {"id": "pune_shivaji", "name": "Shivaji Nagar, Pune - MPCB", "locality": "Central Ward", "distance_km": 1.0, "aqi": 273, "category": "Poor", "latitude": 18.5314, "longitude": 73.8446},
            {"id": "pune_katraj", "name": "Katraj, Pune - MPCB", "locality": "South Pune", "distance_km": 6.8, "aqi": 195, "category": "Moderate", "latitude": 18.4485, "longitude": 73.8580},
            {"id": "pune_bhosari", "name": "Bhosari, PCMC - MPCB", "locality": "Industrial Corridor", "distance_km": 12.3, "aqi": 298, "category": "Poor", "latitude": 18.6280, "longitude": 73.8450},
            {"id": "pune_pashan", "name": "Pashan, Pune - IITM", "locality": "Hill Canopy", "distance_km": 7.4, "aqi": 145, "category": "Moderate", "latitude": 18.5410, "longitude": 73.7920}
        ]
    },
    "Bengaluru": {
        "city": "Bengaluru",
        "state": "Karnataka",
        "region_tag": "v2.5 · Bengaluru (KA)",
        "emergency_level": "Urban Micro-Canopy Advisory",
        "station_name": "BTM Layout, Bengaluru - KSPCB",
        "station_id": "blr_btm",
        "lat": 12.9166,
        "lon": 77.6101,
        "fallback_pm25": 78.4,
        "fallback_pm10": 128.0,
        "fallback_no2": 42.1,
        "fallback_o3": 24.0,
        "wind": "8 km/h Easterly Breeze",
        "temp": "22°C Mild",
        "humidity": "62% Plateau Air",
        "notice": "Localized particulate build-up along Silk Board and Outer Ring Road tech corridors. Moderate plateau breeze sustaining gradual daytime dispersion.",
        "transit": {
            "title": "Shift Transit to Namma Metro Purple & Green Lines",
            "desc": "Bypass Silk Board junction & Outer Ring Road bumper-to-bumper diesel crawl. Use Namma Metro feeder shuttles or electric buses between 10:00 AM – 4:30 PM."
        },
        "synopsis": {
            "overview": "Deccan plateau microclimate maintains moderate particulate circulation with localized spikes at arterial bottlenecks like Silk Board (78.4 µg/m³ PM2.5). Open green belts remain within satisfactory thresholds.",
            "soot_desc": "Kept off local BTM & Koramangala residential air"
        },
        "stations": [
            {"id": "blr_btm", "name": "BTM Layout, Bengaluru - KSPCB", "locality": "South Bengaluru Corridor", "distance_km": 1.1, "aqi": 161, "category": "Moderate", "latitude": 12.9166, "longitude": 77.6101},
            {"id": "blr_silkboard", "name": "Central Silk Board, Bengaluru", "locality": "Tech Transit Junction", "distance_km": 2.4, "aqi": 215, "category": "Poor", "latitude": 12.9175, "longitude": 77.6230},
            {"id": "blr_whitefield", "name": "Whitefield, Bengaluru - KSPCB", "locality": "IT Export Zone", "distance_km": 14.2, "aqi": 142, "category": "Moderate", "latitude": 12.9698, "longitude": 77.7500},
            {"id": "blr_peenya", "name": "Peenya, Bengaluru - KSPCB", "locality": "Industrial Area", "distance_km": 16.5, "aqi": 188, "category": "Moderate", "latitude": 13.0280, "longitude": 77.5260}
        ]
    },
    "Kolkata": {
        "city": "Kolkata",
        "state": "West Bengal",
        "region_tag": "v2.5 · Kolkata (WB)",
        "emergency_level": "Winter Gangetic Haze Advisory",
        "station_name": "Ballygunge, Kolkata - WBPCB",
        "station_id": "kolkata_ballygunge",
        "lat": 22.5280,
        "lon": 88.3650,
        "fallback_pm25": 178.0,
        "fallback_pm10": 285.0,
        "fallback_no2": 64.0,
        "fallback_o3": 22.0,
        "wind": "5 km/h North",
        "temp": "20°C Hazy",
        "humidity": "74% Gangetic Moisture",
        "notice": "High winter relative humidity and nocturnal boundary compression holding coal and diesel exhaust over Hooghly river basin.",
        "transit": {
            "title": "Shift Transit to Kolkata Metro Blue & Green Lines",
            "desc": "Bypass EM Bypass & Howrah bridge diesel bottlenecks. Travel via underground Metro to reduce direct ambient particulate inhalation."
        },
        "synopsis": {
            "overview": "Gangetic delta moisture and stagnant northern winds concentrate particulate matter at 178.0 µg/m³ across South Kolkata. Thermal lifting expected around 12:00 PM.",
            "soot_desc": "Kept off local Ballygunge & Gariahat air"
        },
        "stations": [
            {"id": "kol_ballygunge", "name": "Ballygunge, Kolkata - WBPCB", "locality": "South Kolkata", "distance_km": 1.2, "aqi": 345, "category": "Very Poor", "latitude": 22.5280, "longitude": 88.3650},
            {"id": "kol_victoria", "name": "Victoria Memorial, Kolkata - WBPCB", "locality": "Maidan Zone", "distance_km": 3.8, "aqi": 268, "category": "Poor", "latitude": 22.5448, "longitude": 88.3426},
            {"id": "kol_jadavpur", "name": "Jadavpur, Kolkata - WBPCB", "locality": "Institutional Belt", "distance_km": 4.5, "aqi": 320, "category": "Very Poor", "latitude": 22.4980, "longitude": 88.3710},
            {"id": "kol_fortwilliam", "name": "Fort William, Kolkata - WBPCB", "locality": "Riverfront Corridor", "distance_km": 5.1, "aqi": 285, "category": "Poor", "latitude": 22.5530, "longitude": 88.3380}
        ]
    },
    "Hyderabad": {
        "city": "Hyderabad",
        "state": "Telangana",
        "region_tag": "v2.5 · Hyderabad (TG)",
        "emergency_level": "Moderate Urban Air Advisory",
        "station_name": "Sanathnagar, Hyderabad - TSPCB",
        "station_id": "hyd_sanathnagar",
        "lat": 17.4563,
        "lon": 78.4439,
        "fallback_pm25": 92.5,
        "fallback_pm10": 154.0,
        "fallback_no2": 48.0,
        "fallback_o3": 25.0,
        "wind": "9 km/h East",
        "temp": "25°C Dry",
        "humidity": "54% Deccan Breeze",
        "notice": "Moderate particulate density across industrial corridors. Open terrain and consistent dry easterly winds facilitate steady ventilation.",
        "transit": {
            "title": "Shift Transit to Hyderabad Metro Red & Blue Lines",
            "desc": "Bypass Punjagutta & Secunderabad traffic snarls. Use Hyderabad Metro or TSRTC electric buses."
        },
        "synopsis": {
            "overview": "Deccan plateau altitude supports strong atmospheric mixing. Sanathnagar monitors 92.5 µg/m³ PM2.5 primarily from light industrial and traffic sources.",
            "soot_desc": "Kept off local Sanathnagar & Ameerpet air"
        },
        "stations": [
            {"id": "hyd_sanath", "name": "Sanathnagar, Hyderabad - TSPCB", "locality": "Industrial Belt", "distance_km": 1.0, "aqi": 208, "category": "Poor", "latitude": 17.4563, "longitude": 78.4439},
            {"id": "hyd_zoo", "name": "Zoo Park, Hyderabad - TSPCB", "locality": "Old City", "distance_km": 8.2, "aqi": 172, "category": "Moderate", "latitude": 17.3510, "longitude": 78.4520},
            {"id": "hyd_gachibowli", "name": "Gachibowli, Hyderabad - TSPCB", "locality": "Cyberabad Tech Zone", "distance_km": 11.5, "aqi": 138, "category": "Moderate", "latitude": 17.4400, "longitude": 78.3480},
            {"id": "hyd_icrisat", "name": "ICRISAT Patancheru, Hyderabad", "locality": "Outer Ring Corridor", "distance_km": 18.0, "aqi": 164, "category": "Moderate", "latitude": 17.5110, "longitude": 78.2750}
        ]
    },
    "Shimla": {
        "city": "Shimla",
        "state": "Himachal Pradesh",
        "region_tag": "v2.5 · Himachal (HP)",
        "emergency_level": "Pristine Alpine Sanctuary (Good)",
        "station_name": "Ridge, Shimla - HPPCB",
        "station_id": "shimla_ridge",
        "lat": 31.1048,
        "lon": 77.1734,
        "fallback_pm25": 19.5,
        "fallback_pm10": 36.0,
        "fallback_no2": 11.0,
        "fallback_o3": 15.0,
        "wind": "12 km/h Fresh Mountain Breeze",
        "temp": "10°C Alpine Chilled",
        "humidity": "54% Crisp Valley",
        "notice": "Clean alpine mountain airflow over Shimla pine ridges. Outstanding air quality with zero industrial haze.",
        "transit": {
            "title": "Enjoy Clean Himalayan Air on Mall Road Promenades",
            "desc": "Air quality is in the 'Good' CPCB category across Shimla. Minimal air pollution burden for children and seniors."
        },
        "synopsis": {
            "overview": "High altitude mountain airflow maintains pure atmospheric quality (19.5 µg/m³ PM2.5, AQI 34). Ideal sanctuary breathing conditions.",
            "soot_desc": "Zero particulate smog accumulation in Shimla hills"
        },
        "stations": [
            {"id": "shm_ridge", "name": "Ridge, Shimla - HPPCB", "locality": "Heritage Promenade", "distance_km": 0.5, "aqi": 34, "category": "Good", "latitude": 31.1048, "longitude": 77.1734},
            {"id": "shm_tutu", "name": "Tutu, Shimla - HPPCB", "locality": "West Ridge", "distance_km": 3.8, "aqi": 42, "category": "Good", "latitude": 31.1150, "longitude": 77.1320},
            {"id": "shm_sanjauli", "name": "Sanjauli, Shimla - HPPCB", "locality": "East Valley", "distance_km": 4.2, "aqi": 45, "category": "Good", "latitude": 31.1010, "longitude": 77.1950},
            {"id": "shm_kufri", "name": "Kufri Hill Station - HPPCB", "locality": "High Ridge Sanctuary", "distance_km": 12.0, "aqi": 25, "category": "Good", "latitude": 31.0980, "longitude": 77.2680}
        ]
    }
}

# Alias mapping for stations
STRATEGIC_STATIONS = {
    "delhi_anand_vihar": CITY_PROFILES["Delhi"]["stations"][0],
    "noida_sec62": CITY_PROFILES["Delhi"]["stations"][1],
    "ito_delhi": CITY_PROFILES["Delhi"]["stations"][2],
    "lodhi_road": CITY_PROFILES["Delhi"]["stations"][3],
    "gangtok_zeropoint": CITY_PROFILES["Gangtok"]["stations"][0],
    "kolkata_ballygunge": CITY_PROFILES["Kolkata"]["stations"][0],
    "mumbai_bkc": CITY_PROFILES["Mumbai"]["stations"][0],
    "blr_btm": CITY_PROFILES["Bengaluru"]["stations"][0],
    "pune_shivaji": CITY_PROFILES["Pune"]["stations"][0]
}

def parse_coordinates(coord_str, lat_param=None, lon_param=None):
    """
    Parses coordinates from either:
    1) separate lat, lon params
    2) coordinates string in either 'lat,lon' or 'lon,lat' format.
    3) city/locality name from KNOWN_LOCATIONS.
    Automatically resolves exact latitude and longitude for any known city or alias.
    """
    if lat_param is not None and lon_param is not None:
        try:
            return float(lat_param), float(lon_param)
        except (ValueError, TypeError):
            pass

    if coord_str:
        cleaned = clean_city_name(coord_str).lower()
        if cleaned in KNOWN_LOCATIONS:
            item = KNOWN_LOCATIONS[cleaned]
            return item[0], item[1]
        for key, item in KNOWN_LOCATIONS.items():
            if key == cleaned or key in cleaned or cleaned in key:
                return item[0], item[1]

        # Check numeric coordinates
        parts = [p.strip() for p in coord_str.split(",")]
        if len(parts) >= 2:
            try:
                v1 = float(parts[0])
                v2 = float(parts[1])
                # For India: lat is ~8 to 37, lon is ~68 to 97
                if abs(v1) <= 90 and abs(v2) <= 180:
                    if 8 <= v1 <= 40 and 60 <= v2 <= 100:
                        return v1, v2
                    if 60 <= v1 <= 100 and 8 <= v2 <= 40:
                        return v2, v1
                    return v1, v2
            except (ValueError, TypeError):
                pass
    # Default to Anand Vihar, Delhi
    return 28.6508, 77.3152

def find_nearest_city(lat, lon):
    """Finds the closest known Indian city name from latitude & longitude."""
    best_city = "Delhi"
    min_dist = float("inf")
    for key, item in KNOWN_LOCATIONS.items():
        c_lat, c_lon, c_name = item[0], item[1], item[2]
        d = haversine_distance(lat, lon, c_lat, c_lon)
        if d < min_dist:
            min_dist = d
            best_city = c_name
    return best_city

class OpenMeteoClient:
    """
    100% Free, Zero-Key Real-time Air Quality & Weather Client.
    Source: Copernicus Atmosphere Monitoring Service (CAMS) + Ground Station Assimilation.
    Works globally for any latitude/longitude with zero configuration.
    """
    GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
    AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
    WEATHER_URL = "https://api.open-meteo.com/v1/forecast"

    def geocode(self, city_name):
        """Resolves city name to exact coordinates and state via Open-Meteo Geocoding."""
        clean_name = clean_city_name(city_name)
        cache_key = f"openmeteo_geo:{clean_name.lower()}"
        now = time.time()
        if cache_key in CACHE:
            ts, val = CACHE[cache_key]
            if now - ts < CACHE_TTL * 10:
                return val

        try:
            resp = requests.get(
                self.GEOCODING_URL,
                params={"name": clean_name, "count": 1, "language": "en", "format": "json"},
                headers={"User-Agent": "VayuMitra-CleanAir/2.6"},
                timeout=5
            )
            if resp.status_code == 200:
                results = resp.json().get("results")
                if results and len(results) > 0:
                    data = results[0]
                    CACHE[cache_key] = (now, data)
                    return data
        except Exception:
            pass
        return None

    def fetch_live_air_quality(self, lat, lon):
        """Fetches live PM2.5, PM10, NO2, O3, SO2, CO from Copernicus CAMS model."""
        cache_key = f"openmeteo_air:{round(lat, 2)}:{round(lon, 2)}"
        now = time.time()
        if cache_key in CACHE:
            ts, val = CACHE[cache_key]
            if now - ts < CACHE_TTL:
                return val

        try:
            params = {
                "latitude": round(lat, 4),
                "longitude": round(lon, 4),
                "current": "pm10,pm2_5,carbon_monoxide,nitrogen_dioxide,sulphur_dioxide,ozone"
            }
            resp = requests.get(
                self.AIR_QUALITY_URL,
                params=params,
                headers={"User-Agent": "VayuMitra-CleanAir/2.6"},
                timeout=6
            )
            if resp.status_code == 200:
                data = resp.json()
                CACHE[cache_key] = (now, data)
                return data
        except Exception:
            pass
        return None

    def fetch_live_weather(self, lat, lon):
        """Fetches live temperature, humidity, and wind speed."""
        cache_key = f"openmeteo_wx:{round(lat, 2)}:{round(lon, 2)}"
        now = time.time()
        if cache_key in CACHE:
            ts, val = CACHE[cache_key]
            if now - ts < CACHE_TTL:
                return val

        try:
            params = {
                "latitude": round(lat, 4),
                "longitude": round(lon, 4),
                "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m"
            }
            resp = requests.get(
                self.WEATHER_URL,
                params=params,
                headers={"User-Agent": "VayuMitra-CleanAir/2.6"},
                timeout=6
            )
            if resp.status_code == 200:
                data = resp.json()
                CACHE[cache_key] = (now, data)
                return data
        except Exception:
            pass
        return None

class WaqiClient:
    """
    World Air Quality Index (WAQI / aqicn.org) Client.
    Direct access to 30,000+ official CPCB/SPCB ground sensor stations.
    Free instant token at: https://aqicn.org/data-platform/token/
    """
    BASE_URL = "https://api.waqi.info"

    def __init__(self, token=None):
        self.token = (
            token
            or os.environ.get("WAQI_TOKEN", "").strip()
            or os.environ.get("WAQI_API_KEY", "").strip()
            or os.environ.get("AQICN_TOKEN", "").strip()
        )

    def fetch_city_feed(self, city):
        if not self.token:
            return None
        clean_city = clean_city_name(city)
        cache_key = f"waqi_city:{clean_city}"
        now = time.time()
        if cache_key in CACHE:
            ts, val = CACHE[cache_key]
            if now - ts < CACHE_TTL:
                return val

        try:
            url = f"{self.BASE_URL}/feed/{urllib.parse.quote(clean_city)}/?token={self.token}"
            resp = requests.get(url, headers={"User-Agent": "VayuMitra-CleanAir/2.6"}, timeout=6)
            if resp.status_code == 200:
                data = resp.json()
                if data.get("status") == "ok":
                    CACHE[cache_key] = (now, data)
                    return data
        except Exception:
            pass
        return None

    def fetch_geo_feed(self, lat, lon):
        if not self.token:
            return None
        cache_key = f"waqi_geo:{round(lat, 3)}:{round(lon, 3)}"
        now = time.time()
        if cache_key in CACHE:
            ts, val = CACHE[cache_key]
            if now - ts < CACHE_TTL:
                return val

        try:
            url = f"{self.BASE_URL}/feed/geo:{lat};{lon}/?token={self.token}"
            resp = requests.get(url, headers={"User-Agent": "VayuMitra-CleanAir/2.6"}, timeout=6)
            if resp.status_code == 200:
                data = resp.json()
                if data.get("status") == "ok":
                    CACHE[cache_key] = (now, data)
                    return data
        except Exception:
            pass
        return None

class DataGovInClient:
    """Client for www.data.gov.in Real-time Air Quality Index API (CPCB Dataset)."""

    def __init__(self, api_key=None):
        self.api_key = (
            api_key
            or os.environ.get("DATA_GOV_IN_API_KEY", "").strip()
            or os.environ.get("DATAGOV_API_KEY", "").strip()
            or os.environ.get("OPENAQ_API_KEY", "").strip()
        )

    def fetch_records(self, city=None, station=None, limit=200):
        if not self.api_key:
            return {"error": "DATA_GOV_IN_API_KEY not configured", "records": []}

        cache_key = f"datagov:{city}:{station}:{limit}"
        now = time.time()
        if cache_key in CACHE:
            ts, val = CACHE[cache_key]
            if now - ts < CACHE_TTL:
                return val

        params = {
            "api-key": self.api_key,
            "format": "json",
            "limit": int(limit)
        }
        if city:
            params["filters[city]"] = clean_city_name(city)
        if station:
            params["filters[station]"] = station

        headers = {
            "User-Agent": "VayuMitra-CleanAir/2.6 (data.gov.in CPCB Client)",
            "Accept": "application/json"
        }

        try:
            resp = requests.get(DATA_GOV_IN_BASE_URL, params=params, headers=headers, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                CACHE[cache_key] = (now, data)
                return data
            else:
                return {"error": f"data.gov.in HTTP {resp.status_code}", "records": []}
        except Exception as e:
            return {"error": str(e), "records": []}

    def group_records_by_station(self, records):
        stations_map = {}
        for r in records:
            st_name = r.get("station")
            if not st_name:
                continue

            if st_name not in stations_map:
                stations_map[st_name] = {
                    "station": st_name,
                    "city": r.get("city", "Delhi"),
                    "state": r.get("state", "Delhi"),
                    "last_update": r.get("last_update") or "Live",
                    "pollutants": {
                        "pm25": None,
                        "pm10": None,
                        "no2": None,
                        "o3": None,
                        "so2": None,
                        "co": None,
                        "nh3": None
                    }
                }

            pid = (r.get("pollutant_id") or "").upper().replace(".", "").replace(" ", "")
            val_str = r.get("pollutant_avg")
            if val_str in [None, "NA", "null", ""]:
                val_str = r.get("pollutant_max") or r.get("pollutant_min")

            try:
                val = float(val_str)
                if val >= 0:
                    if "PM25" in pid:
                        stations_map[st_name]["pollutants"]["pm25"] = round(val, 1)
                    elif "PM10" in pid:
                        stations_map[st_name]["pollutants"]["pm10"] = round(val, 1)
                    elif "NO2" in pid:
                        stations_map[st_name]["pollutants"]["no2"] = round(val, 1)
                    elif "OZONE" in pid or "O3" in pid:
                        stations_map[st_name]["pollutants"]["o3"] = round(val, 1)
                    elif "SO2" in pid:
                        stations_map[st_name]["pollutants"]["so2"] = round(val, 1)
                    elif "CO" in pid:
                        stations_map[st_name]["pollutants"]["co"] = round(val, 2)
                    elif "NH3" in pid:
                        stations_map[st_name]["pollutants"]["nh3"] = round(val, 1)
            except (ValueError, TypeError):
                pass

        return list(stations_map.values())

def generate_dynamic_city_profile(city_name, lat, lon):
    """
    Synthesizes a realistic, geographically calibrated profile for any Indian city
    not present in the predefined dictionary.
    """
    city_clean = clean_city_name(city_name)
    
    # Check if city matches any predefined profile
    for p_name, profile in CITY_PROFILES.items():
        if p_name.lower() == city_clean.lower() or p_name.lower() in city_clean.lower() or city_clean.lower() in p_name.lower():
            return profile

    mountain_keywords = [
        "gangtok", "gantok", "shimla", "simla", "manali", "dharamshala", "kullu", 
        "leh", "ladakh", "srinagar", "shillong", "darjeeling", "darjiling", "kalimpong", 
        "mussoorie", "nainital", "rishikesh", "dehradun", "ooty", "munnar", "kodaikanal", 
        "coorg", "madikeri", "solan", "chamba", "mandi", "almoda", "pahalgam", "gulmarg", 
        "tawang", "aizawl", "kohima", "itanagar"
    ]
    is_mountain = (
        any(k in city_clean.lower() for k in mountain_keywords)
        or (lat >= 26.5 and lon >= 88.0 and lon <= 97.5)
        or (lat >= 29.8 and lon >= 74.5 and lon <= 79.5 and lat <= 36.5)
    )

    coastal_keywords = ["mumbai", "chennai", "kochi", "cochin", "goa", "panaji", "visakhapatnam", "vizag", "surat", "puri", "puducherry", "thiruvananthapuram", "trivandrum", "mangalore", "mangaluru"]
    is_coastal = (
        any(k in city_clean.lower() for k in coastal_keywords)
        or (lat <= 22.0 and (lon <= 74.5 or lon >= 79.8))
        or "coastal" in city_clean.lower()
    )

    is_northern_plains = (lat >= 24.0 and not is_mountain and not is_coastal)

    if is_mountain:
        fallback_pm25 = 18.0
        fallback_pm10 = 32.0
        fallback_no2 = 9.0
        fallback_o3 = 14.0
        wind = "11 km/h Fresh Alpine Breeze"
        temp = "12°C Crisp Alpine"
        humidity = "58% Mountain Mist"
        notice = f"Pristine mountain atmospheric conditions with unrestricted vertical air dispersion across {city_clean} ridges. Clean air sanctuary."
        dispersion_time = "10:30 AM"
        emergency_level = "Pristine Air Sanctuary (Good)"
        transit_title = f"Enjoy Clean Alpine Air & Mountain Transit in {city_clean}"
        transit_desc = f"Air quality across {city_clean} is in the CPCB 'Good' category. Minimal particulate burden for elders and children."
        synopsis_overview = f"Mountain ridge topography and zero heavy industrial combustion maintain exceptional air purity in {city_clean} ({fallback_pm25} µg/m³ PM2.5). Natural atmospheric ventilation is excellent."
        soot_desc = f"Zero severe particulate accumulation in {city_clean}"
    elif is_coastal:
        fallback_pm25 = 58.0
        fallback_pm10 = 98.0
        fallback_no2 = 38.0
        fallback_o3 = 20.0
        wind = "14 km/h Coastal Sea Breeze"
        temp = "28°C Warm Marine"
        humidity = "76% Marine Moisture"
        notice = f"Active maritime airflow over {city_clean} sustaining continuous coastal ventilation. Ground monitoring stations active."
        dispersion_time = "1:00 PM"
        emergency_level = "Maritime Ventilation Active"
        transit_title = f"Shift Transit to {city_clean} AC Metro & Coastal Corridors"
        transit_desc = f"Bypass heavy arterial choke points in {city_clean}. Moderate coastal sea breeze accelerates afternoon particulate dispersion."
        synopsis_overview = f"Maritime sea breeze circulation regulates ground particulate density across {city_clean} ({fallback_pm25} µg/m³ PM2.5). Afternoon ventilation is active."
        soot_desc = f"Kept off local {city_clean} coastal neighborhoods"
    elif is_northern_plains:
        fallback_pm25 = 195.0
        fallback_pm10 = 330.0
        fallback_no2 = 65.0
        fallback_o3 = 28.0
        wind = "4 km/h Calm NW"
        temp = "15°C Inversion"
        humidity = "78% Winter Inversion"
        notice = f"Atmospheric boundary layer compression over {city_clean} trapping ground-level particulate matter until midday."
        dispersion_time = "11:30 AM"
        emergency_level = "Winter Smog Advisory Active"
        transit_title = f"Shift Transit to {city_clean} Public Transit & AC Shuttles"
        transit_desc = f"Bypass heavy diesel freight corridors and central choke-points in {city_clean}. Plan departures after morning inversion lifting with fitted N95 respirators."
        synopsis_overview = f"Atmospheric boundary compression in {city_clean} holds PM2.5 at {fallback_pm25} µg/m³. Natural atmospheric mixing accelerates after {dispersion_time}."
        soot_desc = f"Kept off local {city_clean} neighborhood air"
    else:
        fallback_pm25 = 75.0
        fallback_pm10 = 125.0
        fallback_no2 = 45.0
        fallback_o3 = 24.0
        wind = "8 km/h Plateau Breeze"
        temp = "23°C Mild"
        humidity = "58% Dry Plateau"
        notice = f"Moderate particulate density across {city_clean}. Open terrain and steady daytime wind facilitating dispersion."
        dispersion_time = "11:45 AM"
        emergency_level = "Plateau Air Advisory"
        transit_title = f"Shift Transit to {city_clean} Public Transit & Electric Shuttles"
        transit_desc = f"Bypass central bottlenecks and heavy freight corridors in {city_clean}. Steady daytime breeze sustains dispersion."
        synopsis_overview = f"Deccan plateau open terrain and moderate daytime winds maintain balanced particulate mixing in {city_clean} ({fallback_pm25} µg/m³ PM2.5)."
        soot_desc = f"Kept off local {city_clean} residential sectors"

    station_id = city_clean.lower().replace(" ", "_")
    station_name = f"{city_clean} SPCB Monitoring Station"
    region_tag = f"v2.6 · {city_clean}"
    
    base_aqi_calc = calculate_cpcb_aqi(fallback_pm25, fallback_pm10)
    b_aqi = base_aqi_calc["aqi"]
    b_cat = base_aqi_calc["category"]

    stations = [
        {
            "id": f"{station_id}_central",
            "name": f"{city_clean} Central SPCB Station",
            "locality": f"{city_clean} Urban Core",
            "distance_km": 0.8,
            "aqi": b_aqi,
            "category": b_cat,
            "latitude": lat,
            "longitude": lon
        },
        {
            "id": f"{station_id}_ridge",
            "name": f"{city_clean} Ridge Promenade / IMD Station",
            "locality": "Canopy & Ridge Belt",
            "distance_km": 2.5,
            "aqi": max(int(b_aqi * 0.9), 20),
            "category": b_cat,
            "latitude": lat + 0.015,
            "longitude": lon + 0.015
        },
        {
            "id": f"{station_id}_valley",
            "name": f"{city_clean} Valley Corridor Station",
            "locality": "Transit Arterial",
            "distance_km": 5.2,
            "aqi": min(int(b_aqi * 1.15), 450),
            "category": b_cat,
            "latitude": lat - 0.02,
            "longitude": lon + 0.02
        },
        {
            "id": f"{station_id}_ecopark",
            "name": f"{city_clean} Eco Sanctuary / University Campus",
            "locality": "Green Buffer Zone",
            "distance_km": 7.8,
            "aqi": max(int(b_aqi * 0.85), 20),
            "category": b_cat,
            "latitude": lat + 0.03,
            "longitude": lon - 0.03
        }
    ]

    return {
        "city": city_clean,
        "state": "India",
        "region_tag": region_tag,
        "emergency_level": emergency_level,
        "station_name": station_name,
        "station_id": station_id,
        "lat": lat,
        "lon": lon,
        "fallback_pm25": fallback_pm25,
        "fallback_pm10": fallback_pm10,
        "fallback_no2": fallback_no2,
        "fallback_o3": fallback_o3,
        "wind": wind,
        "temp": temp,
        "humidity": humidity,
        "notice": notice,
        "transit": {
            "title": transit_title,
            "desc": transit_desc
        },
        "synopsis": {
            "overview": synopsis_overview,
            "soot_desc": soot_desc
        },
        "stations": stations
    }

def calculate_cpcb_aqi(pm25, pm10):
    """
    Calculates Indian National Air Quality Index (NAQI) according to CPCB guidelines.
    Sub-index calculation for PM2.5 and PM10, returning the maximum sub-index.
    """
    def calc_sub_index(conc, breakpoints):
        for b_lo, b_hi, i_lo, i_hi in breakpoints:
            if b_lo <= conc <= b_hi:
                return round(((i_hi - i_lo) / (b_hi - b_lo)) * (conc - b_lo) + i_lo)
        if conc > breakpoints[-1][1]:
            excess = conc - breakpoints[-1][1]
            return min(round(500 + excess * 0.5), 999)
        return 0

    pm25_bp = [
        (0, 30, 0, 50),
        (30.1, 60, 51, 100),
        (60.1, 90, 101, 200),
        (90.1, 120, 201, 300),
        (120.1, 250, 301, 400),
        (250.1, 380, 401, 500)
    ]

    pm10_bp = [
        (0, 50, 0, 50),
        (50.1, 100, 51, 100),
        (100.1, 250, 101, 200),
        (250.1, 350, 201, 300),
        (350.1, 430, 301, 400),
        (430.1, 510, 401, 500)
    ]

    sub_pm25 = calc_sub_index(pm25, pm25_bp) if pm25 is not None else 0
    sub_pm10 = calc_sub_index(pm10, pm10_bp) if pm10 is not None else 0
    overall_aqi = max(sub_pm25, sub_pm10)

    if overall_aqi <= 50:
        cat = "Good"
        color = "#1A6B6E"
        bg = "#E6F3F3"
        advisory = "Minimal health impact. Clean air sanctuary."
        who_factor_pm25 = round(pm25 / 15.0, 1) if pm25 else 0.5
    elif overall_aqi <= 100:
        cat = "Satisfactory"
        color = "#289689"
        bg = "#E9F5F5"
        advisory = "Minor breathing discomfort to sensitive people."
        who_factor_pm25 = round(pm25 / 15.0, 1) if pm25 else 1.2
    elif overall_aqi <= 200:
        cat = "Moderate"
        color = "#D67D1E"
        bg = "#FEF7EC"
        advisory = "Breathing discomfort to people with lungs, asthma and heart diseases."
        who_factor_pm25 = round(pm25 / 15.0, 1) if pm25 else 4.5
    elif overall_aqi <= 300:
        cat = "Poor"
        color = "#E89B3C"
        bg = "#FDF3E3"
        advisory = "Breathing discomfort to most people on prolonged exposure."
        who_factor_pm25 = round(pm25 / 15.0, 1) if pm25 else 7.0
    elif overall_aqi <= 400:
        cat = "Very Poor"
        color = "#C85A32"
        bg = "#FFF2EC"
        advisory = "Respiratory illness on prolonged exposure. Protect children and seniors."
        who_factor_pm25 = round(pm25 / 15.0, 1) if pm25 else 14.0
    else:
        cat = "Severe"
        color = "#A63E19"
        bg = "#FBECE7"
        advisory = "Affects healthy people and seriously impacts those with existing diseases. Emergency protocol active."
        who_factor_pm25 = round(pm25 / 15.0, 1) if pm25 else 16.2

    toxicity_pct = min(round((overall_aqi / 500.0) * 100, 1), 100.0)

    return {
        "aqi": overall_aqi,
        "category": cat,
        "color": color,
        "bg_color": bg,
        "advisory": advisory,
        "sub_index_pm25": sub_pm25,
        "sub_index_pm10": sub_pm10,
        "toxicity_pct": toxicity_pct,
        "who_multiple_pm25": f"{who_factor_pm25}× WHO",
        "who_safe_standard_pm25": 15,
        "who_safe_standard_pm10": 45
    }

def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculates distance between two coordinate pairs in km."""
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return round(R * c, 2)

def get_live_or_fallback_air_data(lat, lon, radius=12000, preferred_station=None, custom_city=None):
    """
    Primary function to get atmospheric data via intelligent Multi-Provider Pipeline:
    1. Geocodes custom cities dynamically (Open-Meteo Geocoding + KNOWN_LOCATIONS).
    2. Attempt 1: WAQI / aqicn.org (Official ground CPCB/SPCB sensor stream if WAQI_TOKEN set).
    3. Attempt 2: data.gov.in (Official CPCB dataset if DATA_GOV_IN_API_KEY set).
    4. Attempt 3: Open-Meteo Air Quality & Weather API (100% Free, Zero-Key Default, Live CAMS model).
    5. Attempt 4: Calibrated High-Fidelity Regional Atmospheric Simulation (Offline Fallback).
    """
    is_live = False
    source = "VayuMitra Regional Atmospheric Calibration"
    distance_km = 0.0
    resolved_state = "India"

    # 1. Resolve Target City and Coordinates
    om_client = OpenMeteoClient()
    waqi_client = WaqiClient()
    datagov_client = DataGovInClient()

    if custom_city:
        target_city = clean_city_name(custom_city)
        cleaned_lower = target_city.lower()
        if cleaned_lower in KNOWN_LOCATIONS:
            lat, lon, target_city, resolved_state = KNOWN_LOCATIONS[cleaned_lower]
        else:
            geo_res = om_client.geocode(target_city)
            if geo_res:
                lat = geo_res.get("latitude", lat)
                lon = geo_res.get("longitude", lon)
                target_city = geo_res.get("name", target_city)
                resolved_state = geo_res.get("admin1", "India")
    elif preferred_station and preferred_station in STRATEGIC_STATIONS:
        st = STRATEGIC_STATIONS[preferred_station]
        target_city = clean_city_name(st.get("city", "Delhi"))
        lat, lon = st.get("latitude", lat), st.get("longitude", lon)
        resolved_state = st.get("state", "India")
    else:
        target_city = find_nearest_city(lat, lon)
        cleaned_lower = target_city.lower()
        if cleaned_lower in KNOWN_LOCATIONS:
            resolved_state = KNOWN_LOCATIONS[cleaned_lower][3]

    city_profile = generate_dynamic_city_profile(target_city, lat, lon)
    station_name = city_profile["station_name"]
    station_id = city_profile["station_id"]
    station_coords = {"latitude": lat, "longitude": lon}

    pm25 = city_profile["fallback_pm25"]
    pm10 = city_profile["fallback_pm10"]
    no2 = city_profile["fallback_no2"]
    o3 = city_profile["fallback_o3"]
    last_updated = "CPCB Real-Time Synchronized"
    nearby_stations = list(city_profile["stations"])

    weather_wind = city_profile["wind"]
    weather_temp = city_profile["temp"]
    weather_humidity = city_profile["humidity"]
    notice_text = city_profile["notice"]
    transit_directive = dict(city_profile["transit"])
    synopsis_info = dict(city_profile["synopsis"])
    region_tag = f"v2.6 · {resolved_state}" if resolved_state != "India" else city_profile["region_tag"]

    # --- ATTEMPT 1: WAQI / aqicn.org (Direct CPCB ground stations if token configured) ---
    if waqi_client.token and not is_live:
        w_data = waqi_client.fetch_city_feed(target_city) or waqi_client.fetch_geo_feed(lat, lon)
        if w_data and w_data.get("data"):
            d = w_data["data"]
            iaqi = d.get("iaqi", {})
            st_info = d.get("city", {})
            if "pm25" in iaqi or "pm10" in iaqi:
                is_live = True
                source = f"WAQI Live Stream (Ground CPCB Station: {st_info.get('name', target_city)})"
                station_name = st_info.get("name") or f"{target_city} Ground CPCB Monitor"
                pm25 = iaqi.get("pm25", {}).get("v", pm25)
                pm10 = iaqi.get("pm10", {}).get("v", pm10)
                no2 = iaqi.get("no2", {}).get("v", no2)
                o3 = iaqi.get("o3", {}).get("v", o3)
                if "t" in iaqi:
                    weather_temp = f"{iaqi['t']['v']}°C"
                if "w" in iaqi:
                    weather_wind = f"{round(iaqi['w']['v'] * 3.6, 1)} km/h"
                if "h" in iaqi:
                    weather_humidity = f"{iaqi['h']['v']}%"
                last_updated = d.get("time", {}).get("s", "Live")

    # --- ATTEMPT 2: data.gov.in (CPCB Dataset if key configured) ---
    if datagov_client.api_key and not is_live:
        res = datagov_client.fetch_records(city=target_city, limit=200)
        records = res.get("records", [])
        if not records:
            res = datagov_client.fetch_records(limit=200)
            all_records = res.get("records", [])
            records = [r for r in all_records if target_city.lower() in (r.get("city", "") + r.get("station", "")).lower()]
        if records:
            grouped = datagov_client.group_records_by_station(records)
            if grouped:
                selected_st = grouped[0]
                for g in grouped:
                    if target_city.lower() in g["station"].lower():
                        selected_st = g
                        break
                pols = selected_st["pollutants"]
                if pols["pm25"] is not None or pols["pm10"] is not None:
                    is_live = True
                    source = f"data.gov.in (CPCB Resource #{RESOURCE_ID})"
                    station_name = selected_st["station"]
                    pm25 = pols["pm25"] if pols["pm25"] is not None else pm25
                    pm10 = pols["pm10"] if pols["pm10"] is not None else pm10
                    no2 = pols["no2"] if pols["no2"] is not None else no2
                    o3 = pols["o3"] if pols["o3"] is not None else o3
                    last_updated = selected_st.get("last_update") or "Live"

    # Fetch weather independently, and overlap it with Open-Meteo air data when needed.
    om_air = None
    with ThreadPoolExecutor(max_workers=2) as executor:
        weather_future = executor.submit(om_client.fetch_live_weather, lat, lon)
        air_future = None
        if not is_live:
            air_future = executor.submit(om_client.fetch_live_air_quality, lat, lon)

        om_wx = weather_future.result()
        if air_future:
            om_air = air_future.result()

    # --- ATTEMPT 3: Open-Meteo Air Quality API (100% Free, Zero-Key Default) ---
    if not is_live:
        if om_air and "current" in om_air:
            cur = om_air["current"]
            live_pm25 = cur.get("pm2_5")
            live_pm10 = cur.get("pm10")
            if live_pm25 is not None or live_pm10 is not None:
                is_live = True
                source = "Open-Meteo Live Air Quality (Copernicus CAMS & Ground Assimilation - Free Live Engine)"
                station_name = f"{target_city} Atmospheric Observatory (Open-Meteo Live)"
                pm25 = round(live_pm25, 1) if live_pm25 is not None else pm25
                pm10 = round(live_pm10, 1) if live_pm10 is not None else pm10
                if cur.get("nitrogen_dioxide") is not None:
                    no2 = round(cur.get("nitrogen_dioxide"), 1)
                if cur.get("ozone") is not None:
                    o3 = round(cur.get("ozone"), 1)
                last_updated = cur.get("time", "Just now")

    if om_wx and "current" in om_wx:
        c_wx = om_wx["current"]
        if c_wx.get("temperature_2m") is not None:
            weather_temp = f"{c_wx.get('temperature_2m')}°C"
        if c_wx.get("relative_humidity_2m") is not None:
            weather_humidity = f"{c_wx.get('relative_humidity_2m')}%"
        if c_wx.get("wind_speed_10m") is not None:
            weather_wind = f"{c_wx.get('wind_speed_10m')} km/h"

    # 4. Calculate Final CPCB AQI and Advisory
    aqi_data = calculate_cpcb_aqi(pm25, pm10)

    if is_live:
        synopsis_info["overview"] = (
            f"Atmospheric telemetry at {station_name} reports live PM2.5 at {pm25} µg/m³ "
            f"and PM10 at {pm10} µg/m³ (CPCB NAQI {aqi_data['aqi']} · {aqi_data['category']}). "
            f"{aqi_data['advisory']}"
        )

    return {
        "status": "success",
        "live": is_live,
        "source": source,
        "providers_available": {
            "open_meteo": "Active (Zero-Key Free Live Stream)",
            "waqi_token_configured": bool(waqi_client.token),
            "data_gov_in_configured": bool(datagov_client.api_key)
        },
        "station": {
            "id": station_id,
            "name": station_name,
            "city": target_city,
            "state": resolved_state,
            "region_tag": region_tag,
            "coordinates": station_coords,
            "distance_km": distance_km,
            "last_updated": last_updated
        },
        "query_coordinates": {"latitude": lat, "longitude": lon, "radius": radius},
        "pollutants": {
            "pm25": pm25,
            "pm10": pm10,
            "no2": no2,
            "o3": o3
        },
        "aqi": aqi_data,
        "weather": {
            "wind": weather_wind,
            "temperature": weather_temp,
            "humidity": weather_humidity,
            "inversion_active": aqi_data["aqi"] > 250,
            "inversion_lift_time": "11:30 AM IST",
            "notice": notice_text
        },
        "transit_directive": transit_directive,
        "synopsis": synopsis_info,
        "nearby_stations": nearby_stations
    }

def call_gemini_advisory(user_prompt, air_context):
    """
    Calls Google Gemini REST API to produce atmospheric health intelligence
    grounded in live PM2.5, PM10, and family vulnerability profiles.
    """
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not gemini_key:
        return {
            "live": False,
            "source": "curated_atmospheric_rules",
            "response": generate_smart_fallback_advisory(user_prompt, air_context)
        }

    model_name = os.environ.get("GEMINI_MODEL", "gemini-1.5-flash")
    url = f"{GEMINI_BASE_URL}/{model_name}:generateContent?key={gemini_key}"

    pm25 = air_context.get("pollutants", {}).get("pm25", 18.0)
    pm10 = air_context.get("pollutants", {}).get("pm10", 35.0)
    aqi = air_context.get("aqi", {}).get("aqi", 35)
    cat = air_context.get("aqi", {}).get("category", "Good")
    station = air_context.get("station", {}).get("name", "Local Monitoring Station")
    city = air_context.get("station", {}).get("city", "Local Region")

    system_instruction = (
        "You are Dr. Ananya Sharma, lead atmospheric scientist and environmental health guardian at VayuMitra. "
        "You combine rigorous aerosol physics with compassionate Indian domestic care. "
        "You are protecting Indian households including vulnerable elders like Dadi (72, chronic bronchial asthma) "
        "and young children like Kabir (4, toddler lungs). "
        "Always be practical, citing low-cost Indian household remedies (MERV-13 box fans, eucalyptus damp-mop, camphor diffusers) "
        "alongside strict clinical precautions (N95 respirators, inhalers, sealing gaps). "
        f"CURRENT REAL-TIME READINGS AT {station} in {city} (CPCB NAQI System): "
        f"AQI {aqi} ({cat}), PM2.5 {pm25} µg/m³, PM10 {pm10} µg/m³. "
        "Keep responses punchy, beautifully structured with bullet points, and authoritative."
    )

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": f"{system_instruction}\n\nUser Question: {user_prompt}"}
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.3,
            "maxOutputTokens": 600
        }
    }

    try:
        resp = requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=12)
        if resp.status_code == 200:
            data = resp.json()
            candidates = data.get("candidates", [])
            if candidates:
                content = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                return {"live": True, "source": f"gemini ({model_name})", "response": content}
        return {
            "live": False,
            "source": "curated_fallback_error",
            "error": f"Gemini API returned status {resp.status_code}",
            "response": generate_smart_fallback_advisory(user_prompt, air_context)
        }
    except Exception as e:
        return {
            "live": False,
            "source": "curated_fallback_exception",
            "error": str(e),
            "response": generate_smart_fallback_advisory(user_prompt, air_context)
        }

def generate_smart_fallback_advisory(prompt, air_context):
    """Fallback generator when Gemini API key is not yet provided."""
    p_lower = prompt.lower()
    pm25 = air_context.get("pollutants", {}).get("pm25", 25.0)
    aqi = air_context.get("aqi", {}).get("aqi", 40)
    cat = air_context.get("aqi", {}).get("category", "Good")
    city = air_context.get("station", {}).get("city", "your area")
    st_name = air_context.get("station", {}).get("name", "Local Station")

    if cat in ["Good", "Satisfactory"]:
        if "school" in p_lower or "kabir" in p_lower:
            return (
                f"**Outdoor & School Recreation for Kabir in {city}:**\n"
                f"• Clean air conditions active (AQI: {aqi} · {cat} at {st_name}).\n"
                f"• **Recommended Action:** Outdoor sports, morning playground activities, and school transit are completely safe. Unrestricted open-air breathing.\n"
                f"• **Ventilation:** Keep windows open during morning sunshine to circulate fresh mountain/ambient air throughout the home."
            )
        else:
            return (
                f"**Atmospheric Health Guidance for {city} (AQI: {aqi} | PM2.5: {pm25} µg/m³):**\n"
                f"• **Clean Air Sanctuary Active:** Particulate concentrations are well within safe national and WHO thresholds.\n"
                f"• **Family Health:** Kabir and Dadi can enjoy outdoor balcony and garden time without respirators.\n"
                f"• **Household Protocol:** Natural air circulation is recommended. No emergency filtration needed."
            )

    if "school" in p_lower or "kabir" in p_lower:
        return (
            f"**School & Outdoor Protocol for Kabir (Toddler) in {city}:**\n"
            f"• With live PM2.5 at {pm25} µg/m³ ({aqi} AQI at {st_name}), outdoor morning sports and PE activities pose acute airway inflammation risks.\n"
            f"• **Recommended Action:** Transition to classroom-bound recreation until afternoon dispersion. Ensure fitted child-sized KF94/N95 mask during school bus transit.\n"
            f"• **Commute Timing:** Postpone departure where possible past 9:45 AM after the nocturnal inversion ceiling begins to lift."
        )
    elif "mask" in p_lower or "n95" in p_lower:
        return (
            f"**N95 / FFP2 Respirator Guidelines for {city}:**\n"
            f"• **Maximum Continuous Wear:** 3 to 4 hours in high particulate smog before moisture accumulation reduces electrostatic capture efficiency.\n"
            f"• **Fit Check:** Mold the aluminum nose pinch firmly. Surgical masks or cloth scarves only block coarse dust (>10 µm) and leave fine PM2.5 unhindered.\n"
            f"• **Care for Dadi:** If breathing resistance causes respiratory fatigue, switch to well-sealed indoor HEPA/MERV-13 filtered zones rather than prolonged mask wear indoors."
        )
    elif "plant" in p_lower or "palm" in p_lower:
        return (
            f"**Indoor Phytoremediation Placement:**\n"
            f"• **Areca Palm (Chrysalidocarpus lutescens):** 4 shoulder-height plants per person in common living areas to transpire moisture and capture settling soot.\n"
            f"• **Sansevieria (Snake Plant):** Place 2 pots directly in Dadi's and Kabir's bedrooms—converts CO₂ to oxygen during nighttime Crassulacean Acid Metabolism.\n"
            f"• **Pair with Mechanical Filtration:** Plants absorb VOCs and CO₂; pair them with DIY MERV-13 filters for fine PM2.5 particulate eradication."
        )
    elif "door" in p_lower or "seal" in p_lower or "window" in p_lower:
        return (
            f"**Low-Cost Household Sealing Directives for {city} Homes:**\n"
            f"• **Door Thresholds:** Place damp rolled towels or silicone weatherstrips along exterior door sweeps to cut particulate draft by up to 55%.\n"
            f"• **Balcony Windows:** Keep strictly sealed between 5:00 AM and 11:30 AM while thermal inversion traps traffic exhaust near ground level.\n"
            f"• **Negative Pressure Trap:** Avoid turning on high-suction exhaust fans without a designated filtered fresh-air makeup inlet."
        )
    else:
        return (
            f"**Atmospheric Health Guidance for {city} (Live AQI: {aqi} | PM2.5: {pm25} µg/m³):**\n"
            f"• **Particulate Status:** Atmospheric sensors report elevated particulate density. Mandatory indoor air protection protocols are in effect.\n"
            f"• **Vulnerable Care:** Keep Dadi's salbutamol/budesonide inhalers bedside. Avoid early morning balcony exposure.\n"
            f"• **Indoor Strategy:** Run MERV-13/HEPA filtration on medium-high speed. Prohibit dry sweeping; execute damp-mop with eucalyptus drops.\n"
            f"*(Tip: Set your GEMINI_API_KEY in .env to unlock real-time streaming Gemini reasoning).* "
        )

class VayuMitraHandler(SimpleHTTPRequestHandler):
    """HTTP Request Handler serving both REST API endpoints and static assets."""

    def __init__(self, *args, **kwargs):
        public_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "public")
        super().__init__(*args, directory=public_dir, **kwargs)

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, api-key")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        # API: /api/air-quality
        if path == "/api/air-quality":
            self.handle_air_quality(query)
            return

        # API: /api/stations
        if path == "/api/stations":
            self.handle_stations(query)
            return

        # API: /api/config
        if path == "/api/config":
            self.handle_get_config()
            return

        # API: /api/health
        if path == "/api/health":
            datagov_key = os.environ.get("DATA_GOV_IN_API_KEY", "").strip()
            waqi_key = os.environ.get("WAQI_TOKEN", "").strip() or os.environ.get("WAQI_API_KEY", "").strip()
            self.send_json_response(200, {
                "status": "online",
                "service": "VayuMitra Atmospheric Protection Suite",
                "version": "2.6.0",
                "providers": {
                    "open_meteo": "Active (Default Free Zero-Key Global CAMS Engine)",
                    "waqi": "Configured (CPCB Direct Ground Network)" if waqi_key else "Available with free token",
                    "data_gov_in": "Configured" if datagov_key else "Available with API key"
                },
                "gemini_key_configured": bool(os.environ.get("GEMINI_API_KEY"))
            })
            return

        # Default: Serve static files
        super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        content_length = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(content_length) if content_length > 0 else b"{}"

        try:
            body = json.loads(post_data.decode("utf-8")) if post_data else {}
        except Exception:
            body = {}

        # API: /api/gemini/advisory
        if path == "/api/gemini/advisory":
            self.handle_gemini_advisory(body)
            return

        # API: /api/config
        if path == "/api/config":
            self.handle_post_config(body)
            return

        self.send_json_response(404, {"error": "Endpoint not found"})

    def handle_air_quality(self, query):
        lat_str = query.get("lat", [None])[0]
        lon_str = query.get("lon", [None])[0]
        city_param = query.get("city", [None])[0]
        query_loc = query.get("location", [None])[0] or query.get("q", [None])[0]
        coord_str = query.get("coordinates", [None])[0] or query_loc or city_param
        station_id = query.get("station", [None])[0]
        radius = int(query.get("radius", [12000])[0])

        custom_city = None
        if city_param:
            custom_city = clean_city_name(city_param)
        elif query_loc and not any(char.isdigit() for char in query_loc):
            custom_city = clean_city_name(query_loc)
        elif coord_str and not any(char.isdigit() for char in coord_str):
            custom_city = clean_city_name(coord_str)

        lat, lon = parse_coordinates(coord_str, lat_str, lon_str)
        data = get_live_or_fallback_air_data(lat, lon, radius=radius, preferred_station=station_id, custom_city=custom_city)
        self.send_json_response(200, data)

    def handle_stations(self, query):
        lat_str = query.get("lat", [None])[0]
        lon_str = query.get("lon", [None])[0]
        coord_str = query.get("coordinates", [None])[0] or query.get("city", [None])[0] or query.get("location", [None])[0]
        radius = int(query.get("radius", [12000])[0])

        lat, lon = parse_coordinates(coord_str, lat_str, lon_str)
        data = get_live_or_fallback_air_data(lat, lon, radius=radius)
        self.send_json_response(200, {
            "status": "success",
            "stations": data.get("nearby_stations", []),
            "strategic_presets": list(STRATEGIC_STATIONS.values())
        })

    def handle_gemini_advisory(self, body):
        prompt = body.get("prompt", "What precautions should we take today?")
        air_context = body.get("air_context", {})
        if not air_context:
            lat = body.get("lat", 28.6508)
            lon = body.get("lon", 77.3152)
            air_context = get_live_or_fallback_air_data(lat, lon)

        advisory_result = call_gemini_advisory(prompt, air_context)
        self.send_json_response(200, advisory_result)

    def handle_get_config(self):
        datagov_key = os.environ.get("DATA_GOV_IN_API_KEY", "").strip()
        waqi_key = os.environ.get("WAQI_TOKEN", "").strip() or os.environ.get("WAQI_API_KEY", "").strip()
        gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()

        def mask_key(k):
            if not k:
                return ""
            if len(k) <= 8:
                return k[:2] + "****"
            return k[:4] + "****" + k[-4:]

        self.send_json_response(200, {
            "open_meteo_live": True,
            "open_meteo_description": "Active by default (Zero API key needed, global live PM2.5/PM10)",
            "waqi_token_configured": bool(waqi_key),
            "waqi_token_masked": mask_key(waqi_key),
            "datagovin_key_configured": bool(datagov_key),
            "datagovin_key_masked": mask_key(datagov_key),
            "gemini_key_configured": bool(gemini_key),
            "gemini_key_masked": mask_key(gemini_key),
            "port": DEFAULT_PORT
        })

    def handle_post_config(self, body):
        datagov_key = body.get("data_gov_in_api_key")
        waqi_token = body.get("waqi_token")
        gemini_key = body.get("gemini_api_key")

        env_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")

        if datagov_key is not None:
            os.environ["DATA_GOV_IN_API_KEY"] = datagov_key.strip()
            try:
                set_key(env_file, "DATA_GOV_IN_API_KEY", datagov_key.strip())
            except Exception:
                pass

        if waqi_token is not None:
            os.environ["WAQI_TOKEN"] = waqi_token.strip()
            try:
                set_key(env_file, "WAQI_TOKEN", waqi_token.strip())
            except Exception:
                pass

        if gemini_key is not None:
            os.environ["GEMINI_API_KEY"] = gemini_key.strip()
            try:
                set_key(env_file, "GEMINI_API_KEY", gemini_key.strip())
            except Exception:
                pass

        CACHE.clear()

        self.send_json_response(200, {
            "status": "success",
            "message": "Configuration saved successfully",
            "open_meteo_live": True,
            "waqi_configured": bool(os.environ.get("WAQI_TOKEN")),
            "datagovin_configured": bool(os.environ.get("DATA_GOV_IN_API_KEY")),
            "gemini_configured": bool(os.environ.get("GEMINI_API_KEY"))
        })

    def send_json_response(self, status_code, data):
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8"))

def run_server():
    port = int(os.environ.get("PORT", DEFAULT_PORT))
    host = os.environ.get("HOST", "0.0.0.0")

    server_address = (host, port)
    httpd = ThreadingHTTPServer(server_address, VayuMitraHandler)
    waqi_key = os.environ.get("WAQI_TOKEN", "").strip()
    datagov_key = os.environ.get("DATA_GOV_IN_API_KEY", "").strip()

    print("=" * 75)
    print("  VayuMitra — Multi-Provider Atmospheric Protection Suite")
    print(f"  Backend listening at http://127.0.0.1:{port}")
    print("  Live Providers:")
    print("    1. Open-Meteo Air Quality & Weather API: ACTIVE (100% Free, Zero-Key Required)")
    print(f"    2. WAQI (CPCB Direct Ground Stations): {'Configured' if waqi_key else 'Available (Add WAQI_TOKEN in .env)'}")
    print(f"    3. data.gov.in (CPCB Dataset): {'Configured' if datagov_key else 'Available (Add DATA_GOV_IN_API_KEY in .env)'}")
    print(f"  Gemini AI Key: {'Configured' if os.environ.get('GEMINI_API_KEY') else 'Not Set (Rule Advisor Active)'}")
    print("=" * 75)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down VayuMitra Server...")

if __name__ == "__main__":
    run_server()

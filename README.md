# VayuMitra Sanctuary — Indian Cyber-Folk Atmospheric Protection & Clean Air Mission

> Atmospheric Health Intelligence and Clean Air Command built using the **VayuMitra Sanctuary** design system, connected to live atmospheric monitoring engines (**Open-Meteo Live CAMS**, **WAQI Ground CPCB Stations**, and **data.gov.in CPCB**) and powered by **Google Gemini AI**.

---

## 🌟 Key Features

1. **Multi-Provider Live Atmospheric Telemetry Pipeline**:
   - **Open-Meteo Air Quality (Zero-Key Default)**: 100% free, zero-config live atmospheric data from the European Copernicus Atmosphere Monitoring Service (CAMS) and ground assimilation. Covers any city, hill station (e.g. Gangtok, Shimla), village, or GPS coordinates globally.
   - **WAQI (World Air Quality Index / aqicn.org)**: Direct integration with 30,000+ official physical ground sensors from CPCB (Central Pollution Control Board) and State SPCBs with an instant free token.
   - **data.gov.in (CPCB Dataset)**: Real-time official Government of India Open Data platform API integration (`resource/3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69`).
   - **Calibrated Atmospheric Simulation**: Intelligent regional fallback ensuring seamless offline operation.

2. **Official Indian CPCB National AQI (NAQI) Engine**:
   - Real-time sub-index calculation for **PM2.5** and **PM10** according to official Central Pollution Control Board breakpoints.
   - Live category categorization: *Good (0-50)*, *Satisfactory (51-100)*, *Moderate (101-200)*, *Poor (201-300)*, *Very Poor (301-400)*, and *Severe (401-500+)*.
   - Live WHO guideline factor comparisons (e.g., *16.2× WHO 24h standard*).

3. **Gemini AI Atmospheric Health Companion**:
   - Embodies **Dr. Ananya Sharma** (Lead Atmospheric Scientist).
   - Real-time clinical and domestic protection advisories tailored for vulnerable family members:
     - **Dadi (72)** with chronic bronchial asthma.
     - **Kabir (4)** with toddler lung vulnerability.
   - Interactive chat with quick prompt pills (*Kabir's school route*, *N95 safe continuous wear*, *Areca Palm placement*, *Apartment sealing directives*).

4. **Authentic Cyber-Folk Design System**:
   - Folk aesthetics: Madhubani watermarks, Warli rhythm, Jharokha arched portals (`rounded-t-[2.5rem]`).
   - Color palette: Peacock Teal (`#1A6B6E`), Deep Terracotta (`#C85A32`), and Marigold Saffron (`#D67D1E`).
   - Radial toxicity gauge, live telemetry pills, and dynamic weather cards (Wind, Temperature, Inversion Lift Time).

5. **Universal Location Resolution & GPS**:
   - Query by any Indian city, district, hill station (*Gangtok, Delhi, Mumbai, Bengaluru, Pune, Shimla, Kolkata, etc.*) or coordinates (`lat, lon` / `lon, lat`).
   - 1-click GPS detection for immediate local atmospheric telemetry.

6. **Atmospheric Impact Calculator & 1-Click WhatsApp Broadcast**:
   - Interactive toggles: *Metro vs Car*, *Mop vs Broom*, *Diffuser vs Smoke*.
   - 1-Click WhatsApp Community Broadcast generator to share verified emergency advisories with neighborhood and RWA groups.

---

## 🔄 API Data Flow & Provider Routing

VayuMitra implements a resilient, multi-tiered fallback architecture to ensure users always receive accurate real-time air quality data without breaking when external government portals experience downtime or lack stations for specific cities.

### Flowchart: How the API Resolves Air Quality

```mermaid
flowchart TD
    A["Search Query (City or Coordinates)"] --> B{"Is WAQI_TOKEN in .env?"}
    B -- Yes --> C["Fetch Live CPCB Ground Station via WAQI"]
    B -- No --> D{"Is DATA_GOV_IN_API_KEY in .env?"}
    D -- Yes --> E["Fetch CPCB Dataset via data.gov.in"]
    D -- No --> F["Fetch Live Copernicus CAMS Telemetry via Open-Meteo (Zero Key)"]
    C -- "Offline / Station Missing" --> F
    E -- "Offline / Station Missing" --> F
    F --> G["Calculate Official Indian CPCB NAQI (PM2.5 & PM10 Breakpoints)"]
    G --> H["Render Live AQI, Weather & Gemini Advisory in UI"]
```

### Detailed Execution Flow:

1. **Input Parsing & Geocoding**:
   - The user inputs a city name (e.g., `Gangtok`) or coordinates (`28.6508, 77.3152`).
   - City names are normalized; known Indian cities use the local coordinates database first, and other locations are geocoded via Open-Meteo.

2. **Step 1: Check WAQI Ground Sensors**:
   - If `WAQI_TOKEN` is present in `.env`, the backend queries the WAQI feed for the city or GPS radius.
   - If a live physical CPCB/SPCB ground monitor is found, it extracts live PM2.5, PM10, temperature, and wind.

3. **Step 2: Check data.gov.in (CPCB Dataset)**:
   - If `DATA_GOV_IN_API_KEY` is configured and WAQI was not used, the server queries the Government of India CPCB dataset (`resource/3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69`).

4. **Step 3: Open-Meteo Live Engine (Default — Zero API Key)**:
   - If neither token is provided (or if government sensors are offline / have no station for that town/hill station), the backend queries **Open-Meteo Air Quality & Weather API**.
   - Weather is fetched independently of the AQI provider; Open-Meteo air and weather requests run in parallel when both are needed.
   - Provides live PM2.5, PM10, NO₂, Ozone, SO₂, CO, plus ambient temperature, humidity, and wind speed.
   - **Cost:** 100% Free, no signup or key required.

5. **Step 4: CPCB NAQI Calculation**:
   - Raw PM2.5 and PM10 concentrations are processed through the official Indian CPCB piecewise linear sub-index formula.
   - The maximum sub-index determines the final National Air Quality Index (NAQI) and health advisory level.

6. **Step 5: AI Health Guidance & UI Delivery**:
   - The verified atmospheric telemetry is piped into Google Gemini (Dr. Ananya Sharma) to generate real-time family health advice for Kabir and Dadi.

---

## 🔑 Environment Configuration (`.env`)

Configure your keys in the [`.env`](file:///d:/code/practice/vayu-mitra/.env) file in the root directory (refer to [`.env.example`](file:///d:/code/practice/vayu-mitra/.env.example)):

```env
# =====================================================================
# 1. LIVE AQI ENGINES (CHOOSE ONE OR USE THE ZERO-CONFIG DEFAULT)
# =====================================================================

# OPTION A: Open-Meteo (ACTIVE BY DEFAULT)
# - No key needed! Works out of the box with zero setup.
# - Covers all Indian cities, hill stations, and villages.

# OPTION B: WAQI / aqicn.org (Official CPCB/SPCB Ground Sensor Stations)
# - Free Instant Token in 10 seconds: https://aqicn.org/data-platform/token/
WAQI_TOKEN=your_waqi_token_here

# OPTION C: data.gov.in (Government of India Open Data Portal)
# - Free API Key: https://data.gov.in/
DATA_GOV_IN_API_KEY=your_data_gov_in_api_key_here

# =====================================================================
# 2. GEMINI AI COMPANION (OPTIONAL)
# =====================================================================
# For dynamic, personalized atmospheric health advice:
# Get free API key: https://aistudio.google.com/
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-1.5-flash

# =====================================================================
# 3. SERVER CONFIGURATION
# =====================================================================
PORT=8000
HOST=0.0.0.0
```

---

## 🚀 Running the Server

Run any of the following from the project directory:

**Windows Batch Launcher:**
```bat
start.bat
```

**PowerShell:**
```powershell
.\start.ps1
```

**Direct Python:**
```bash
python server.py
```

Open your browser at:
👉 **[http://localhost:8000](http://localhost:8000)**

---

## 🧪 Running Unit & Integration Tests

Run the test suite to verify CPCB calculations, city cleaning, and multi-provider pipelines:

```bash
python test_unit.py
```

Expected output:
```text
=== TEST 1: CPCB AQI Calculation ===
PM2.5=242.8, PM10=418.0 -> AQI: 395 Category: Very Poor

=== TEST 2: City Cleaning & Coordinate Parsing ===
clean_city_name tests passed successfully!

=== TEST 3: Himalayan & Hill Stations (Gangtok, Shimla, etc.) ===
Gangtok AQI: 34 Category: Good (Pristine Alpine Air)

=== TEST 3B: Multi-City Specific Data Verification (Mumbai, Bengaluru, Pune) ===

=== TEST 3C: Multi-Provider Verification ===
Multi-provider availability: {'open_meteo': 'Active (Zero-Key Free Live Stream)', ...}

=== ALL UNIT LOGIC TESTS PASSED ===
```

---

## 📡 API Endpoints Reference

| Endpoint | Method | Description |
|---|---|---|
| `/api/air-quality?city={cityName}` | `GET` | Fetches live telemetry, CPCB NAQI, and weather for any city (e.g. Gangtok, Delhi, Mumbai) |
| `/api/air-quality?coordinates={lon},{lat}&radius={m}` | `GET` | Queries live telemetry near GPS coordinates |
| `/api/air-quality?station={id}` | `GET` | Fetches telemetry for a specific strategic ground station |
| `/api/stations` | `GET` | Returns list of strategic and nearby monitoring stations |
| `/api/gemini/advisory` | `POST` | Generates AI health directives using live PM2.5/PM10 context |
| `/api/health` | `GET` | Health check and diagnostics for all configured providers |
| `/api/config` | `GET` | Reports status of active providers (Open-Meteo, WAQI, data.gov.in, Gemini) |

---

## ☁️ Deploying to Google Cloud Platform (GCP)

VayuMitra is fully containerized and pre-configured for **Google Cloud Run** (Recommended — serverless, scales to zero, free tier covers 2 million requests/month) and **Google App Engine**.

### Option 1: Deploy to Google Cloud Run (Recommended)

Google Cloud Run builds the container automatically via Cloud Build and provisions a public HTTPS URL:

```bash
# 1. Login to Google Cloud
gcloud auth login

# 2. Set your active project
gcloud config set project YOUR_PROJECT_ID

# 3. Deploy directly from the source directory
gcloud run deploy vayumitra \
  --source . \
  --region asia-south1 \
  --allow-unauthenticated \
  --set-env-vars "GEMINI_MODEL=gemini-1.5-flash"
```

> **Tip:** If you have configured `WAQI_TOKEN`, `DATA_GOV_IN_API_KEY`, or `GEMINI_API_KEY`, pass them in `--set-env-vars` or manage them securely via GCP Secret Manager:
> ```bash
> gcloud run deploy vayumitra \
>   --source . \
>   --region asia-south1 \
>   --allow-unauthenticated \
>   --set-env-vars "WAQI_TOKEN=your_token,GEMINI_API_KEY=your_key"
> ```

### Option 2: Deploy to Google App Engine

```bash
# Deploy using the included app.yaml
gcloud app deploy app.yaml
```


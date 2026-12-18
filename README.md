# 🌡️ IoT Sensor Monitoring System

A real-time IoT monitoring system using an ESP8266, DHT11, IR and PIR sensors, and an ESP32-CAM for motion-triggered photos. Sensor readings and captures are sent to the cloud backend.

## 🌐 Live Demo

| Component | URL |
|-----------|-----|
| **Frontend (Dashboard)** | [https://final-project-mauve-ten.vercel.app](https://final-project-mauve-ten.vercel.app) |
| **Backend (API)** | [https://final-project-l5ws-one.vercel.app](https://final-project-l5ws-one.vercel.app) |
| **API Endpoints** | [/api/v1/sensors](https://final-project-l5ws-one.vercel.app/api/v1/sensors) |

---

## 📊 System Architecture

```mermaid
graph TB
    subgraph Hardware["🔧 Hardware Layer"]
        ESP[ESP8266 NodeMCU]
        CAM[ESP32-CAM]
        DHT[DHT11 Sensor]
        IR[IR Sensor]
        PIR[PIR Sensor]
        BUZ[Buzzer]
    end
    
    subgraph Cloud["☁️ Cloud Services"]
        RAIL[Railway<br/>Python Backend]
        VER[Vercel<br/>React Frontend]
        DB[(SQLite DB)]
    end
    
    subgraph User["👤 End User"]
        BROWSER[Web Browser]
        MOBILE[Mobile Device]
    end
    
    DHT -->|Temperature<br/>Humidity| ESP
    IR -->|Obstacle Detection| ESP
    PIR -->|Motion signal| ESP
    PIR -->|Motion signal| CAM
    ESP -->|Temperature alarm| BUZ
    
    ESP -->|HTTPS POST<br/>JSON Data| RAIL
    CAM -->|HTTPS POST<br/>JPEG image| RAIL
    RAIL --> DB
    RAIL -->|REST API| VER
    
    VER --> BROWSER
    VER --> MOBILE
    
    style ESP fill:#e74c3c,color:#fff
    style CAM fill:#16a085,color:#fff
    style RAIL fill:#8e44ad,color:#fff
    style VER fill:#2c3e50,color:#fff
    style DHT fill:#3498db,color:#fff
    style IR fill:#f39c12,color:#fff
```

---

## 🔌 Hardware Components

### ESP8266 NodeMCU
- **Microcontroller**: ESP8266 (32-bit, 80MHz)
- **WiFi**: 802.11 b/g/n
- **Flash**: 4MB
- **Operating Voltage**: 3.3V
- **Digital I/O Pins**: 17

### ESP32-CAM (AI Thinker)
- **Camera**: Built-in OV2640 camera
- **Supply**: Stable 5V input
- **PIR input**: GPIO13
- **microSD**: Not used in this setup

### DHT11 Temperature & Humidity Sensor
| Specification | Value |
|---------------|-------|
| Temperature Range | 0-50°C |
| Temperature Accuracy | ±2°C |
| Humidity Range | 20-90% RH |
| Humidity Accuracy | ±5% RH |
| Sampling Rate | 1Hz |

### IR Motion Sensor (Obstacle Detection)
| Specification | Value |
|---------------|-------|
| Operating Voltage | 3.3V - 5V |
| Detection Range | 2-30cm |
| Output | Digital (HIGH/LOW) |
| Active State | LOW when obstacle detected |

### Buzzer
- **Control pin**: ESP8266 D5
- **Triggers**: IR detection
- **Connection**: Use a suitable driver/module; do not connect an unrated buzzer directly to a GPIO

---

## 🔗 Circuit Connections

```
ESP8266 NodeMCU Pinout:
┌─────────────────────────────────────┐
│                                     │
│   DHT11          IR Sensor          │
│   ┌───┐          ┌───┐              │
│   │ S ├──────────┤ D2│              │
│   │ + ├──────────┤3V3│              │
│   │ - ├──────────┤GND│              │
│   └───┘          └───┘              │
│                                     │
│   IR Sensor      PIR Sensor         │
│   ┌───┐          ┌───┐              │
│   │OUT├──────────┤ D6│              │
│   │VCC├──────────┤3V3│   OUT ── D1  │
│   │GND├──────────┤GND│              │
│   └───┘          └───┘              │
└─────────────────────────────────────┘
```

| Component | ESP8266 Pin |
|-----------|-------------|
| DHT11 Data | D2 |
| IR Sensor OUT | D6 |
| PIR OUT | D1 and ESP32-CAM GPIO13 |
| Buzzer driver input | D5 |
| Sensor VCC | 3.3V (PIR module may use 5V) |
| GND | Common ground |

### ESP8266 with ESP32-CAM and PIR

The ESP8266 reads the DHT11 and IR sensor and sends sensor readings to the
backend. The PIR output is connected to both the ESP8266 and ESP32-CAM. The
ESP32-CAM captures and uploads a photo when that PIR output goes HIGH. Both
boards connect to Wi-Fi; no UART link between the boards is needed.

| Component | Connection |
|-----------|------------|
| DHT11 DATA | ESP8266 D2 |
| DHT11 VCC / GND | ESP8266 3V3 / GND |
| IR sensor OUT | ESP8266 D6 |
| IR sensor VCC / GND | ESP8266 3V3 / GND |
| PIR OUT | ESP8266 D1 and ESP32-CAM GPIO13 |
| PIR VCC / GND | 5V (typical HC-SR501) / common GND |
| ESP32-CAM power | Stable 5V supply and common GND |
| Buzzer control | ESP8266 D5; use only with a suitable driver/module |

Join the grounds of both boards and the PIR. Power the ESP8266 and ESP32-CAM
from their USB inputs or a suitable 5V supply; do not connect separate 5V
outputs together. Confirm the PIR OUT signal is 3.3V-safe. The camera is built
into the ESP32-CAM, and its microSD slot is not used.

The ESP8266 buzzer output activates when the IR sensor detects an object.
PIR readings remain available for telemetry.
Do not connect a bare two-wire buzzer directly to a GPIO unless its rating is
within the board's output limits; use a suitable driver.

For PlatformIO, select `nodemcuv2` for the ESP8266 firmware and `esp32cam` for
the camera firmware. Set Wi-Fi credentials in both source files. In
both source files, set the backend host's PEM root CA in `BACKEND_ROOT_CA` so
HTTPS certificate verification can succeed. In
`arduino/sensor_esp32cam.cpp`, also set the same long random upload token
configured as `CAMERA_UPLOAD_TOKEN` on the backend.

The camera upload endpoint accepts JPEG files up to 2 MiB:
`POST /api/v1/camera/captures`. Its response includes an `image_url` that can
be used to retrieve the image. `GET /api/v1/camera/captures` lists recent
captures for the dashboard's "Motion photos" section. Images are stored in the
database (`DATABASE_URL`), so use a persistent database such as PostgreSQL in
production; the SQLite file on Vercel is temporary.

---

## 📁 Project Structure

```
final-project/
├── arduino/
│   ├── sensor_esp8266.cpp    # ESP8266 sensor firmware
│   └── sensor_esp32cam.cpp   # ESP32-CAM PIR-triggered photo firmware
│
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py           # FastAPI application
│   │   ├── database.py       # SQLAlchemy setup
│   │   ├── models.py         # Database models
│   │   ├── schema.py         # Pydantic schemas
│   │   └── api/
│   │       ├── __init__.py
│   │       └── routes.py     # API endpoints
│   ├── requirements.txt
│   └── Procfile
│
├── frontend/
│   ├── src/
│   │   ├── App.tsx           # Main React component
│   │   ├── api.ts            # API client
│   │   ├── index.css         # Styles
│   │   └── components/
│   │       ├── SensorList.tsx
│   │       ├── SensorForm.tsx
│   │       ├── SensorChart.tsx
│   │       └── LiveStats.tsx
│   ├── package.json
│   └── vite.config.ts
│
├── render.yaml               # Render deployment config
└── README.md
```

---

## 🚀 Deployment

### Frontend - Vercel
- **Platform**: [Vercel](https://vercel.com)
- **Framework**: React + Vite
- **Auto-deploy**: On push to `main` branch
- **URL**: https://final-project-mauve-ten.vercel.app

### Backend - Railway
- **Platform**: [Railway](https://railway.app)
- **Framework**: FastAPI + Uvicorn
- **Database**: SQLite (ephemeral)
- **Auto-deploy**: On push to `main` branch
- **URL**: https://final-project-l5ws-one.vercel.app

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/v1/sensors` | Get all sensor readings |
| `POST` | `/api/v1/sensors` | Create new sensor reading |
| `DELETE` | `/api/v1/sensors/{id}` | Delete a sensor reading |
| `POST` | `/api/v1/camera/captures` | Upload a JPEG capture (requires `X-Camera-Token`, max 2 MiB) |
| `GET` | `/api/v1/camera/captures/{capture_id}` | Retrieve a captured JPEG |
| `GET` | `/` | Health check |

### Request Body (POST /api/v1/sensors)
```json
{
  "temperature": 25.5,
  "humidity": 65.0,
  "predicted_temperature": 26.0,
  "ir_detected": false,
  "pir_detected": false
}
```

### Response
```json
{
  "id": 1,
  "temperature": 25.5,
  "humidity": 65.0,
  "predicted_temperature": 26.0,
  "ir_detected": false,
  "pir_detected": false,
  "timestamp": "2026-06-04T05:30:00Z"
}
```

---

## 🛠️ Local Development

### Backend
```bash
cd backend
pip install -r requirements.txt
uvicorn app:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

### Arduino

#### VS Code with PlatformIO

1. Open this repository in VS Code.
2. Install the recommended **PlatformIO IDE** extension.
3. Update the Wi-Fi credentials in both firmware source files.
4. Connect the NodeMCU through a USB data cable.
5. Click **PlatformIO: Upload** from the PlatformIO toolbar.
6. Open **PlatformIO: Serial Monitor** to view output at 115200 baud.

The board and library configuration is stored in `platformio.ini`.

Select `nodemcuv2` for `arduino/sensor_esp8266.cpp` or `esp32cam` for
`arduino/sensor_esp32cam.cpp`.

#### Arduino IDE

The firmware uses the PlatformIO targets above so each board builds only its
own source file.

---

## 📈 Data Flow

```mermaid
sequenceDiagram
    participant ESP as ESP8266
    participant CAM as ESP32-CAM
    participant DHT as DHT11
    participant IR as IR Sensor
    participant PIR as PIR Sensor
    participant API as Railway API
    participant DB as SQLite
    participant UI as Vercel Frontend
    participant User as User
    
    loop Every 20 seconds
        ESP->>DHT: Read temperature & humidity
        DHT-->>ESP: Return values
        ESP->>IR: Check motion status
        IR-->>ESP: Return detection state
        ESP->>API: POST /api/v1/sensors
        API->>DB: Store reading
        DB-->>API: Confirm
        API-->>ESP: 200 OK
    end

    PIR-->>ESP: Motion signal
    PIR-->>CAM: Motion signal
    CAM->>API: POST /api/v1/camera/captures (JPEG)
    API-->>CAM: Capture URL
    
    User->>UI: Open dashboard
    UI->>API: GET /api/v1/sensors
    API->>DB: Query readings
    DB-->>API: Return data
    API-->>UI: JSON response
    UI-->>User: Display charts & stats
```

---

## ⚡ Features

- ✅ Real-time temperature monitoring
- ✅ Humidity tracking
- ✅ IR buzzer alert (driver required)
- ✅ ESP32-CAM snapshots on PIR motion
- ✅ Predicted temperature calculation
- ✅ Live dashboard with auto-refresh
- ✅ Historical data visualization
- ✅ Responsive web design
- ✅ Cloud-deployed (always accessible)
- ✅ Auto-reconnect on WiFi loss
- ✅ Error handling without fabricated sensor readings

---

## 🔧 Configuration

### WiFi Settings (Arduino)
```cpp
const char* ssid = "Your_WiFi_Name";
const char* password = "Your_WiFi_Password";
```

### Backend URL (Arduino)
```cpp
const char* backendUrl = "https://final-project-l5ws-one.vercel.app/api/v1/sensors";
```

### Environment Variables

**Backend (Railway)**:
| Variable | Value |
|----------|-------|
| `DATABASE_URL` | `sqlite:///./sensor.db` |
| `FRONTEND_URL` | `https://final-project-mauve-ten.vercel.app` |
| `CAMERA_UPLOAD_TOKEN` | Same long random value configured in the ESP32-CAM firmware |

**Frontend (Vercel)**:
| Variable | Value |
|----------|-------|
| `VITE_API_URL` | `https://final-project-l5ws-one.vercel.app` |

---

## 📷 Screenshots

### Dashboard
The web dashboard displays:
- Current temperature and humidity
- Average readings
- Min/Max ranges
- Total readings count
- Real-time chart
- Sensor reading history with IR detection status

### IR Detection Alert
When motion is detected:
- Buzzer sounds on ESP8266
- Dashboard shows red "Detected!" badge with pulse animation
- Reading is immediately sent to server

---

## 🤝 Tech Stack

| Layer | Technology |
|-------|------------|
| **Hardware** | ESP8266, ESP32-CAM, DHT11, IR sensor, PIR sensor |
| **Firmware** | Arduino C++ |
| **Backend** | Python, FastAPI, SQLAlchemy |
| **Frontend** | React, TypeScript, Vite |
| **Styling** | CSS3 |
| **Database** | SQLite |
| **Hosting** | Vercel (Frontend), Railway (Backend) |

---

## 📝 License

MIT License - Feel free to use this project for learning and development.

---

## 👩‍💻 Author

Built as a final project demonstrating IoT + Full-stack development.

**Live URLs**:
- 🌐 Dashboard: https://final-project-mauve-ten.vercel.app
- 🔌 API: https://final-project-l5ws-one.vercel.app/api/v1/sensors
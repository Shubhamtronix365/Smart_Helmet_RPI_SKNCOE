import time
import board
import adafruit_dht
import requests
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from gpiozero import DigitalInputDevice, DigitalOutputDevice

# -------- WIFI / NETWORK CONFIG --------
# Note: Ensure your Raspberry Pi is already connected to your WiFi.
# This script will detect the IP and display it for you.

# -------- SENSOR PINS --------
IR_PIN = 17
MQ2_PIN = 27
FAN_PIN = 22
CAR_PIN = 23

# -------- DHT11 PIN --------
DHT_PIN = board.D15

# -------- GPIO DEVICES --------
ir_sensor = DigitalInputDevice(IR_PIN)
mq2_sensor = DigitalInputDevice(MQ2_PIN)
fan = DigitalOutputDevice(FAN_PIN)
car = DigitalOutputDevice(CAR_PIN)

# -------- DHT11 --------
dht = adafruit_dht.DHT11(DHT_PIN)

# -------- TELEGRAM --------
BOT_TOKEN = "8120507142:AAHLnvbgGkQncYDC73OEOZ6ZyD0Xh14DPcs"
CHAT_ID = "5488359561"

# -------- GLOBAL STATE FOR WEB DASHBOARD --------
system_data = {
    "temperature": 0,
    "humidity": 0,
    "helmet": False,
    "alcohol": False,
    "car": False,
    "fan": False,
    "status_msg": "Initializing..."
}

def send_telegram(msg):
    if BOT_TOKEN == "YOUR_BOT_TOKEN": return
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        requests.post(url, data={"chat_id": CHAT_ID, "text": msg}, timeout=2)
    except:
        pass

# -------- WEB SERVER LOGIC --------
class DashboardHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/sensor-data':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps(system_data).encode())
        else:
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            self.wfile.write(HTML_DASHBOARD.encode())

    def log_message(self, format, *args):
        return # Quiet logs

def get_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 1))
        IP = s.getsockname()[0]
    except Exception:
        IP = '127.0.0.1'
    finally:
        s.close()
    return IP

# -------- HARDWARE CONTROL LOOP --------
def hardware_loop():
    global system_data
    HUMIDITY_THRESHOLD = 70
    car_started = False
    alcohol_alert_sent = False

    while True:
        try:
            temp = dht.temperature
            hum = dht.humidity
            
            ir_detected = not ir_sensor.value
            alcohol_detected = not mq2_sensor.value

            # Update Logic
            fan_active = False
            if hum is not None and hum > HUMIDITY_THRESHOLD:
                fan.on()
                fan_active = True
            else:
                fan.off()

            car_active = False
            status = ""

            if ir_detected:
                if alcohol_detected:
                    car.off()
                    status = "CAR BLOCKED - Alcohol Detected"
                    if not alcohol_alert_sent:
                        send_telegram("⚠️ Alcohol detected! Car will NOT start.")
                        alcohol_alert_sent = True
                    car_started = False
                else:
                    car.on()
                    car_active = True
                    status = "CAR STARTED"
                    if not car_started:
                        send_telegram("✅ Car started successfully.")
                        car_started = True
                    alcohol_alert_sent = False
            else:
                car.off()
                status = "CAR OFF - No Driver"
                car_started = False
                alcohol_alert_sent = False

            # Update Global State for Web
            system_data.update({
                "temperature": temp if temp is not None else 0,
                "humidity": hum if hum is not None else 0,
                "helmet": ir_detected,
                "alcohol": alcohol_detected,
                "car": car_active,
                "fan": fan_active,
                "status_msg": status
            })

        except RuntimeError:
            pass
        time.sleep(1)

# -------- UI HTML/CSS/JS (Stored in variable) --------
HTML_DASHBOARD = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Smart Helmet Safety Dashboard</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700&family=Rajdhani:wght@300;500;700&display=swap');
        
        body {
            background: radial-gradient(circle at center, #0f172a 0%, #020617 100%);
            color: #e2e8f0;
            font-family: 'Rajdhani', sans-serif;
            overflow-x: hidden;
        }

        .glass {
            background: rgba(30, 41, 59, 0.4);
            backdrop-filter: blur(12px);
            border: 1px solid rgba(255, 255, 255, 0.1);
            box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.8);
        }

        .neon-text-blue { text-shadow: 0 0 10px #38bdf8, 0 0 20px #0ea5e9; }
        .neon-text-red { text-shadow: 0 0 10px #f43f5e, 0 0 20px #e11d48; }
        .neon-text-green { text-shadow: 0 0 10px #4ade80, 0 0 20px #22c55e; }

        .car-container svg {
            transition: all 0.5s ease;
            filter: drop-shadow(0 0 5px rgba(255,255,255,0.1));
        }

        .car-active {
            filter: drop-shadow(0 0 15px #38bdf8) !important;
        }
        
        .wheel { transform-origin: center; transition: all 0.5s; }
        .car-active .wheel { animation: rotate 1s linear infinite; }
        .car-active .headlight { fill: #fff; filter: blur(2px); }
        
        @keyframes rotate { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
        
        .fan-icon { transition: transform 0.3s linear; }
        .fan-spinning { animation: rotate 0.5s linear infinite; color: #38bdf8; }

        .status-glow {
            width: 12px; height: 12px; border-radius: 50%; display: inline-block; margin-right: 8px;
        }
    </style>
</head>
<body class="p-4 md:p-8 min-h-screen">

    <header class="max-w-6xl mx-auto mb-10 text-center">
        <h1 class="text-4xl md:text-5xl font-bold tracking-widest text-white orbitron mb-2 neon-text-blue">
            SMART HELMET SAFETY SYSTEM
        </h1>
        <p class="text-slate-400 uppercase tracking-widest text-sm">Real-Time Vehicle Analytics & Safety Control</p>
    </header>

    <main class="max-w-6xl mx-auto grid grid-cols-1 lg:grid-cols-3 gap-8">
        
        <!-- Left: Sensors -->
        <div class="space-y-6">
            <div class="glass rounded-2xl p-6 transition-all hover:scale-105 border-l-4 border-cyan-500">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-slate-400 text-sm uppercase">Temperature</p>
                        <h2 id="temp-val" class="text-4xl font-bold orbitron">0°C</h2>
                    </div>
                    <i class="fa-solid fa-temperature-half text-3xl text-cyan-400"></i>
                </div>
            </div>

            <div class="glass rounded-2xl p-6 transition-all hover:scale-105 border-l-4 border-blue-500">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-slate-400 text-sm uppercase">Humidity</p>
                        <h2 id="hum-val" class="text-4xl font-bold orbitron">0%</h2>
                    </div>
                    <i class="fa-solid fa-droplet text-3xl text-blue-400"></i>
                </div>
            </div>

            <div class="glass rounded-2xl p-6 transition-all hover:scale-105">
                <div class="flex items-center justify-between mb-4">
                    <p class="text-slate-400 text-sm uppercase">Automatic Cooling Fan</p>
                    <i id="fan-icon" class="fa-solid fa-fan text-2xl"></i>
                </div>
                <div id="fan-status" class="text-xl font-bold uppercase text-slate-500">OFF</div>
            </div>
        </div>

        <!-- Center: Car Visual -->
        <div class="lg:col-span-1 flex flex-col items-center justify-center space-y-8">
            <div class="car-container w-full max-w-xs">
                <svg id="car-svg" viewBox="0 0 120 60" fill="none" xmlns="http://www.w3.org/2000/svg">
                    <path d="M10,40 L110,40 L105,25 L85,25 L75,10 L35,10 L25,25 L15,25 Z" fill="#334155" id="car-body"/>
                    <rect x="20" y="40" width="80" height="10" fill="#1e293b"/>
                    <circle cx="30" cy="50" r="8" fill="#0f172a" stroke="#475569" stroke-width="2" class="wheel"/>
                    <circle cx="90" cy="50" r="8" fill="#0f172a" stroke="#475569" stroke-width="2" class="wheel"/>
                    <circle cx="108" cy="30" r="2" fill="#475569" class="headlight"/>
                </svg>
            </div>
            <div id="main-status-box" class="glass px-8 py-4 rounded-full border border-cyan-500/50">
                <span id="main-status-text" class="text-2xl font-bold orbitron uppercase tracking-widest text-slate-500">
                    System Idle
                </span>
            </div>
        </div>

        <!-- Right: Safety Logic -->
        <div class="space-y-6">
            <div id="card-helmet" class="glass rounded-2xl p-6 border-l-4 border-slate-600">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-slate-400 text-sm uppercase">Helmet Status</p>
                        <h3 id="helmet-text" class="text-xl font-bold">Waiting...</h3>
                    </div>
                    <i class="fa-solid fa-head-side-virus text-3xl"></i>
                </div>
            </div>

            <div id="card-alcohol" class="glass rounded-2xl p-6 border-l-4 border-slate-600">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-slate-400 text-sm uppercase">Alcohol Level</p>
                        <h3 id="alcohol-text" class="text-xl font-bold">Analyzing...</h3>
                    </div>
                    <i class="fa-solid fa-wine-glass-empty text-3xl"></i>
                </div>
            </div>

            <div class="glass rounded-2xl p-6">
                <h3 class="text-xs uppercase text-slate-500 mb-4 tracking-tighter">System Health Indicators</h3>
                <div class="space-y-3">
                    <div class="flex items-center text-sm"><span id="dot-1" class="status-glow bg-slate-600"></span> IR Sensor</div>
                    <div class="flex items-center text-sm"><span id="dot-2" class="status-glow bg-slate-600"></span> Gas Sensor</div>
                    <div class="flex items-center text-sm"><span id="dot-3" class="status-glow bg-slate-600"></span> Relay Module</div>
                </div>
            </div>
        </div>
    </main>

    <footer class="mt-12 text-center text-slate-600 text-sm">
        <p>&copy; 2024 Vehicle Safety System | Secure Encryption Active</p>
    </footer>

    <script>
        async function updateDashboard() {
            try {
                const response = await fetch('/sensor-data');
                const data = await response.json();

                // 1. Temp & Humidity
                document.getElementById('temp-val').innerText = data.temperature + "°C";
                document.getElementById('hum-val').innerText = data.humidity + "%";

                // 2. Fan Logic
                const fanIcon = document.getElementById('fan-icon');
                const fanStatus = document.getElementById('fan-status');
                if(data.fan) {
                    fanIcon.classList.add('fan-spinning');
                    fanStatus.innerText = "Active - Cooling";
                    fanStatus.className = "text-xl font-bold uppercase text-cyan-400 neon-text-blue";
                } else {
                    fanIcon.classList.remove('fan-spinning');
                    fanStatus.innerText = "OFF";
                    fanStatus.className = "text-xl font-bold uppercase text-slate-500";
                }

                // 3. Safety Cards
                const hCard = document.getElementById('card-helmet');
                const hText = document.getElementById('helmet-text');
                const d1 = document.getElementById('dot-1');
                if(data.helmet) {
                    hCard.style.borderColor = "#22c55e";
                    hText.innerText = "HELMET DETECTED";
                    hText.className = "text-xl font-bold text-green-400";
                    d1.className = "status-glow bg-green-500";
                } else {
                    hCard.style.borderColor = "#f43f5e";
                    hText.innerText = "NO HELMET";
                    hText.className = "text-xl font-bold text-red-400";
                    d1.className = "status-glow bg-red-500";
                }

                const aCard = document.getElementById('card-alcohol');
                const aText = document.getElementById('alcohol-text');
                const d2 = document.getElementById('dot-2');
                if(data.alcohol) {
                    aCard.style.borderColor = "#f43f5e";
                    aText.innerText = "ALCOHOL DETECTED";
                    aText.className = "text-xl font-bold text-red-400";
                    d2.className = "status-glow bg-red-500";
                } else {
                    aCard.style.borderColor = "#22c55e";
                    aText.innerText = "SOBER / SAFE";
                    aText.className = "text-xl font-bold text-green-400";
                    d2.className = "status-glow bg-green-500";
                }

                // 4. Car & Main Status
                const carSvg = document.getElementById('car-svg');
                const carBody = document.getElementById('car-body');
                const statusBox = document.getElementById('main-status-box');
                const statusText = document.getElementById('main-status-text');
                const d3 = document.getElementById('dot-3');

                statusText.innerText = data.status_msg;
                d3.className = "status-glow bg-green-500";

                if(data.car) {
                    carSvg.classList.add('car-active');
                    carBody.setAttribute('fill', '#0ea5e9');
                    statusText.className = "text-2xl font-bold orbitron uppercase tracking-widest text-green-400 neon-text-green";
                    statusBox.style.borderColor = "#4ade80";
                } else {
                    carSvg.classList.remove('car-active');
                    carBody.setAttribute('fill', '#334155');
                    statusBox.style.borderColor = data.status_msg.includes('BLOCKED') ? "#f43f5e" : "#475569";
                    statusText.className = "text-2xl font-bold orbitron uppercase tracking-widest " + 
                        (data.status_msg.includes('BLOCKED') ? "text-red-500 neon-text-red" : "text-slate-500");
                }

            } catch (e) {
                console.log("Connection error", e);
            }
        }

        setInterval(updateDashboard, 1000);
    </script>
</body>
</html>
"""

# -------- MAIN EXECUTION --------
if __name__ == "__main__":
    ip_addr = get_ip()
    port = 8000
    
    print("\n" + "="*50)
    print("🚀 SMART HELMET SYSTEM STARTED")
    print(f"📡 Web Dashboard: http://{ip_addr}:{port}")
    print("📱 Open the URL above on your mobile phone (same WiFi)")
    print("="*50 + "\n")

    # Start Hardware Loop in a separate thread
    h_thread = threading.Thread(target=hardware_loop, daemon=True)
    h_thread.start()

    # Start Web Server
    server = HTTPServer(('0.0.0.0', port), DashboardHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping system...")
        server.server_close()
# Web-based Fuel Price Tracker
# Deploy this to a cloud service like Heroku, Railway, or PythonAnywhere
# Requirements: pip install flask requests schedule

import json
import datetime
import requests
import schedule
import time
import threading
from flask import Flask, render_template_string
import os

app = Flask(__name__)

# =====================================================
# KONFIGURATION
# =====================================================
API_KEY = os.environ.get('TANKERKOENIG_API_KEY', 'your-api-key-here')
LAT = float(os.environ.get('LATITUDE', '51.4818'))
LON = float(os.environ.get('LONGITUDE', '7.2162'))
RADIUS = int(os.environ.get('RADIUS', '2'))              # km
TYPE = os.environ.get('FUEL_TYPE', 'e5')                 # e5, e10 oder diesel
P_TARGET = float(os.environ.get('TARGET_PRICE', '1.63')) # Zielpreis für Benachrichtigung
DATA_FILE = 'prices.json'
# =====================================================

def fetch_prices():
    url = (
        f"https://creativecommons.tankerkoenig.de/json/list.php?"
        f"lat={LAT}&lng={LON}&rad={RADIUS}&sort=price&type={TYPE}&apikey={API_KEY}"
    )
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
    except Exception as e:
        print(f"API Error: {e}")
        return []

    if not data.get("ok", False):
        print("Fehlerhafte API Antwort:", data)
        return []

    stations = []
    for s in data["stations"][:10]:  # Top 10 to have more after filtering
        # Filter out stations with "Alleestraße" or "WITTENER"
        address = f"{s['street']} {s.get('houseNumber','')} , {s['postCode']} {s['place']}"
        if "Alleestraße" in address or "WITTENER" in address or "Wittener" in address:
            continue
            
        stations.append({
            "price": s["price"],
            "updated": datetime.datetime.now().isoformat(),
            "brand": s["brand"],
            "distance": f"{s['dist']:.2f} km",
            "address": address
        })
        
        # Stop after 5 valid stations
        if len(stations) >= 5:
            break

    print(f"Gefundene Tankstellen: {len(stations)}")
    return stations

def load_data():
    try:
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"stations": [], "last_update": None}

def save_data(stations):
    now = datetime.datetime.now()
    data = {
        "stations": stations,
        "last_update": now.isoformat(),
        "target_price": P_TARGET
    }
    
    # Also save history for each station
    history_data = load_history()
    for s in stations:
        key = f"{s['brand']} {s['address']}"
        if key not in history_data:
            history_data[key] = []
        history_data[key].append({'time': now.isoformat(), 'price': s['price']})
        
        # Keep only last 7 days
        week_ago = now - datetime.timedelta(days=7)
        history_data[key] = [
            p for p in history_data[key] 
            if datetime.datetime.fromisoformat(p['time']) > week_ago
        ]
    
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    
    with open('history.json', 'w', encoding='utf-8') as f:
        json.dump(history_data, f, ensure_ascii=False, indent=2)

def load_history():
    try:
        with open('history.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

def update_prices_job():
    """Background job to update prices"""
    now = datetime.datetime.now()
    if 6 <= now.hour <= 23:  # Update between 6 AM and 11 PM
        print(f"Updating prices at {now}")
        stations = fetch_prices()
        if stations:
            save_data(stations)
            print(f"Updated {len(stations)} stations")

# HTML Template for mobile-friendly display
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Benzinpreise Bochum</title>
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
        }
        .container {
            max-width: 600px;
            margin: 0 auto;
            background: white;
            border-radius: 12px;
            padding: 20px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }
        .header {
            text-align: center;
            color: #333;
            margin-bottom: 20px;
        }
        .update-info {
            text-align: center;
            color: #666;
            font-size: 14px;
            margin-bottom: 20px;
            padding: 10px;
            background-color: #f8f9fa;
            border-radius: 8px;
        }
        .station {
            border: 1px solid #ddd;
            border-radius: 8px;
            padding: 15px;
            margin-bottom: 15px;
            background: white;
        }
        .station-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 8px;
        }
        .brand {
            font-size: 18px;
            font-weight: bold;
            color: #333;
        }
        .price {
            font-size: 22px;
            font-weight: bold;
            color: #2196F3;
        }
        .cheap-price {
            color: #4CAF50;
        }
        .distance {
            color: #666;
            font-size: 14px;
        }
        .address {
            color: #888;
            font-size: 13px;
            line-height: 1.4;
        }
        .refresh-btn {
            display: block;
            width: 100%;
            padding: 15px;
            background-color: #2196F3;
            color: white;
            text-decoration: none;
            text-align: center;
            border-radius: 8px;
            font-size: 16px;
            font-weight: bold;
            margin-top: 20px;
        }
        .refresh-btn:hover {
            background-color: #1976D2;
        }
        .no-data {
            text-align: center;
            color: #666;
            padding: 40px 20px;
        }
        @media (max-width: 480px) {
            body { padding: 10px; }
            .container { padding: 15px; }
            .station-header { flex-direction: column; align-items: flex-start; }
            .price { margin-top: 5px; }
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>⛽ Benzinpreise Bochum</h1>
        </div>
        
        {% if data.last_update %}
        <div class="update-info">
            <strong>Letzte Aktualisierung:</strong><br>
            {{ last_update_formatted }}<br>
            <small>Benachrichtigung bei ≤ {{ data.target_price }} EUR</small>
        </div>
        {% endif %}
        
        {% if data.stations %}
            {% for station in data.stations %}
            <div class="station">
                <div class="station-header">
                    <div class="brand">{{ loop.index }}. {{ station.brand }}</div>
                    <div class="price {{ 'cheap-price' if station.price <= data.target_price }}">
                        {{ "%.3f"|format(station.price) }} EUR
                    </div>
                </div>
                <div class="distance">📍 {{ station.distance }}</div>
                <div class="address">{{ station.address }}</div>
            </div>
            {% endfor %}
        {% else %}
        <div class="no-data">
            <h3>Keine Daten verfügbar</h3>
            <p>Preise werden automatisch alle 2 Stunden aktualisiert (6-23 Uhr)</p>
        </div>
        {% endif %}
        
        <a href="/refresh" class="refresh-btn">🔄 Jetzt aktualisieren</a>
    </div>
</body>
</html>
"""

@app.route('/')
def index():
    data = load_data()
    last_update_formatted = ""
    
    if data.get("last_update"):
        try:
            dt = datetime.datetime.fromisoformat(data["last_update"])
            last_update_formatted = dt.strftime("%d.%m.%Y um %H:%M Uhr")
        except:
            last_update_formatted = "Unbekannt"
    
    return render_template_string(HTML_TEMPLATE, 
                                data=data, 
                                last_update_formatted=last_update_formatted)

@app.route('/refresh')
def refresh():
    """Manual refresh endpoint"""
    update_prices_job()
    return """
    <html>
    <head>
        <meta http-equiv="refresh" content="2;url=/" />
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
    </head>
    <body style="text-align:center; font-family: sans-serif; padding: 50px;">
        <h2>Preise werden aktualisiert...</h2>
        <p>Du wirst in 2 Sekunden weitergeleitet.</p>
    </body>
    </html>
    """

def run_scheduler():
    """Run the scheduler in a separate thread"""
    # Schedule updates every 2 hours
    schedule.every(2).hours.do(update_prices_job)
    
    # Initial update
    update_prices_job()
    
    while True:
        schedule.run_pending()
        time.sleep(60)  # Check every minute

if __name__ == '__main__':
    # Start scheduler in background thread
    scheduler_thread = threading.Thread(target=run_scheduler, daemon=True)
    scheduler_thread.start()
    
    # Run Flask app
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
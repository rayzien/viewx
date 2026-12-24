import time
import random

# Core dictionary dataset storing geographical regions for dynamic interface simulation
GEOGRAPHIC_REGIONS = [
    {
        "country": "United States",
        "city": "New York",
        "code": "US-NY",
        "timezone": "America/New_York",
        "coord": {"latitude": 40.7128, "longitude": -74.0060},
        "locale": "en-US"
    },
    {
        "country": "Germany",
        "city": "Frankfurt",
        "code": "DE-HE",
        "timezone": "Europe/Berlin",
        "coord": {"latitude": 50.1107, "longitude": 8.6821},
        "locale": "de-DE"
    },
    {
        "country": "United Kingdom",
        "city": "London",
        "code": "GB-ENG",
        "timezone": "Europe/London",
        "coord": {"latitude": 51.5074, "longitude": -0.1278},
        "locale": "en-GB"
    },
    {
        "country": "Singapore",
        "city": "Singapore",
        "code": "SG-CENT",
        "timezone": "Asia/Singapore",
        "coord": {"latitude": 1.3521, "longitude": 103.8198},
        "locale": "en-SG"
    },
    {
        "country": "India",
        "city": "Mumbai",
        "code": "IN-MH",
        "timezone": "Asia/Kolkata",
        "coord": {"latitude": 19.0760, "longitude": 72.8777},
        "locale": "en-IN"
    },
    {
        "country": "Japan",
        "city": "Tokyo",
        "code": "JP-13",
        "timezone": "Asia/Tokyo",
        "coord": {"latitude": 35.6762, "longitude": 139.6503},
        "locale": "ja-JP"
    },
    {
        "country": "Canada",
        "city": "Toronto",
        "code": "CA-ON",
        "timezone": "America/Toronto",
        "coord": {"latitude": 43.6532, "longitude": -79.3832},
        "locale": "en-CA"
    }
]

class InfoSystem:
    def __init__(self):
        self.cooldown_active = False
        self.cooldown_remaining = 0
        # Default state: AUTO mode allows dynamic logic to take over; None/empty preserves defaults
        self.selected_region = "AUTO"  
        self.active_location = {"country": "System Idle", "city": "Awaiting Pipeline...", "code": "N/A"}
        self.last_clock_update = time.time()

    def capture_traffic_location(self, ip_address: str, force_rotate: bool = False):
        """Derives or maps an inbound processing node location target safely, honoring explicit user override."""
        # Check for explicit manual override
        if self.selected_region and self.selected_region != "AUTO":
            for region in GEOGRAPHIC_REGIONS:
                if region["code"] == self.selected_region:
                    self.active_location = region
                    return self.active_location

        # Proceed with automated assignment only if AUTO is selected
        if self.selected_region == "AUTO":
            if force_rotate or self.active_location.get("code") == "N/A":
                if ip_address in ["127.0.0.1", "localhost"]:
                    self.active_location = random.choice(GEOGRAPHIC_REGIONS)
                else:
                    idx = sum(ord(char) for char in ip_address) % len(GEOGRAPHIC_REGIONS)
                    self.active_location = GEOGRAPHIC_REGIONS[idx]
        
        # If no selection is made or AUTO is off, returns the existing default/previous state
        return self.active_location

    def trigger_cooldown_break(self, duration_seconds: int):
        """Actuates an internal cooling loop sequence step to protect automation integrity."""
        if duration_seconds > 0:
            self.cooldown_active = True
            self.cooldown_remaining = duration_seconds
            self.last_clock_update = time.time()
        else:
            self.cooldown_active = False
            self.cooldown_remaining = 0

    def decrement_cooldown_clock(self):
        """Reduces the remaining cooldown timer ticks accurately relative to real elapsed seconds."""
        if self.cooldown_active:
            now = time.time()
            elapsed = int(now - self.last_clock_update)
            if elapsed >= 1:
                self.cooldown_remaining = max(0, self.cooldown_remaining - elapsed)
                self.last_clock_update = now
                
            if self.cooldown_remaining <= 0:
                self.cooldown_remaining = 0
                self.cooldown_active = False
        return self.cooldown_remaining

# Instantiate global context engine reference
info_engine = InfoSystem()
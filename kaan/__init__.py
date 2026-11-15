"""KAAN - Kilowatt-Aware Asset Network (prototype).

Packages
--------
kaan.bearing   bearing defect frequencies and ISO 20816-3 severity zones
kaan.dsp       health-node feature extraction (envelope spectrum, velocity RMS)
kaan.packet    the 45-byte LoRa health packet (fits India's 51-byte IN865 cap)
kaan.signals   synthetic vibration + accelerometer sensor models
kaan.site      site / asset / tariff / shift-calendar configuration
kaan.gateway   the offline site gateway: rules, anomaly score, M&V ledger, APIs
kaan.twin      a 15-motor plant twin that stands in for the hardware and people
"""

__version__ = "0.1.0"

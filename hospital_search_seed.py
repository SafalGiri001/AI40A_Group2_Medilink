"""Seed canonical hospital and trauma center tables for MediLink search.

Run with: python hospital_search_seed.py
"""

from app.models.database import Database

SQL_CREATE_HOSPITALS = """
CREATE TABLE IF NOT EXISTS hospitals (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    address VARCHAR(200) NOT NULL,
    city VARCHAR(80) NOT NULL,
    category VARCHAR(100) NOT NULL DEFAULT 'General Hospital',
    phone VARCHAR(40) NOT NULL,
    is_24_7 TINYINT(1) NOT NULL DEFAULT 1,
    lat DECIMAL(9, 6) DEFAULT NULL,
    lng DECIMAL(9, 6) DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uniq_hospital_name_city (name, city)
)
"""

SQL_CREATE_TRAUMA_CENTERS = """
CREATE TABLE IF NOT EXISTS trauma_centers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    address VARCHAR(255) NOT NULL,
    latitude DOUBLE NOT NULL,
    longitude DOUBLE NOT NULL,
    phone VARCHAR(40) DEFAULT NULL,
    trauma_level VARCHAR(40) DEFAULT NULL,
    emergency_24_7 TINYINT(1) NOT NULL DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
"""

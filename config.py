import os
from typing import List

class Config:
    """Uygulama konfigürasyonu"""
    
    # Discord Bot ayarları
    DISCORD_TOKEN = os.getenv('DISCORD_TOKEN', '')
    DISCORD_GUILD_ID = int(os.getenv('DISCORD_GUILD_ID', '1413598653360246946'))
    ANNOUNCEMENT_CHANNEL_ID = int(os.getenv('ANNOUNCEMENT_CHANNEL_ID', '1413598653360246946'))
    WELCOME_CHANNEL_ID = int(os.getenv('WELCOME_CHANNEL_ID', '1410265994034937987'))
    LOG_CHANNEL_ID = int(os.getenv('LOG_CHANNEL_ID', '1414098882497085510'))
    
    # Web scraping ayarları
    SCRAPE_URL = os.getenv('SCRAPE_URL', 'https://antalya.edu.tr/tr/duyurular')
    SCRAPE_INTERVAL = int(os.getenv('SCRAPE_INTERVAL', '300'))  # 5 dakika
    
    # Veritabanı
    DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///duyuru_bot.db')
    
    # Flask ayarları
    SECRET_KEY = os.getenv('SESSION_SECRET', 'development-key-change-in-production')
    
    # Admin kullanıcıları (Discord ID'leri)
    ADMIN_USERS = [int(x.strip()) for x in os.getenv('ADMIN_USERS', '1413598653360246946').split(',') if x.strip()]
    
    # Duyuru filtreleme ayarları
    MIN_TITLE_LENGTH = 10
    MAX_TITLE_LENGTH = 200
    BLOCKED_KEYWORDS = ['test', 'deneme']
    
    # JSON dosya yolu
    POSTED_ANNOUNCEMENTS_FILE = 'data/posted_announcements.json'

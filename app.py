import os
import logging
import threading
import asyncio
from datetime import datetime
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase
from werkzeug.middleware.proxy_fix import ProxyFix
from config import Config

# Logging ayarları
logging.basicConfig(level=logging.DEBUG)

class Base(DeclarativeBase):
    pass

db = SQLAlchemy(model_class=Base)

# Flask uygulaması oluştur
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", Config.SECRET_KEY)
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

# Veritabanı konfigürasyonu
app.config["SQLALCHEMY_DATABASE_URI"] = Config.DATABASE_URL
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}

# Veritabanını başlat
db.init_app(app)

# Create model classes
from models import create_models
Duyuru, Ayarlar, Kullanici, DuyuruLog = create_models(db)

# Routes import etmeden önce veritabanını başlat
with app.app_context():
    db.create_all()

@app.route('/')
def index():
    """Ana sayfa"""
    try:
        duyurular = Duyuru.query.filter_by(aktif=True).order_by(Duyuru.tarih.desc()).limit(10).all()
        return render_template('index.html', duyurular=duyurular)
    except Exception as e:
        app.logger.error(f"Ana sayfa hatası: {e}")
        return render_template('index.html', duyurular=[])

@app.route('/duyurular')
def duyurular():
    """Tüm duyurular"""
    try:
        sayfa = request.args.get('sayfa', 1, type=int)
        kategori = request.args.get('kategori', '')
        
        query = Duyuru.query.filter_by(aktif=True)
        
        if kategori:
            query = query.filter_by(kategori=kategori)
        
        duyurular = query.order_by(Duyuru.tarih.desc()).paginate(
            page=sayfa, per_page=20, error_out=False
        )
        
        kategoriler = db.session.query(Duyuru.kategori).distinct().all()
        kategoriler = [k[0] for k in kategoriler if k[0]]
        
        return render_template('duyurular.html', 
                             duyurular=duyurular, 
                             kategoriler=kategoriler,
                             secili_kategori=kategori)
    except Exception as e:
        app.logger.error(f"Duyurular sayfa hatası: {e}")
        return render_template('duyurular.html', duyurular=None, kategoriler=[])

@app.route('/admin')
def admin():
    """Admin paneli"""
    try:
        istatistikler = {
            'toplam_duyuru': Duyuru.query.count(),
            'aktif_duyuru': Duyuru.query.filter_by(aktif=True).count(),
            'bugunku_duyuru': Duyuru.query.filter(
                Duyuru.tarih >= datetime.now().date()
            ).count()
        }
        
        son_duyurular = Duyuru.query.order_by(Duyuru.tarih.desc()).limit(5).all()
        
        return render_template('admin.html', 
                             istatistikler=istatistikler,
                             son_duyurular=son_duyurular)
    except Exception as e:
        app.logger.error(f"Admin panel hatası: {e}")
        return render_template('admin.html', istatistikler={}, son_duyurular=[])

@app.route('/ayarlar')
def ayarlar():
    """Ayarlar sayfası"""
    try:
        mevcut_ayarlar = {}
        ayarlar_listesi = Ayarlar.query.all()
        
        for ayar in ayarlar_listesi:
            mevcut_ayarlar[ayar.anahtar] = ayar.deger
        
        return render_template('ayarlar.html', ayarlar=mevcut_ayarlar)
    except Exception as e:
        app.logger.error(f"Ayarlar sayfa hatası: {e}")
        return render_template('ayarlar.html', ayarlar={})

@app.route('/ayarlar', methods=['POST'])
def ayarlar_kaydet():
    """Ayarları kaydet"""
    try:
        for anahtar, deger in request.form.items():
            ayar = Ayarlar.query.filter_by(anahtar=anahtar).first()
            if ayar:
                ayar.deger = deger
            else:
                ayar = Ayarlar(anahtar=anahtar, deger=deger)
                db.session.add(ayar)
        
        db.session.commit()
        flash('Ayarlar başarıyla kaydedildi!', 'success')
        
    except Exception as e:
        app.logger.error(f"Ayar kaydetme hatası: {e}")
        flash('Ayarlar kaydedilirken hata oluştu!', 'error')
    
    return redirect(url_for('ayarlar'))

@app.route('/api/duyuru/<int:duyuru_id>/toggle')
def toggle_duyuru(duyuru_id):
    """Duyuru aktif/pasif durumunu değiştir"""
    try:
        duyuru = Duyuru.query.get_or_404(duyuru_id)
        duyuru.aktif = not duyuru.aktif
        db.session.commit()
        
        return jsonify({
            'success': True,
            'aktif': duyuru.aktif,
            'mesaj': f'Duyuru {"aktif" if duyuru.aktif else "pasif"} hale getirildi'
        })
    except Exception as e:
        app.logger.error(f"Duyuru toggle hatası: {e}")
        return jsonify({'success': False, 'mesaj': 'Hata oluştu'})

@app.route('/api/scrape/manual')
def manual_scrape():
    """Manuel duyuru çekme"""
    try:
        from scraper import DuyuruScraper
        scraper = DuyuruScraper()
        yeni_duyurular = scraper.scrape_announcements_sync()
        
        return jsonify({
            'success': True,
            'yeni_duyuru_sayisi': len(yeni_duyurular),
            'mesaj': f'{len(yeni_duyurular)} yeni duyuru bulundu'
        })
    except Exception as e:
        app.logger.error(f"Manuel scrape hatası: {e}")
        return jsonify({'success': False, 'mesaj': 'Scraping hatası'})

@app.route('/api/database/reset', methods=['POST'])
def reset_database():
    """Veritabanını tamamen sıfırla"""
    try:
        from utils import DuyuruManager
        
        manager = DuyuruManager()
        success = manager.reset_database()
        
        if success:
            return jsonify({
                'success': True,
                'mesaj': 'Veritabanı başarıyla temizlendi'
            })
        else:
            return jsonify({
                'success': False,
                'mesaj': 'Veritabanı temizlenirken hata oluştu'
            })
    except Exception as e:
        app.logger.error(f"Database reset hatası: {e}")
        return jsonify({'success': False, 'mesaj': 'Hata oluştu'})

@app.route('/api/discord/reset', methods=['POST'])
def reset_discord_status():
    """Discord gönderim durumunu sıfırla"""
    try:
        from utils import DuyuruManager
        
        manager = DuyuruManager()
        etkilenen = manager.mark_all_as_not_sent()
        
        return jsonify({
            'success': True,
            'etkilenen_sayisi': etkilenen,
            'mesaj': f'{etkilenen} duyuru Discord\'a gönderilmemiş olarak işaretlendi'
        })
    except Exception as e:
        app.logger.error(f"Discord reset hatası: {e}")
        return jsonify({'success': False, 'mesaj': 'Hata oluştu'})

# Bot'u ayrı thread'de çalıştır
async def run_bot_async():
    """Discord bot'u async olarak çalıştır"""
    try:
        from bot import bot
        await bot.start(Config.DISCORD_TOKEN)
    except Exception as e:
        app.logger.error(f"Bot başlatma hatası: {e}")
        
def run_bot():
    """Discord bot'u çalıştır"""
    asyncio.run(run_bot_async())

# Bot thread'ini başlat
if Config.DISCORD_TOKEN and Config.DISCORD_TOKEN != 'your_discord_token_here':
    bot_thread = threading.Thread(target=run_bot, daemon=True)
    bot_thread.start()
    app.logger.info("Discord bot başlatıldı")
else:
    app.logger.warning("Discord token bulunamadı, bot başlatılamadı")

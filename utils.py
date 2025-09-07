import hashlib
from datetime import datetime
from typing import Dict, Optional
import logging

logger = logging.getLogger(__name__)

class DuyuruManager:
    """Duyuru yönetim sınıfı"""
    
    def __init__(self):
        pass
    
    def generate_hash(self, baslik: str, icerik: str = "") -> str:
        """Duyuru için benzersiz hash oluştur"""
        content = f"{baslik.strip().lower()}{icerik.strip().lower()}"
        return hashlib.sha256(content.encode('utf-8')).hexdigest()
    
    def is_duplicate(self, hash_id: str) -> bool:
        """Duyuru daha önce atılmış mı kontrol et (sadece veritabanı)"""
        from app import app, Duyuru
        
        with app.app_context():
            # Sadece veritabanında kontrol et
            db_check = Duyuru.query.filter_by(hash_id=hash_id).first()
            return db_check is not None
    
    def save_duyuru(self, duyuru_data: Dict):
        """Duyuruyu veritabanına kaydet"""
        from app import app, Duyuru, db
        
        with app.app_context():
            try:
                # Hash oluştur
                hash_id = self.generate_hash(
                    duyuru_data.get('baslik', ''),
                    duyuru_data.get('icerik', '')
                )
                
                # Tekrar kontrolü
                if self.is_duplicate(hash_id):
                    logger.info(f"Duplicate duyuru atlandı: {duyuru_data.get('baslik', '')[:50]}")
                    return None
                
                # Yeni duyuru oluştur
                duyuru = Duyuru(
                    hash_id=hash_id,
                    baslik=duyuru_data.get('baslik', ''),
                    icerik=duyuru_data.get('icerik', ''),
                    url=duyuru_data.get('url', ''),
                    kategori=duyuru_data.get('kategori', 'Genel'),
                    kaynak=duyuru_data.get('kaynak', 'web'),
                    tarih=duyuru_data.get('tarih') or datetime.now(),
                    gorsel_url=duyuru_data.get('gorsel_url')
                )
                
                db.session.add(duyuru)
                db.session.commit()
                
                # Log ekle
                self.add_log(duyuru.id, 'olusturuldu', detay=f"Yeni duyuru: {duyuru.baslik}")
                
                logger.info(f"Yeni duyuru kaydedildi: {duyuru.baslik}")
                return duyuru
                
            except Exception as e:
                logger.error(f"Duyuru kaydetme hatası: {e}")
                db.session.rollback()
                return None
    
    def add_log(self, duyuru_id: int, islem: str, kullanici_id: Optional[int] = None, detay: str = ""):
        """Duyuru log'u ekle"""
        from app import DuyuruLog, db
        try:
            log = DuyuruLog(
                duyuru_id=duyuru_id,
                islem=islem,
                kullanici_id=kullanici_id,
                detay=detay
            )
            db.session.add(log)
            db.session.commit()
        except Exception as e:
            logger.error(f"Log ekleme hatası: {e}")
    
    def get_ayar(self, anahtar: str, varsayilan: str = "") -> str:
        """Ayar değeri getir"""
        try:
            from app import app, Ayarlar
            
            with app.app_context():
                ayar = Ayarlar.query.filter_by(anahtar=anahtar).first()
                return ayar.deger if ayar else varsayilan
        except Exception as e:
            logger.error(f"Ayar okuma hatası ({anahtar}): {e}")
            return varsayilan
    
    def set_ayar(self, anahtar: str, deger: str, aciklama: str = ""):
        """Ayar değeri kaydet"""
        try:
            from app import app, Ayarlar, db
            
            with app.app_context():
                ayar = Ayarlar.query.filter_by(anahtar=anahtar).first()
                if ayar:
                    ayar.deger = deger
                    ayar.aciklama = aciklama
                    logger.info(f"Ayar güncellendi: {anahtar} = {deger}")
                else:
                    ayar = Ayarlar(anahtar=anahtar, deger=deger, aciklama=aciklama)
                    db.session.add(ayar)
                    logger.info(f"Yeni ayar eklendi: {anahtar} = {deger}")
                
                db.session.commit()
                return True
        except Exception as e:
            logger.error(f"Ayar kaydetme hatası ({anahtar}): {e}")
            try:
                from app import db
                db.session.rollback()
            except Exception:
                pass
            return False
    
    def clean_old_announcements(self, gun_sayisi: int = 90):
        """Eski duyuruları temizle"""
        try:
            from app import Duyuru, db
            from datetime import timedelta
            cutoff_date = datetime.now() - timedelta(days=gun_sayisi)
            
            eski_duyurular = Duyuru.query.filter(
                Duyuru.tarih < cutoff_date,
                ~Duyuru.aktif
            ).all()
            
            for duyuru in eski_duyurular:
                db.session.delete(duyuru)
            
            db.session.commit()
            logger.info(f"{len(eski_duyurular)} eski duyuru temizlendi")
            
        except Exception as e:
            logger.error(f"Duyuru temizleme hatası: {e}")
    
    def reset_database(self):
        """Veritabanını tamamen temizle (yeni başlangıç için)"""
        try:
            from app import app, Duyuru, DuyuruLog, db
            
            with app.app_context():
                # Foreign key constraint nedeniyle önce logları sil
                silinen_log = DuyuruLog.query.count()
                DuyuruLog.query.delete()
                db.session.commit()
                
                # Sonra duyuruları sil
                silinen_duyuru = Duyuru.query.count()
                Duyuru.query.delete()
                db.session.commit()
                
                logger.info(f"✅ TEMİZLİK TAMAMLANDI: {silinen_duyuru} duyuru ve {silinen_log} log silindi")
                return True
                
        except Exception as e:
            logger.error(f"Veritabanı sıfırlama hatası: {e}")
            try:
                from app import db
                db.session.rollback()
            except:
                pass
            return False
    
    def mark_all_as_not_sent(self):
        """Tüm duyuruları gönderilmemiş olarak işaretle"""
        try:
            from app import app, Duyuru, db
            
            with app.app_context():
                # Tüm duyuruları Discord'a gönderilmemiş olarak işaretle
                duyurular = Duyuru.query.all()
                for duyuru in duyurular:
                    duyuru.discord_gonderildi = False
                    duyuru.discord_mesaj_id = None
                
                db.session.commit()
                logger.info(f"{len(duyurular)} duyuru Discord'a gönderilmemiş olarak işaretlendi")
                return len(duyurular)
                
        except Exception as e:
            logger.error(f"Duyuru durumu sıfırlama hatası: {e}")
            return 0
    
    def get_everyone_setting(self) -> bool:
        """@everyone bildirimi ayarını getir"""
        try:
            ayar_degeri = self.get_ayar('everyone_bildirimi', 'true')
            return ayar_degeri.lower() in ['true', '1', 'on', 'açık']
        except Exception as e:
            logger.error(f"Everyone ayarı okuma hatası: {e}")
            return True  # Varsayılan: açık
    
    def set_everyone_setting(self, enabled: bool) -> bool:
        """@everyone bildirimi ayarını kaydet"""
        try:
            deger = 'true' if enabled else 'false'
            aciklama = '@everyone bildirimleri ' + ('açık' if enabled else 'kapalı')
            return self.set_ayar('everyone_bildirimi', deger, aciklama)
        except Exception as e:
            logger.error(f"Everyone ayarı kaydetme hatası: {e}")
            return False

def format_duyuru_text(duyuru, platform: str = "discord") -> str:
    """Duyuruyu platform için formatla"""
    if platform == "discord":
        text = f"📢 **{duyuru.baslik}**\n\n"
        
        if duyuru.icerik:
            # İçeriği kısalt
            icerik = duyuru.icerik[:800] + "..." if len(duyuru.icerik) > 800 else duyuru.icerik
            text += f"{icerik}\n\n"
        
        if duyuru.url:
            text += f"🔗 **Kaynak:** {duyuru.url}\n"
        
        text += f"📅 **Tarih:** {duyuru.tarih.strftime('%d.%m.%Y %H:%M')}\n"
        text += f"🏷️ **Kategori:** {duyuru.kategori or 'Genel'}"
        
        return text
    
    return duyuru.baslik

def validate_duyuru_data(data: Dict) -> bool:
    """Duyuru verilerini doğrula"""
    if not data.get('baslik') or len(data['baslik'].strip()) < 5:
        return False
    
    if len(data['baslik']) > 200:
        return False
    
    # Yasaklı kelimeler kontrolü
    blocked_keywords = ['test', 'deneme', 'spam']
    baslik_lower = data['baslik'].lower()
    
    for keyword in blocked_keywords:
        if keyword in baslik_lower:
            return False
    
    return True
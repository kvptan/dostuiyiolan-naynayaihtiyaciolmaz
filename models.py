from datetime import datetime, timezone
from sqlalchemy import Text

# This will be imported and used later to avoid circular imports
def create_models(db):
    """Create model classes with the provided db instance"""
    
    class Duyuru(db.Model):
        """Duyuru modeli"""
        __tablename__ = 'duyurular'
        
        id = db.Column(db.Integer, primary_key=True)
        hash_id = db.Column(db.String(64), unique=True, nullable=False, index=True)
        baslik = db.Column(db.String(200), nullable=False)
        icerik = db.Column(Text)
        url = db.Column(db.String(500))
        kategori = db.Column(db.String(100))
        tarih = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
        kaynak = db.Column(db.String(100), default='web')  # web, manuel, api
        aktif = db.Column(db.Boolean, default=True)
        discord_mesaj_id = db.Column(db.String(50))
        discord_gonderildi = db.Column(db.Boolean, default=False)
        gorsel_url = db.Column(db.String(500))  # Duyuru görseli URL'si
        olusturma_tarihi = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
        
        def __init__(self, **kwargs):
            super(Duyuru, self).__init__(**kwargs)
        
        def __repr__(self):
            return f'<Duyuru {self.baslik[:50]}>'
        
        def to_dict(self):
            """Duyuruyu dictionary'e çevir"""
            return {
                'id': self.id,
                'hash_id': self.hash_id,
                'baslik': self.baslik,
                'icerik': self.icerik,
                'url': self.url,
                'kategori': self.kategori,
                'tarih': self.tarih.isoformat() if self.tarih else None,
                'kaynak': self.kaynak,
                'aktif': self.aktif,
                'discord_gonderildi': self.discord_gonderildi,
                'gorsel_url': self.gorsel_url
            }

    class Ayarlar(db.Model):
        """Sistem ayarları"""
        __tablename__ = 'ayarlar'
        
        id = db.Column(db.Integer, primary_key=True)
        anahtar = db.Column(db.String(100), unique=True, nullable=False)
        deger = db.Column(Text)
        aciklama = db.Column(db.String(200))
        guncelleme_tarihi = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
        
        def __init__(self, **kwargs):
            super(Ayarlar, self).__init__(**kwargs)
        
        def __repr__(self):
            return f'<Ayar {self.anahtar}: {self.deger}>'

    class Kullanici(db.Model):
        """Kullanıcı modeli"""
        __tablename__ = 'kullanicilar'
        
        id = db.Column(db.Integer, primary_key=True)
        discord_id = db.Column(db.String(50), unique=True)
        kullanici_adi = db.Column(db.String(100))
        email = db.Column(db.String(120))
        rol = db.Column(db.String(50), default='uye')  # admin, moderator, uye
        katilim_tarihi = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
        son_aktivite = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
        aktif = db.Column(db.Boolean, default=True)
        
        def __init__(self, **kwargs):
            super(Kullanici, self).__init__(**kwargs)
        
        def __repr__(self):
            return f'<Kullanici {self.kullanici_adi}>'

    class DuyuruLog(db.Model):
        """Duyuru işlem logları"""
        __tablename__ = 'duyuru_logs'
        
        id = db.Column(db.Integer, primary_key=True)
        duyuru_id = db.Column(db.Integer, db.ForeignKey('duyurular.id'))
        islem = db.Column(db.String(50))  # olusturuldu, guncellendi, silindi, discord_gonderildi
        kullanici_id = db.Column(db.Integer, db.ForeignKey('kullanicilar.id'))
        tarih = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
        detay = db.Column(Text)
        
        def __init__(self, **kwargs):
            super(DuyuruLog, self).__init__(**kwargs)
        
        duyuru = db.relationship('Duyuru', backref='logs')
        kullanici = db.relationship('Kullanici', backref='islemler')
    
    return Duyuru, Ayarlar, Kullanici, DuyuruLog
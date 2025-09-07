import discord
from discord.ext import commands, tasks
import asyncio
import logging
from datetime import datetime
from typing import Optional
import pytz
from config import Config
# Models will be imported from app context when needed
from utils import DuyuruManager
import asyncio
import logging
import traceback

# Logging
logger = logging.getLogger(__name__)

# Bot intents
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

# Bot oluştur
bot = commands.Bot(command_prefix='!',
                   intents=intents,
                   help_command=None,
                   case_insensitive=True)

duyuru_manager = DuyuruManager()


@bot.event
async def on_ready():
    """Bot hazır olduğunda"""
    logger.info(f'{bot.user} olarak giriş yapıldı!')

    # Log kanalına başlatılma mesajı gönder
    log_channel = bot.get_channel(Config.LOG_CHANNEL_ID)
    if log_channel:
        await log_channel.send(
            f"🚀 **Bot Başlatıldı** - {bot.user} aktif ve hazır!")

    # Periyodik görevleri başlat
    try:
        if not check_new_announcements.is_running():
            check_new_announcements.start()
            logger.info("Periyodik görevler başlatıldı")
        else:
            logger.info("Periyodik görevler zaten çalışıyor")
    except Exception as e:
        logger.warning(f"Periyodik görev başlatma uyarısı: {e}")

    # Bot durumunu ayarla
    await bot.change_presence(activity=discord.Activity(
        type=discord.ActivityType.watching, name="duyuruları"))


@bot.event
async def on_message(message):
    """Mesaj geldiğinde"""
    if message.author == bot.user:
        return

    # Kullanıcıyı kaydet/güncelle
    try:
        await register_user(message.author)
    except Exception as e:
        logger.error(f"Kullanıcı kaydetme hatası (on_message): {e}")

    await bot.process_commands(message)


async def register_user(user: discord.User):
    """Kullanıcıyı veritabanına kaydet"""
    try:
        from app import app, db, Kullanici

        with app.app_context():
            existing = Kullanici.query.filter_by(
                discord_id=str(user.id)).first()

            if not existing:
                kullanici = Kullanici(discord_id=str(user.id),
                                      kullanici_adi=user.display_name)
                db.session.add(kullanici)
                db.session.commit()
                logger.info(f"Yeni kullanıcı kaydedildi: {user.display_name}")
            else:
                existing.son_aktivite = datetime.now()
                existing.kullanici_adi = user.display_name
                db.session.commit()

    except Exception as e:
        logger.error(f"Kullanıcı kaydetme hatası: {e}")


@bot.command(name='yardım', aliases=['help', 'h'])
async def yardim(ctx):
    """Yardım komutları"""
    embed = discord.Embed(
        title="🤖 Duyuru Bot Komutları",
        description=
        "Kampüs duyurularını takip etmek için kullanabileceğiniz komutlar:",
        color=0x3498db)

    embed.add_field(name="📢 Duyuru Komutları",
                    value="""
        `!duyurular` - Son duyuruları göster
        `!duyuru <id>` - Belirli duyuruyu göster
        `!ara <kelime>` - Duyurularda arama yap
        `!kategoriler` - Duyuru kategorilerini listele
        """,
                    inline=False)

    embed.add_field(name="⚙️ Kullanıcı Komutları",
                    value="""
        `!sil <sayı>` - Mesajları sil (1-100 arası)
        `!bildirim aç/kapat` - Bildirimlerinizi ayarlayın
        `!kategori <kategori>` - Favori kategori ayarlayın
        `!profil` - Profilinizi görüntüleyin
        """,
                    inline=False)

    embed.add_field(name="🔧 Admin Komutları",
                    value="""
        `!manuel-çek` - Manuel duyuru çekme
        `!vt-temizle` - Veritabanını temizle (dikkat!)
        `!debug` - Debug bilgileri göster
        `!kanal-test` - Duyuru kanalını test et
        `!everyone açık/kapalı` - @everyone bildirimleri
        `!ayarlar-goster` - Bot ayarlarını göster
        """,
                    inline=False)

    embed.set_footer(text="Daha fazla bilgi için !komut yardım yazabilirsiniz")

    await ctx.send(embed=embed)


@bot.command(name='duyurular', aliases=['duyuru-liste', 'liste'])
async def duyurular(ctx, sayfa: int = 1):
    """Son duyuruları listele"""
    try:
        from app import app, Duyuru
        with app.app_context():
            offset = (sayfa - 1) * 5
            duyurular = Duyuru.query.filter_by(aktif=True).order_by(
                Duyuru.tarih.desc()).offset(offset).limit(5).all()

            if not duyurular:
                await ctx.send("📭 Henüz duyuru bulunmuyor.")
                return

            embed = discord.Embed(title=f"📢 Son Duyurular (Sayfa {sayfa})",
                                  color=0x2ecc71)

            for duyuru in duyurular:
                tarih_str = duyuru.tarih.strftime("%d.%m.%Y %H:%M")

                description = duyuru.icerik[:100] + "..." if len(
                    duyuru.icerik) > 100 else duyuru.icerik

                embed.add_field(name=f"{duyuru.id}. {duyuru.baslik[:50]}",
                                value=f"""
                    {description}
                    📅 **Tarih:** {tarih_str}
                    🏷️ **Kategori:** {duyuru.kategori or 'Genel'}
                    🔗 **Detay:** `!duyuru {duyuru.id}`
                    """,
                                inline=False)

            embed.set_footer(
                text=f"Sonraki sayfa için: !duyurular {sayfa + 1}")

            await ctx.send(embed=embed)

    except Exception as e:
        logger.error(f"Duyuru listeleme hatası: {e}")
        await ctx.send("❌ Duyurular yüklenirken hata oluştu.")


@bot.command(name='duyuru')
async def duyuru_detay(ctx, duyuru_id: int):
    """Belirli bir duyurunun detayını göster"""
    try:
        from app import app, Duyuru
        with app.app_context():
            duyuru = Duyuru.query.get(duyuru_id)

            if not duyuru:
                await ctx.send(f"❌ {duyuru_id} ID'li duyuru bulunamadı.")
                return

            embed = discord.Embed(title=duyuru.baslik,
                                  description=duyuru.icerik,
                                  color=0x3498db,
                                  url=duyuru.url if duyuru.url else None)

            embed.add_field(name="📅 Tarih",
                            value=duyuru.tarih.strftime("%d.%m.%Y %H:%M"),
                            inline=True)

            embed.add_field(name="🏷️ Kategori",
                            value=duyuru.kategori or 'Genel',
                            inline=True)

            embed.add_field(name="📍 Kaynak",
                            value=duyuru.kaynak.title(),
                            inline=True)

            if duyuru.url:
                embed.add_field(name="🔗 Bağlantı",
                                value=f"[Duyuru Sayfası]({duyuru.url})",
                                inline=False)

            embed.set_footer(text=f"Duyuru ID: {duyuru.id}")

            await ctx.send(embed=embed)

    except Exception as e:
        logger.error(f"Duyuru detay hatası: {e}")
        await ctx.send("❌ Duyuru detayları yüklenirken hata oluştu.")


@bot.command(name='ara', aliases=['arama', 'search'])
async def ara_duyuru(ctx, *, arama_terimi: str):
    """Duyurularda arama yap"""
    try:
        from app import app, Duyuru
        with app.app_context():
            duyurular = Duyuru.query.filter(
                Duyuru.aktif,
                (Duyuru.baslik.contains(arama_terimi)
                 | Duyuru.icerik.contains(arama_terimi))).order_by(
                     Duyuru.tarih.desc()).limit(5).all()

            if not duyurular:
                await ctx.send(f"🔍 '{arama_terimi}' için sonuç bulunamadı.")
                return

            embed = discord.Embed(title=f"🔍 Arama Sonuçları: '{arama_terimi}'",
                                  color=0xe74c3c)

            for duyuru in duyurular:
                tarih_str = duyuru.tarih.strftime("%d.%m.%Y")

                embed.add_field(
                    name=f"{duyuru.id}. {duyuru.baslik[:50]}",
                    value=f"📅 {tarih_str} | 🏷️ {duyuru.kategori or 'Genel'}",
                    inline=False)

            embed.set_footer(text=f"{len(duyurular)} sonuç bulundu")

            await ctx.send(embed=embed)

    except Exception as e:
        logger.error(f"Arama hatası: {e}")
        await ctx.send("❌ Arama sırasında hata oluştu.")


@bot.command(name='kategoriler', aliases=['kategori-liste'])
async def kategoriler(ctx):
    """Duyuru kategorilerini listele"""
    try:
        from app import app, db, Duyuru
        with app.app_context():
            kategoriler = db.session.query(Duyuru.kategori,
                                           db.func.count(Duyuru.id)).filter(
                                               Duyuru.aktif).group_by(
                                                   Duyuru.kategori).all()

            if not kategoriler:
                await ctx.send("📭 Henüz kategori bulunmuyor.")
                return

            embed = discord.Embed(title="🏷️ Duyuru Kategorileri",
                                  color=0x9b59b6)

            for kategori, sayi in kategoriler:
                kategori_adi = kategori or 'Genel'
                embed.add_field(name=kategori_adi,
                                value=f"{sayi} duyuru",
                                inline=True)

            await ctx.send(embed=embed)

    except Exception as e:
        logger.error(f"Kategori listeleme hatası: {e}")
        await ctx.send("❌ Kategoriler yüklenirken hata oluştu.")


@bot.command(name='manuel-çek', aliases=['scrape', 'çek'])
@commands.has_permissions(administrator=True)
async def manuel_cek(ctx):
    """Manuel duyuru çekme (sadece adminler)"""
    try:
        loading_msg = await ctx.send(
            "🔄 Duyurular çekiliyor, lütfen bekleyin...")

        from scraper import DuyuruScraper
        scraper = DuyuruScraper()
        yeni_duyurular = await scraper.scrape_announcements()

        await loading_msg.edit(
            content=f"✅ Tamamlandı! {len(yeni_duyurular)} yeni duyuru bulundu."
        )

        # Yeni duyuruları kanala gönder
        if yeni_duyurular:
            await send_new_announcements(yeni_duyurular)
        else:
            await ctx.send(
                "📄 Yeni duyuru bulunamadı - tüm duyurular zaten kaydedilmiş.")

    except commands.MissingPermissions:
        await ctx.send("❌ Bu komutu kullanmak için yetkiniz bulunmuyor.")
    except Exception as e:
        logger.error(f"Manuel çekme hatası: {e}")
        await ctx.send("❌ Duyuru çekme sırasında hata oluştu.")


@bot.command(name='test-duyuru')
@commands.has_permissions(administrator=True)
async def test_duyuru(ctx):
    """Test duyurusu gönder"""
    try:
        from app import Duyuru
        from datetime import datetime

        # Test duyurusu oluştur
        test_duyuru = Duyuru(
            hash_id=f"test_{datetime.now().timestamp()}",
            baslik="Test Duyurusu",
            icerik="Bu bir test duyurusudur. Lütfen dikkate almayın.",
            url="https://antalya.edu.tr",
            kategori="Test",
            kaynak="manuel",
            tarih=datetime.now(),
            discord_gonderildi=False)

        # Test duyurusunu gönder
        await send_new_announcements([test_duyuru])
        await ctx.send("✅ Test duyurusu gönderildi!")

    except Exception as e:
        logger.error(f"Test duyuru hatası: {e}")
        await ctx.send(f"❌ Test duyuru hatası: {e}")


@bot.command(name='gonder-tumunu')
@commands.has_permissions(administrator=True)
async def gonder_tumunu(ctx):
    """Veritabanındaki tüm gönderilmemiş duyuruları gönder"""
    try:
        await ctx.send("🔄 Gönderilmemiş duyurular kontrol ediliyor...")

        # Duyuruları gönder
        await send_new_announcements([])

        await ctx.send("✅ Tüm gönderilmemiş duyurular gönderildi!")

    except Exception as e:
        logger.error(f"Tüm duyuru gönderme hatası: {e}")
        await ctx.send(f"❌ Hata: {e}")


@bot.command(name='veritabani-temizle',
             aliases=['vt-temizle', 'db-reset', 'reset'])
@commands.has_permissions(administrator=True)
async def veritabani_temizle(ctx):
    """Veritabanını tamamen temizle (dikkatli kullanın!)"""
    try:
        # Onay isteme
        embed = discord.Embed(
            title="⚠️ UYARI - Veritabanı Temizleme",
            description="Bu komut TÜM duyuruları veritabanından silecek!\n\n"
            "Bu işlem geri alınamaz. Emin misiniz?\n\n"
            "✅ Evet - `!onay-temizle`\n"
            "❌ Hayır - Bu mesajı yok sayın",
            color=0xff0000)
        await ctx.send(embed=embed)

    except Exception as e:
        logger.error(f"Veritabanı temizleme hatası: {e}")
        await ctx.send(f"❌ Hata: {e}")


@bot.command(name='onay-temizle')
@commands.has_permissions(administrator=True)
async def onay_temizle(ctx):
    """Veritabanını temizlemeyi onayla"""
    try:
        from utils import DuyuruManager

        manager = DuyuruManager()
        success = manager.reset_database()

        if success:
            await ctx.send(
                "✅ Veritabanı başarıyla temizlendi! Tüm duyuru kayıtları silindi."
            )
        else:
            await ctx.send("❌ Veritabanı temizlenirken hata oluştu.")

    except Exception as e:
        logger.error(f"Onay temizleme hatası: {e}")
        await ctx.send(f"❌ Hata: {e}")


@bot.command(name='discord-sifirla', aliases=['discord-reset'])
@commands.has_permissions(administrator=True)
async def discord_sifirla(ctx):
    """Tüm duyuruları Discord'a gönderilmemiş olarak işaretle"""
    try:
        from utils import DuyuruManager

        manager = DuyuruManager()
        etkilenen = manager.mark_all_as_not_sent()

        await ctx.send(
            f"✅ {etkilenen} duyuru Discord'a gönderilmemiş olarak işaretlendi. "
            f"Şimdi `!gonder-tumunu` komutuyla tümünü yeniden gönderebilirsiniz."
        )

    except Exception as e:
        logger.error(f"Discord sıfırlama hatası: {e}")
        await ctx.send(f"❌ Hata: {e}")


@bot.command(name='debug-duyuru', aliases=['debug'])
@commands.has_permissions(administrator=True)
async def debug_duyuru(ctx):
    """Debug bilgileri göster"""
    try:
        from app import app, Duyuru
        with app.app_context():
            # Temel istatistikler
            toplam = Duyuru.query.count()
            gonderilmemis = Duyuru.query.filter_by(discord_gonderildi=False,
                                                   aktif=True).count()

            # Son 5 duyuru
            son_duyurular = Duyuru.query.order_by(
                Duyuru.tarih.desc()).limit(5).all()

            embed = discord.Embed(title="🔍 Debug Bilgileri", color=0xff9900)

            embed.add_field(
                name="📊 İstatistikler",
                value=f"Toplam: {toplam}\nGönderilmemiş: {gonderilmemis}",
                inline=True)

            embed.add_field(
                name="🔧 Kanal Bilgileri",
                value=
                f"Duyuru Kanal ID: {Config.ANNOUNCEMENT_CHANNEL_ID}\nLog Kanal ID: {Config.LOG_CHANNEL_ID}",
                inline=True)

            if son_duyurular:
                duyuru_liste = []
                for d in son_duyurular:
                    durum = "✅" if d.discord_gonderildi else "❌"
                    duyuru_liste.append(f"{durum} {d.baslik[:30]}...")

                embed.add_field(name="📝 Son 5 Duyuru",
                                value="\n".join(duyuru_liste),
                                inline=False)

            await ctx.send(embed=embed)

            # Manuel test gönderimi
            if gonderilmemis > 0:
                await ctx.send(
                    f"🔥 {gonderilmemis} gönderilmemiş duyuru var. `!gonder-tumunu` ile gönderebilirsiniz."
                )

    except Exception as e:
        logger.error(f"Debug hatası: {e}")
        await ctx.send(f"❌ Debug hatası: {e}")


@bot.command(name='kanal-test')
@commands.has_permissions(administrator=True)
async def kanal_test(ctx):
    """Duyuru kanalına test mesajı gönder"""
    try:
        announcement_channel = bot.get_channel(Config.ANNOUNCEMENT_CHANNEL_ID)

        if announcement_channel:
            # Test mesajı gönder
            test_embed = discord.Embed(
                title="🧪 Test Mesajı",
                description=
                "Bu bir test mesajıdır. Bot duyuru kanalına erişebiliyor.",
                color=0x00ff00)

            message = await announcement_channel.send(embed=test_embed)
            await ctx.send(
                f"✅ Test mesajı başarıyla gönderildi! Mesaj ID: {message.id}")
        else:
            await ctx.send(
                f"❌ Duyuru kanalı bulunamadı! ID: {Config.ANNOUNCEMENT_CHANNEL_ID}"
            )

    except Exception as e:
        logger.error(f"Kanal test hatası: {e}")
        await ctx.send(f"❌ Kanal testi başarısız: {e}")


@bot.command(name='everyone', aliases=['everyone-toggle', 'bildirim'])
@commands.has_permissions(administrator=True)
async def everyone_toggle(ctx, durum: Optional[str] = None):
    """@everyone bildirimlerini açar/kapatır"""
    try:
        from utils import DuyuruManager

        manager = DuyuruManager()

        if durum is None:
            # Mevcut durumu göster
            mevcut = manager.get_everyone_setting()
            durum_emoji = "🔔" if mevcut else "🔕"
            durum_text = "AÇIK" if mevcut else "KAPALI"

            embed = discord.Embed(
                title="📢 @everyone Bildirimi Durumu",
                description=f"{durum_emoji} Şu anda: **{durum_text}**",
                color=0x00ff00 if mevcut else 0xff0000)
            embed.add_field(
                name="💡 Kullanım",
                value=
                "`!everyone açık` - Bildirimleri aç\n`!everyone kapalı` - Bildirimleri kapat",
                inline=False)
            await ctx.send(embed=embed)
            return

        # Durumu değiştir
        if durum.lower() in ['açık', 'aç', 'on', 'true', '1', 'aktif']:
            success = manager.set_everyone_setting(True)
            if success:
                await ctx.send(
                    "🔔 **@everyone bildirimleri AÇILDI!**\nYeni duyurular @everyone ile gönderilecek."
                )
            else:
                await ctx.send("❌ Ayar kaydedilemedi.")

        elif durum.lower() in [
                'kapalı', 'kapat', 'off', 'false', '0', 'pasif'
        ]:
            success = manager.set_everyone_setting(False)
            if success:
                await ctx.send(
                    "🔕 **@everyone bildirimleri KAPANDI!**\nYeni duyurular @everyone olmadan gönderilecek."
                )
            else:
                await ctx.send("❌ Ayar kaydedilemedi.")
        else:
            await ctx.send(
                "❌ Geçersiz parametre! Kullanım: `!everyone açık` veya `!everyone kapalı`"
            )

    except Exception as e:
        logger.error(f"Everyone toggle hatası: {e}")
        await ctx.send(f"❌ Hata: {e}")


@bot.command(name='ayarlar-goster', aliases=['settings', 'config'])
@commands.has_permissions(administrator=True)
async def ayarlar_goster(ctx):
    """Bot ayarlarını göster"""
    try:
        from utils import DuyuruManager

        manager = DuyuruManager()
        everyone_durum = manager.get_everyone_setting()

        embed = discord.Embed(title="⚙️ Bot Ayarları", color=0x3498db)

        embed.add_field(name="📢 @everyone Bildirimleri",
                        value=f"{'🔔 AÇIK' if everyone_durum else '🔕 KAPALI'}",
                        inline=True)

        embed.add_field(
            name="🔧 Kanallar",
            value=
            f"Duyuru: <#{Config.ANNOUNCEMENT_CHANNEL_ID}>\nLog: <#{Config.LOG_CHANNEL_ID}>",
            inline=True)

        embed.add_field(name="⏰ Kontrol Aralığı",
                        value=f"{Config.SCRAPE_INTERVAL // 60} dakika",
                        inline=True)

        await ctx.send(embed=embed)

    except Exception as e:
        logger.error(f"Ayarlar gösterme hatası: {e}")
        await ctx.send(f"❌ Hata: {e}")


@bot.command(name='durum')
async def durum(ctx):
    """Bot durumunu göster"""
    try:
        from app import app, Duyuru
        with app.app_context():
            toplam = Duyuru.query.count()
            gonderilmis = Duyuru.query.filter_by(
                discord_gonderildi=True).count()
            gonderilmemis = Duyuru.query.filter_by(discord_gonderildi=False,
                                                   aktif=True).count()

            embed = discord.Embed(title="🤖 Bot Durumu", color=0x00ff00)

            embed.add_field(
                name="📊 Duyuru İstatistikleri",
                value=
                f"Toplam: {toplam}\nGönderilmiş: {gonderilmis}\nGönderilmemiş: {gonderilmemis}",
                inline=True)

            embed.add_field(
                name="🎯 Kanallar",
                value=
                f"Duyuru: <#{Config.ANNOUNCEMENT_CHANNEL_ID}>\nLog: <#{Config.LOG_CHANNEL_ID}>",
                inline=True)

            await ctx.send(embed=embed)

    except Exception as e:
        await ctx.send(f"❌ Durum kontrolu hatası: {e}")


@bot.command(name='sil', aliases=['clear', 'temizle'])
@commands.has_permissions(manage_messages=True)
async def sil_mesaj(ctx, miktar: int = 5):
    """Belirtilen miktarda mesajı sil (1-100 arası)"""
    try:
        # Miktar kontrolü
        if miktar < 1 or miktar > 100:
            await ctx.send("❌ Silinecek mesaj sayısı 1-100 arasında olmalıdır."
                           )
            return

        # Komut mesajını da sayıya dahil et
        silinecek_miktar = miktar + 1

        # Onay mesajı gönder
        onay_msg = await ctx.send(
            f"🗑️ {miktar} mesaj silinecek. Onaylamak için ✅ reaksiyonu ekleyin (10 saniye)."
        )
        await onay_msg.add_reaction('✅')
        await onay_msg.add_reaction('❌')

        # Kullanıcı yanıtını bekle
        def check(reaction, user):
            return (user == ctx.author and str(reaction.emoji) in ['✅', '❌']
                    and reaction.message.id == onay_msg.id)

        try:
            reaction, user = await bot.wait_for('reaction_add',
                                                timeout=10.0,
                                                check=check)

            if str(reaction.emoji) == '✅':
                # Onay mesajını sil
                await onay_msg.delete()

                # Mesajları sil
                deleted = await ctx.channel.purge(limit=silinecek_miktar)

                # Sonuç mesajı gönder (5 saniye sonra silinecek)
                result_msg = await ctx.send(
                    f"✅ {len(deleted)-1} mesaj başarıyla silindi!")
                await asyncio.sleep(5)
                await result_msg.delete()

            elif str(reaction.emoji) == '❌':
                await onay_msg.edit(
                    content="❌ Mesaj silme işlemi iptal edildi.")
                await asyncio.sleep(3)
                await onay_msg.delete()

        except asyncio.TimeoutError:
            await onay_msg.edit(
                content="⏰ Süre doldu. Mesaj silme iptal edildi.")
            await asyncio.sleep(3)
            await onay_msg.delete()

    except commands.MissingPermissions:
        await ctx.send(
            "❌ Bu komutu kullanmak için 'Mesajları Yönet' yetkisine ihtiyaç var."
        )
    except Exception as e:
        logger.error(f"Mesaj silme hatası: {e}")
        await ctx.send(f"❌ Mesaj silme sırasında hata oluştu: {str(e)[:100]}")


@bot.command(name='istatistik', aliases=['stats', 'bilgi'])
async def istatistik(ctx):
    """Bot istatistikleri"""
    try:
        from app import app, db, Duyuru, Kullanici
        with app.app_context():
            toplam_duyuru = Duyuru.query.count()
            aktif_duyuru = Duyuru.query.filter_by(aktif=True).count()
            toplam_kullanici = Kullanici.query.count()

            # Bugünkü duyurular
            bugun = datetime.now().date()
            bugun_duyuru = Duyuru.query.filter(
                db.func.date(Duyuru.tarih) == bugun).count()

            embed = discord.Embed(title="📊 Bot İstatistikleri", color=0xf39c12)

            embed.add_field(name="📢 Toplam Duyuru",
                            value=toplam_duyuru,
                            inline=True)
            embed.add_field(name="✅ Aktif Duyuru",
                            value=aktif_duyuru,
                            inline=True)
            embed.add_field(name="🆕 Bugünkü Duyuru",
                            value=bugun_duyuru,
                            inline=True)
            embed.add_field(name="👥 Kayıtlı Kullanıcı",
                            value=toplam_kullanici,
                            inline=True)
            embed.add_field(name="🤖 Bot Gecikme",
                            value=f"{round(bot.latency * 1000)}ms",
                            inline=True)
            embed.add_field(name="🟢 Durum", value="Çalışıyor", inline=True)

            embed.set_footer(
                text=
                f"Son güncelleme: {datetime.now().strftime('%d.%m.%Y %H:%M')}")

            await ctx.send(embed=embed)

    except Exception as e:
        logger.error(f"İstatistik hatası: {e}")
        await ctx.send("❌ İstatistikler yüklenirken hata oluştu.")


@tasks.loop(minutes=15)
async def check_new_announcements():
    """Periyodik olarak yeni duyurular için kontrol et"""
    try:
        logger.info("Yeni duyurular kontrol ediliyor...")
        from scraper import DuyuruScraper

        scraper = DuyuruScraper()
        yeni_duyurular = await scraper.scrape_announcements()

        if yeni_duyurular:
            logger.info(f"{len(yeni_duyurular)} yeni duyuru bulundu")
            await send_new_announcements(yeni_duyurular)
        else:
            logger.info("Yeni duyuru bulunamadı")

    except Exception as e:
        logger.error(f"Periyodik kontrol hatası: {e}")

        # Log kanalına hata mesajı gönder
        log_channel = bot.get_channel(Config.LOG_CHANNEL_ID)
        if log_channel:
            await log_channel.send(
                f"⚠️ Periyodik kontrol hatası: {str(e)[:200]}")


async def send_new_announcements(duyurular: list):
    """Yeni duyuruları Discord kanalına gönder"""
    try:
        if not Config.ANNOUNCEMENT_CHANNEL_ID:
            logger.warning("Duyuru kanal ID'si ayarlanmamış")
            return

        announcement_channel = bot.get_channel(Config.ANNOUNCEMENT_CHANNEL_ID)
        log_channel = bot.get_channel(Config.LOG_CHANNEL_ID)

        if not announcement_channel:
            logger.error(
                f"Duyuru kanalı bulunamadı: {Config.ANNOUNCEMENT_CHANNEL_ID}")
            if log_channel:
                await log_channel.send(
                    f"❌ Duyuru kanalı bulunamadı! ID: {Config.ANNOUNCEMENT_CHANNEL_ID}"
                )
            return

        logger.info(
            f"Duyuru kanalı bulundu: {announcement_channel.name} (ID: {announcement_channel.id})"
        )

        # Sadece gönderilmemiş duyuruları getir
        from app import app, Duyuru

        with app.app_context():
            gonderilmemis_duyurular = Duyuru.query.filter_by(
                discord_gonderildi=False, aktif=True).order_by(
                    Duyuru.tarih.asc()).limit(20).all()  # Maksimum 20 duyuru

            logger.info(
                f"Gönderilecek {len(gonderilmemis_duyurular)} duyuru bulundu")

        if not gonderilmemis_duyurular:
            logger.info("Gönderilecek duyuru yok")
            if log_channel:
                await log_channel.send("ℹ️ Gönderilecek duyuru bulunmuyor.")
            return

        # Log mesajı
        if log_channel:
            await log_channel.send(
                f"📊 {len(gonderilmemis_duyurular)} duyuru gönderiliyor...")

        # @everyone ayarını kontrol et
        with app.app_context():
            manager = DuyuruManager()
            everyone_enabled = manager.get_everyone_setting()

        for i, duyuru in enumerate(gonderilmemis_duyurular, 1):
            try:
                # Kategori konfigurasyonu
                category_config = {
                    'Akademik': {
                        'color': 0x3498db,
                        'emoji': '📚'
                    },
                    'Sinav': {
                        'color': 0xe74c3c,
                        'emoji': '📝'
                    },
                    'Burs': {
                        'color': 0xf39c12,
                        'emoji': '💰'
                    },
                    'Sosyal': {
                        'color': 0x9b59b6,
                        'emoji': '🎉'
                    },
                    'İdari': {
                        'color': 0x34495e,
                        'emoji': '⚙️'
                    },
                    'Spor': {
                        'color': 0x2ecc71,
                        'emoji': '⚽'
                    },
                    'Toplum': {
                        'color': 0x1abc9c,
                        'emoji': '🤝'
                    },
                    'Teknoloji': {
                        'color': 0x6c5ce7,
                        'emoji': '💻'
                    },
                    'Genel': {
                        'color': 0x95a5a6,
                        'emoji': '📢'
                    }
                }

                kategori = duyuru.kategori or 'Genel'
                config = category_config.get(kategori,
                                             category_config['Genel'])

                # Embed oluştur
                embed = discord.Embed(
                    title=f"{config['emoji']} {duyuru.baslik}",
                    description=duyuru.icerik[:500] +
                    "..." if len(duyuru.icerik) > 500 else duyuru.icerik,
                    color=config['color'],
                    url=duyuru.url if duyuru.url else None)

                # Duyuru görselini ekle (yeni özellik)
                if duyuru.gorsel_url and duyuru.gorsel_url.strip():
                    try:
                        embed.set_image(url=duyuru.gorsel_url)
                        logger.info(
                            f"Duyuru görsel eklendi: {duyuru.gorsel_url}")
                    except Exception as img_error:
                        logger.warning(f"Görsel eklenirken hata: {img_error}")

                # Timestamp düzeltilmiş - timezone aware
                if duyuru.tarih.tzinfo is None:
                    embed.timestamp = pytz.UTC.localize(duyuru.tarih)
                else:
                    embed.timestamp = duyuru.tarih.astimezone(pytz.UTC)

                # Geçen süre hesaplama (düzeltilmiş)

                # Şu anki zaman (timezone aware)
                now = datetime.now(pytz.UTC)

                # Duyuru tarihini UTC'ye çevir
                if duyuru.tarih.tzinfo is None:
                    # Timezone bilgisi yoksa UTC olarak kabul et
                    duyuru_time = pytz.UTC.localize(duyuru.tarih)
                else:
                    # Timezone varsa UTC'ye çevir
                    duyuru_time = duyuru.tarih.astimezone(pytz.UTC)

                time_diff = now - duyuru_time

                if time_diff.days > 0:
                    gecen_sure = f"{time_diff.days} gün önce"
                elif time_diff.total_seconds() > 3600:
                    saatler = int(time_diff.total_seconds() // 3600)
                    gecen_sure = f"{saatler} saat önce"
                elif time_diff.total_seconds() > 60:
                    dakikalar = int(time_diff.total_seconds() // 60)
                    gecen_sure = f"{dakikalar} dakika önce"
                else:
                    gecen_sure = "Yeni"

                # Türkiye saat dilimi için tarih dönüştür
                import pytz
                turkey_tz = pytz.timezone('Europe/Istanbul')
                
                # Duyuru tarihini Türkiye saatine çevir
                if duyuru.tarih.tzinfo is None:
                    # Timezone bilgisi yoksa UTC olarak kabul et
                    utc_time = pytz.UTC.localize(duyuru.tarih)
                else:
                    utc_time = duyuru.tarih.astimezone(pytz.UTC)
                
                turkey_time = utc_time.astimezone(turkey_tz)
                tarih_str = turkey_time.strftime('%d.%m.%Y %H:%M')
                
                embed.add_field(name="📅 Tarih",
                                value=f"{tarih_str} (TR)\n⏱️ {gecen_sure}",
                                inline=True)

                embed.add_field(name="🏷️ Kategori",
                                value=f"{config['emoji']} {kategori}",
                                inline=True)

                embed.add_field(name="📍 Kaynak",
                                value=duyuru.kaynak.title(),
                                inline=True)

                # Görsel ekle (eğer varsa)
                if duyuru.gorsel_url:
                    embed.set_image(url=duyuru.gorsel_url)

                if duyuru.url:
                    embed.add_field(name="🔗 Detaylar",
                                    value=f"[Duyuru Sayfası]({duyuru.url})",
                                    inline=False)

                embed.set_footer(
                    text=f"ID: {duyuru.id} | {i}/{len(gonderilmemis_duyurular)}"
                )

                # Mesaj içeriği
                content = "@everyone\n\n🚨 **YENİ DUYURU**" if everyone_enabled else "🚨 **YENİ DUYURU**"

                # Mesajı gönder
                message = await announcement_channel.send(content=content,
                                                          embed=embed)

                # Veritabanını güncelle
                with app.app_context():
                    from app import db
                    duyuru.discord_mesaj_id = str(
                        message.id) if message.id else None
                    duyuru.discord_gonderildi = True
                    db.session.commit()

                logger.info(f"Duyuru gönderildi: {duyuru.baslik[:50]}")

                # Rate limiting
                await asyncio.sleep(3)

            except Exception as e:
                import traceback
                logger.error(f"Duyuru gönderme hatası: {e}")
                logger.error(f"Duyuru hata detayı: {traceback.format_exc()}")
                if log_channel:
                    await log_channel.send(
                        f"❌ Hata: {duyuru.baslik[:50]} - {str(e)[:100]}")
                    await log_channel.send(
                        f"🔍 Duyuru detay: {str(traceback.format_exc())[:300]}")

        # Tamamlanma mesajı
        if log_channel:
            await log_channel.send(
                f"✅ {len(gonderilmemis_duyurular)} duyuru gönderildi!")

    except Exception as e:
        import traceback
        logger.error(f"Genel hata: {e}")
        logger.error(f"Hata detayı: {traceback.format_exc()}")
        log_channel = bot.get_channel(Config.LOG_CHANNEL_ID)
        if log_channel:
            await log_channel.send(f"❌ Genel hata: {str(e)[:100]}")
            await log_channel.send(
                f"🔍 Detay: {str(traceback.format_exc())[:500]}")


@bot.event
async def on_command_error(ctx, error):
    """Komut hataları"""
    if isinstance(error, commands.CommandNotFound):
        await ctx.send(
            "❌ Bilinmeyen komut. `!yardım` yazarak mevcut komutları görebilirsiniz."
        )
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(
            "❌ Eksik parametre. Doğru kullanım için `!yardım` yazın.")
    elif isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ Bu komutu kullanmak için yetkiniz bulunmuyor.")
    else:
        logger.error(f"Komut hatası: {error}")
        await ctx.send("❌ Bir hata oluştu. Lütfen daha sonra tekrar deneyin.")


# Bot'u başlatma
async def run_bot():
    """Bot'u çalıştır"""
    try:
        await bot.start(Config.DISCORD_TOKEN)
    except Exception as e:
        logger.error(f"Bot başlatma hatası: {e}")


if __name__ == "__main__":
    asyncio.run(run_bot())

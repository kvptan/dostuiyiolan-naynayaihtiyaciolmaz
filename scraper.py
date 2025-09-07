import requests
from bs4 import BeautifulSoup
import logging
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from urllib.parse import urljoin, urlparse
import re
import time
from config import Config
from utils import DuyuruManager, validate_duyuru_data

logger = logging.getLogger(__name__)

class DuyuruScraper:
    """Web sitesinden duyuru çeken sınıf"""
    
    def __init__(self):
        self.base_url = Config.SCRAPE_URL
        self.duyuru_manager = DuyuruManager()
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
    
    def scrape_announcements_sync(self) -> List[Dict]:
        """Ana duyuru çekme fonksiyonu (synchronous version)"""
        try:
            logger.info(f"Duyuru çekme başlatıldı: {self.base_url}")
            
            # Ana sayfayı çek
            response = self.session.get(self.base_url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Duyuru linklerini bul
            duyuru_links = self.find_announcement_links(soup)
            logger.info(f"{len(duyuru_links)} duyuru linki bulundu")
            
            yeni_duyurular = []
            
            for link in duyuru_links[:20]:  # İlk 20 duyuru
                try:
                    duyuru_data = self.scrape_single_announcement(link)
                    if duyuru_data and validate_duyuru_data(duyuru_data):
                        saved_duyuru = self.duyuru_manager.save_duyuru(duyuru_data)
                        if saved_duyuru:
                            yeni_duyurular.append(saved_duyuru)
                    
                except Exception as e:
                    logger.error(f"Tek duyuru çekme hatası {link}: {e}")
                    continue
            
            logger.info(f"{len(yeni_duyurular)} yeni duyuru kaydedildi")
            return yeni_duyurular
            
        except Exception as e:
            logger.error(f"Duyuru çekme hatası: {e}")
            return []
    
    async def scrape_announcements(self) -> List[Dict]:
        """Ana duyuru çekme fonksiyonu"""
        try:
            logger.info(f"Duyuru çekme başlatıldı: {self.base_url}")
            
            # Ana sayfayı çek
            response = self.session.get(self.base_url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Duyuru linklerini bul
            duyuru_links = self.find_announcement_links(soup)
            logger.info(f"{len(duyuru_links)} duyuru linki bulundu")
            
            yeni_duyurular = []
            
            for link in duyuru_links[:20]:  # İlk 20 duyuru
                try:
                    duyuru_data = self.scrape_single_announcement(link)
                    if duyuru_data and validate_duyuru_data(duyuru_data):
                        saved_duyuru = self.duyuru_manager.save_duyuru(duyuru_data)
                        if saved_duyuru:
                            yeni_duyurular.append(saved_duyuru)
                    
                    # Rate limiting için sleep kaldırıldı - Discord heartbeat'i bloke etmesin
                    
                except Exception as e:
                    logger.error(f"Tek duyuru çekme hatası {link}: {e}")
                    continue
            
            logger.info(f"{len(yeni_duyurular)} yeni duyuru kaydedildi")
            return yeni_duyurular
            
        except Exception as e:
            logger.error(f"Duyuru çekme hatası: {e}")
            return []
    
    def find_announcement_links(self, soup: BeautifulSoup) -> List[str]:
        """Duyuru linklerini bul"""
        links = []
        
        # Antalya Üniversitesi duyuru yapısı için
        selectors = [
            'a[href*="duyuru"]',
            'a[href*="announcement"]',
            '.news-item a',
            '.announcement-item a',
            '.duyuru-item a',
            'article a',
            '.content-item a'
        ]
        
        for selector in selectors:
            elements = soup.select(selector)
            for element in elements:
                href = element.get('href')
                if href and isinstance(href, str):
                    full_url = urljoin(self.base_url, href)
                    if self.is_valid_announcement_url(full_url):
                        links.append(full_url)
        
        # Duplicate'ları kaldır
        return list(set(links))
    
    def is_valid_announcement_url(self, url: str) -> bool:
        """Geçerli duyuru URL'si mi kontrol et"""
        try:
            parsed = urlparse(url)
            
            # Geçersiz URL'ler
            invalid_patterns = [
                'javascript:',
                'mailto:',
                '#',
                '.pdf',
                '.doc',
                '.zip',
                'tel:'
            ]
            
            for pattern in invalid_patterns:
                if pattern in url.lower():
                    return False
            
            # Duyuru ile ilgili pattern'lar
            valid_patterns = [
                'duyuru',
                'announcement',
                'news',
                'haber'
            ]
            
            url_lower = url.lower()
            return any(pattern in url_lower for pattern in valid_patterns)
            
        except Exception:
            return False
    
    def scrape_single_announcement(self, url: str) -> Optional[Dict]:
        """Tek bir duyuruyu çek"""
        try:
            self.current_url = url  # Tarih çıkarma için URL'yi sakla
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Başlık
            baslik = self.extract_title(soup)
            if not baslik:
                return None
            
            # İçerik
            icerik = self.extract_content(soup)
            
            # Tarih (geliştirilmiş)
            tarih = self.extract_date(soup)
            
            # Kategori
            kategori = self.extract_category(soup, url)
            
            # Görsel
            gorsel_url = self.extract_image(soup, url)
            
            logger.info(f"Duyuru işlendi: {baslik[:50]}... | Tarih: {tarih} | Kategori: {kategori}")
            
            return {
                'baslik': baslik.strip(),
                'icerik': icerik.strip() if icerik else '',
                'url': url,
                'kategori': kategori,
                'tarih': tarih,
                'kaynak': 'web_scraping',
                'gorsel_url': gorsel_url
            }
            
        except Exception as e:
            logger.error(f"Duyuru detay çekme hatası {url}: {e}")
            return None
    
    def extract_title(self, soup: BeautifulSoup) -> Optional[str]:
        """Başlık çıkar"""
        selectors = [
            'h1',
            '.title',
            '.headline',
            '.post-title',
            '.announcement-title',
            '.duyuru-baslik',
            'title'
        ]
        
        for selector in selectors:
            element = soup.select_one(selector)
            if element:
                title = element.get_text(strip=True)
                if title and len(title) > 10:
                    return title
        
        return None
    
    def extract_content(self, soup: BeautifulSoup) -> Optional[str]:
        """İçerik çıkar"""
        # Script ve style tag'larını kaldır
        for script in soup(["script", "style"]):
            script.extract()
        
        selectors = [
            '.content',
            '.post-content',
            '.announcement-content',
            '.duyuru-icerik',
            'article',
            '.main-content',
            '#content'
        ]
        
        for selector in selectors:
            element = soup.select_one(selector)
            if element:
                content = element.get_text(separator='\n', strip=True)
                if content and len(content) > 50:
                    return self.clean_content(content)
        
        # Fallback: body içeriği
        body = soup.find('body')
        if body:
            content = body.get_text(separator='\n', strip=True)
            return self.clean_content(content)[:1000]
        
        return None
    
    def clean_content(self, content: str) -> str:
        """İçeriği temizle"""
        # Çoklu boşlukları tek yap
        content = re.sub(r'\s+', ' ', content)
        
        # Çoklu yeni satırları düzenle
        content = re.sub(r'\n\s*\n', '\n\n', content)
        
        # Başlangıç ve sondan boşlukları kaldır
        content = content.strip()
        
        return content
    
    def extract_date(self, soup: BeautifulSoup) -> datetime:
        """Antalya Üniversitesi için özel tarih çıkarma"""
        
        # 1. İçerikten tam tarih arama (detay sayfalar için)
        content_text = soup.get_text()
        
        # Türkçe tarih formatları arama (saat bilgisi dahil)
        turkish_date_patterns = [
            r'(\d{1,2})\s+(Ocak|Şubat|Mart|Nisan|Mayıs|Haziran|Temmuz|Ağustos|Eylül|Ekim|Kasım|Aralık)\s+(\d{4})\s+(\d{1,2}):(\d{2})',  # DD Month YYYY HH:MM
            r'(\d{1,2})\s+(Ocak|Şubat|Mart|Nisan|Mayıs|Haziran|Temmuz|Ağustos|Eylül|Ekim|Kasım|Aralık)\s+(\d{4})',
            r'(\d{1,2})\s(Ocak|Şubat|Mart|Nisan|Mayıs|Haziran|Temmuz|Ağustos|Eylül|Ekim|Kasım|Aralık)\s(\d{4})',
            r'(\d{1,2})\.(\d{1,2})\.(\d{4})\s+(\d{1,2}):(\d{2})',  # DD.MM.YYYY HH:MM
            r'(\d{1,2})\.(\d{1,2})\.(\d{4})',
            r'(\d{4})-(\d{1,2})-(\d{1,2})\s+(\d{1,2}):(\d{2})',  # YYYY-MM-DD HH:MM
            r'(\d{4})-(\d{1,2})-(\d{1,2})'
        ]
        
        for pattern in turkish_date_patterns:
            matches = re.findall(pattern, content_text)
            for match in matches:
                parsed_date = self.parse_date_from_match(match, pattern)
                if parsed_date:
                    logger.info(f"Detay sayfasından tarih bulundu: {parsed_date}")
                    return parsed_date
        
        # 2. Ana sayfadaki göreli tarihleri çözümle
        relative_patterns = [
            (r'(\d+)\s*gün\s*önce', 'days'),
            (r'(\d+)\s*hafta\s*önce', 'weeks'),
            (r'(\d+)\s*ay\s*önce', 'months'),
            (r'bugün', 'today'),
            (r'dün', 'yesterday')
        ]
        
        for pattern, unit in relative_patterns:
            match = re.search(pattern, content_text, re.IGNORECASE)
            if match:
                if unit == 'today':
                    return datetime.now()  # Bugün ise şu anki saat
                elif unit == 'yesterday':
                    return datetime.now() - timedelta(days=1)  # Dün ise 24 saat önce
                elif match.groups():
                    num = int(match.group(1))
                    base_time = datetime.now()  # Gerçek saat kullan
                    
                    if unit == 'days':
                        result_date = base_time - timedelta(days=num)
                    elif unit == 'weeks':
                        result_date = base_time - timedelta(weeks=num)
                    elif unit == 'months':
                        # Yaklaşık olarak 30 gün
                        result_date = base_time - timedelta(days=num * 30)
                    else:
                        continue
                    
                    logger.info(f"Göreli tarihten hesaplanan: {result_date} ({num} {unit} önce)")
                    return result_date
        
        # 3. Standart CSS selectors
        selectors = [
            '.date', '.publish-date', '.announcement-date', '.duyuru-tarihi',
            'time', '.post-date', '.created-date', '.news-date'
        ]
        
        for selector in selectors:
            element = soup.select_one(selector)
            if element:
                date_text = element.get_text(strip=True)
                parsed_date = self.parse_date(date_text)
                if parsed_date:
                    logger.info(f"CSS selector ile tarih bulundu: {parsed_date}")
                    return parsed_date
        
        # 4. Meta tags
        meta_dates = soup.find_all('meta', attrs={'name': re.compile(r'date', re.I)})
        for meta in meta_dates:
            content = meta.get('content')
            if content:
                parsed_date = self.parse_date(content)
                if parsed_date:
                    logger.info(f"Meta tag ile tarih bulundu: {parsed_date}")
                    return parsed_date
        
        # 5. URL'den tarih çıkarma (son çare)
        url_date = self.extract_date_from_url()
        if url_date:
            return url_date
        
        # Varsayılan: şu anki zaman
        logger.warning("Hiçbir tarih bulunamadı, varsayılan tarih kullanılıyor")
        return datetime.now()
    
    def parse_date(self, date_text: str) -> Optional[datetime]:
        """Tarih stringini parse et"""
        date_patterns = [
            r'(\d{1,2})[./](\d{1,2})[./](\d{4})',  # DD/MM/YYYY
            r'(\d{4})[/-](\d{1,2})[/-](\d{1,2})',  # YYYY-MM-DD
            r'(\d{1,2})\s+(Ocak|Şubat|Mart|Nisan|Mayıs|Haziran|Temmuz|Ağustos|Eylül|Ekim|Kasım|Aralık)\s+(\d{4})',  # Turkish months
            r'(\d{1,2})[./](\d{1,2})[./](\d{2})',  # DD/MM/YY
            r'(\d{1,2})\s(\w+)\s(\d{4})',  # DD Month YYYY
            r'(\d{4})\s(\d{1,2})\s(\d{1,2})'  # YYYY MM DD
        ]
        
        turkish_months = {
            'Ocak': 1, 'Şubat': 2, 'Mart': 3, 'Nisan': 4,
            'Mayıs': 5, 'Haziran': 6, 'Temmuz': 7, 'Ağustos': 8,
            'Eylül': 9, 'Ekim': 10, 'Kasım': 11, 'Aralık': 12
        }
        
        for pattern in date_patterns:
            match = re.search(pattern, date_text)
            if match:
                try:
                    groups = match.groups()
                    
                    if len(groups) == 3:
                        if groups[1] in turkish_months:
                            # Turkish date format (DD Month YYYY)
                            day, month_name, year = groups
                            month = turkish_months[month_name]
                            try:
                                return datetime(int(year), month, int(day))
                            except ValueError as e:
                                logger.warning(f"Türkçe tarih dönüştürme hatası: {e}")
                                continue
                        else:
                            # Numeric date format
                            try:
                                if len(groups[0]) == 4:  # YYYY-MM-DD format
                                    year, month, day = groups
                                elif len(groups[2]) == 4:  # DD/MM/YYYY format  
                                    day, month, year = groups
                                elif len(groups[2]) == 2:  # DD/MM/YY format
                                    day, month, year = groups
                                    year = int(year)
                                    # 2-digit year conversion: 00-30 = 2000-2030, 31-99 = 1931-1999
                                    if year <= 30:
                                        year += 2000
                                    else:
                                        year += 1900
                                else:
                                    continue
                                
                                # Tarih değerlerini kontrol et
                                year, month, day = int(year), int(month), int(day)
                                
                                if not (1 <= month <= 12):
                                    continue
                                if not (1 <= day <= 31):
                                    continue
                                if not (1900 <= year <= 2050):
                                    continue
                                    
                                return datetime(year, month, day)
                                
                            except (ValueError, TypeError) as e:
                                logger.warning(f"Sayısal tarih dönüştürme hatası: {e}")
                                continue
                
                except ValueError:
                    continue
        
        return None
    
    def extract_image(self, soup: BeautifulSoup, base_url: str) -> Optional[str]:
        """Duyuru görselini çıkar"""
        try:
            # Görsel seçicileri (en yaygın olanlardan başlayarak)
            selectors = [
                'img[src*="upload"]',
                'img[src*="image"]', 
                'img[src*="content"]',
                '.content img',
                '.post-content img',
                '.announcement-content img',
                'article img',
                '.main-content img',
                'img[alt*="duyuru"]',
                'img[alt*="announcement"]',
                'img:not([src*="logo"]):not([src*="icon"]):not([src*="banner"])'
            ]
            
            for selector in selectors:
                img_elements = soup.select(selector)
                for img in img_elements:
                    src = img.get('src')
                    # src bazen list olabiliyor, string'e çevir
                    if isinstance(src, list):
                        src = src[0] if src else None
                    if src and isinstance(src, str) and self.is_valid_image_url(src):
                        # Relative URL'yi absolute'a çevir
                        full_url = urljoin(base_url, src)
                        
                        # Görsel boyutu kontrolü (data-* attributelarından)
                        width = img.get('width') or img.get('data-width', '0')
                        height = img.get('height') or img.get('data-height', '0')
                        
                        try:
                            if int(str(width)) >= 200 and int(str(height)) >= 200:
                                return full_url
                        except (ValueError, TypeError):
                            pass
                        
                        # Alt text kontrolü
                        alt = img.get('alt', '')
                        if isinstance(alt, list):
                            alt = alt[0] if alt else ''
                        alt = alt.lower() if alt else ''
                        if any(keyword in alt for keyword in ['duyuru', 'announcement', 'content', 'main']):
                            return full_url
                        
                        # İlk uygun görseli döndür
                        return full_url
            
            return None
            
        except Exception as e:
            logger.error(f"Görsel çıkarma hatası: {e}")
            return None
    
    def is_valid_image_url(self, url: str) -> bool:
        """Geçerli görsel URL'si mi kontrol et"""
        if not url:
            return False
        
        # Geçersiz URL'ler
        invalid_patterns = [
            'data:image',  # Base64 encoded images
            'javascript:',
            'logo',
            'icon',
            'favicon',
            'avatar',
            'profile',
            'banner',
            'header',
            'footer',
            'navigation',
            'menu'
        ]
        
        url_lower = url.lower()
        for pattern in invalid_patterns:
            if pattern in url_lower:
                return False
        
        # Geçerli görsel uzantıları
        valid_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp']
        return any(ext in url_lower for ext in valid_extensions) or 'upload' in url_lower
    
    def extract_category(self, soup: BeautifulSoup, url: str) -> str:
        """Geliştirilmiş kategori çıkarma"""
        title = self.extract_title(soup) or ""
        content = self.extract_content(soup) or ""
        combined_text = (title + " " + content + " " + url).lower()
        
        # Çok daha detaylı kategori tanımları
        categories = {
            'Akademik': {
                'keywords': [
                    'egitim', 'education', 'ders', 'sinav', 'exam', 'vize', 'final', 
                    'akademik', 'ogrenci', 'student', 'lisans', 'yuksek lisans', 
                    'doktora', 'program', 'kayit', 'basvuru', 'not', 'transkript',
                    'okul', 'fakulte', 'bolum', 'mezuniyet', 'diploma', 'sertifika',
                    'ders programi', 'ogretim', 'mufredat', 'kredi', 'gano', 'harc',
                    'yatay gecis', 'dikey gecis', 'cift anadal', 'yan dal',
                    'staj', 'tez', 'proje', 'lab', 'laboratuvar', 'atölye'
                ],
                'weight': 1.5
            },
            'Sinav': {
                'keywords': [
                    'sinav', 'exam', 'test', 'quiz', 'vize', 'final', 'büt', 'but',
                    'mazeret', 'tek ders', 'yeterlilik', 'placement', 'yerleştirme',
                    'soru', 'cevap', 'puanlama', 'değerlendirme', 'not', 'başarı',
                    'geçme notu', 'ortalama', 'gano', 'başarısızlık', 'tekrar'
                ],
                'weight': 2.0
            },
            'Burs': {
                'keywords': [
                    'burs', 'scholarship', 'kredi', 'finansal', 'yardim', 'destek',
                    'öğrenim kredisi', 'başarı bursu', 'sosyal yardım', 'kyk',
                    'harç', 'ücret', 'ödeme', 'taksit', 'indirim', 'muafiyet',
                    'ekonomik', 'maddi', 'para', 'ödül', 'teşvik', 'destekleme'
                ],
                'weight': 2.5
            },
            'Sosyal': {
                'keywords': [
                    'sosyal', 'social', 'etkinlik', 'event', 'festival', 'konser',
                    'parti', 'toplanti', 'buluşma', 'turnuva', 'yarışma', 'gezi',
                    'kamp', 'kulüp', 'society', 'organizasyon', 'aktivite',
                    'şenlik', 'kutlama', 'anma', 'tören', 'mezuniyet töreni',
                    'konferans', 'seminer', 'panel', 'söyleşi', 'sunum'
                ],
                'weight': 1.8
            },
            'İdari': {
                'keywords': [
                    'idari', 'administrative', 'yönetim', 'kurul', 'komite', 
                    'senato', 'rektör', 'dekan', 'müdür', 'koordinatör', 'başkan',
                    'sekreter', 'memur', 'personel', 'kadro', 'atama', 'görevlendirme',
                    'toplantı', 'karar', 'yönetmelik', 'tüzük', 'yönerge',
                    'prosedür', 'işlem', 'başvuru', 'dilekçe', 'form'
                ],
                'weight': 1.2
            },
            'Spor': {
                'keywords': [
                    'spor', 'sport', 'maç', 'turnuva', 'athletics', 'futbol', 
                    'basketbol', 'voleybol', 'tenis', 'yüzme', 'koşu', 'atletizm',
                    'jimnastik', 'fitness', 'sağlık', 'egzersiz', 'antrenman',
                    'takım', 'oyun', 'lig', 'şampiyona', 'madalya', 'kupa',
                    'sporcu', 'antrenör', 'hakem', 'sahne', 'salon'
                ],
                'weight': 2.2
            },
            'Toplum': {
                'keywords': [
                    'toplum', 'community', 'gönüllü', 'volunteer', 'yardım',
                    'sosyal sorumluluk', 'proje', 'kampanya', 'farkındalık',
                    'çevre', 'environment', 'sürdürülebilir', 'yeşil',
                    'kızılay', 'kan bağışı', 'darüşşafaka', 'hayırseverlik',
                    'yardımlaşma', 'dayanışma', 'birlik', 'beraberlik'
                ],
                'weight': 1.9
            },
            'Teknoloji': {
                'keywords': [
                    'teknoloji', 'technology', 'bilgisayar', 'computer', 'yazılım',
                    'software', 'donanım', 'hardware', 'internet', 'web', 'site',
                    'uygulama', 'app', 'program', 'sistem', 'network', 'ağ',
                    'veri', 'data', 'analiz', 'algoritma', 'kod', 'programming',
                    'digital', 'dijital', 'online', 'çevrimiçi', 'platform'
                ],
                'weight': 1.7
            }
        }
        
        # Puan hesaplama
        category_scores = {}
        for category, data in categories.items():
            score = 0
            keywords = data['keywords']
            weight = data['weight']
            
            for keyword in keywords:
                if keyword in combined_text:
                    # Başlıkta geçerse daha yüksek puan
                    if keyword in title.lower():
                        score += 4 * weight
                    # URL'de geçerse orta puan
                    elif keyword in url.lower():
                        score += 2 * weight
                    # İçerikte geçerse normal puan
                    else:
                        score += 1 * weight
                        
                    # Tam kelime eşleşmesi kontrolü (daha yüksek puan)
                    if f' {keyword} ' in f' {combined_text} ':
                        score += 1 * weight
            
            category_scores[category] = score
        
        # En yüksek puanlı kategoriyi döndür
        if category_scores:
            # Maksimum puanlı kategoriyi bul
            best_score = max(category_scores.values())
            if best_score > 0:
                for category, score in category_scores.items():
                    if score == best_score:
                        return category
        
        return 'Genel'
    
    def parse_date_from_match(self, match_groups, pattern):
        """Regex match'ten tarih parse et"""
        try:
            turkish_months = {
                'Ocak': 1, 'Şubat': 2, 'Mart': 3, 'Nisan': 4,
                'Mayıs': 5, 'Haziran': 6, 'Temmuz': 7, 'Ağustos': 8,
                'Eylül': 9, 'Ekim': 10, 'Kasım': 11, 'Aralık': 12
            }
            
            if len(match_groups) == 3:
                if isinstance(match_groups[1], str) and match_groups[1] in turkish_months:
                    # Türkçe format: DD Month YYYY
                    day, month_name, year = match_groups
                    month = turkish_months[month_name]
                    return datetime(int(year), month, int(day), 9, 0)  # Saat 9:00 varsayılan
                else:
                    # Sayısal format
                    if '.' in pattern:
                        # DD.MM.YYYY
                        day, month, year = match_groups
                    elif '-' in pattern:
                        # YYYY-MM-DD
                        year, month, day = match_groups
                    else:
                        return None
                    
                    return datetime(int(year), int(month), int(day), 9, 0)
        except (ValueError, TypeError) as e:
            logger.warning(f"Tarih match parse hatası: {e}")
            return None
    
    def extract_date_from_url(self):
        """URL'den tarih çıkarma son çare"""
        try:
            # URL'de tarih pattern'ları ara
            url_patterns = [
                r'/(\d{4})-(\d{1,2})-(\d{1,2})/',
                r'/(\d{4})/(\d{1,2})/(\d{1,2})/',
                r'_(\d{8})_',  # YYYYMMDD format
            ]
            
            for pattern in url_patterns:
                match = re.search(pattern, self.current_url if hasattr(self, 'current_url') else '')
                if match:
                    groups = match.groups()
                    if len(groups) >= 3:
                        year, month, day = groups[:3]
                        return datetime(int(year), int(month), int(day), 9, 0)
                    elif len(groups) == 1 and len(groups[0]) == 8:
                        # YYYYMMDD format
                        date_str = groups[0]
                        year = int(date_str[:4])
                        month = int(date_str[4:6])
                        day = int(date_str[6:8])
                        return datetime(year, month, day, 9, 0)
        except Exception as e:
            logger.warning(f"URL tarih parse hatası: {e}")
        
        return None

# Zamanlanmış scraping için
async def scheduled_scrape():
    """Zamanlanmış duyuru çekme (async)"""
    try:
        scraper = DuyuruScraper()
        yeni_duyurular = await scraper.scrape_announcements()
        logger.info(f"Zamanlanmış scraping tamamlandı: {len(yeni_duyurular)} yeni duyuru")
        
        # Discord'a gönder
        if yeni_duyurular:
            from bot import send_new_announcements
            await send_new_announcements(yeni_duyurular)
            
    except Exception as e:
        logger.error(f"Zamanlanmış scraping hatası: {e}")

if __name__ == "__main__":
    # Test için
    import asyncio
    async def test():
        scraper = DuyuruScraper()
        announcements = await scraper.scrape_announcements()
        print(f"Toplam {len(announcements)} duyuru bulundu")
    
    asyncio.run(test())

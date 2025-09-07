// Ana JavaScript Dosyası - Duyuru Takip Sistemi

document.addEventListener('DOMContentLoaded', function() {
    // Sayfa yüklendiğinde başlangıç işlemleri
    initializeApp();
});

/**
 * Uygulamayı başlat
 */
function initializeApp() {
    updateCurrentTime();
    setInterval(updateCurrentTime, 1000);
    
    updateLastUpdate();
    initializeTooltips();
    initializeAnimations();
    
    // Keyboard shortcuts
    document.addEventListener('keydown', handleKeyboardShortcuts);
    
    console.log('🤖 Duyuru Takip Sistemi başlatıldı');
}

/**
 * Mevcut zamanı güncelle
 */
function updateCurrentTime() {
    const now = new Date();
    const timeString = now.toLocaleString('tr-TR', {
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        day: '2-digit',
        month: '2-digit',
        year: 'numeric'
    });
    
    const timeElement = document.getElementById('current-time');
    if (timeElement) {
        timeElement.textContent = timeString;
    }
}

/**
 * Son güncelleme zamanını ayarla
 */
function updateLastUpdate() {
    const lastUpdateElement = document.getElementById('last-update');
    if (lastUpdateElement) {
        const now = new Date();
        lastUpdateElement.textContent = now.toLocaleString('tr-TR');
    }
}

/**
 * Bootstrap tooltipleri başlat
 */
function initializeTooltips() {
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
}

/**
 * Sayfa animasyonlarını başlat
 */
function initializeAnimations() {
    // Kartları animasyonla göster
    const cards = document.querySelectorAll('.card');
    cards.forEach((card, index) => {
        card.style.opacity = '0';
        card.style.transform = 'translateY(20px)';
        
        setTimeout(() => {
            card.style.transition = 'all 0.6s ease';
            card.style.opacity = '1';
            card.style.transform = 'translateY(0)';
        }, index * 100);
    });
    
    // Intersection Observer ile scroll animasyonları
    const observerOptions = {
        threshold: 0.1,
        rootMargin: '0px 0px -50px 0px'
    };
    
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('fade-in-up');
            }
        });
    }, observerOptions);
    
    document.querySelectorAll('.card, .table, .alert').forEach(el => {
        observer.observe(el);
    });
}

/**
 * Klavye kısayollarını işle
 */
function handleKeyboardShortcuts(e) {
    // Ctrl + M: Manuel scraping
    if (e.ctrlKey && e.key === 'm') {
        e.preventDefault();
        const manuelBtn = document.querySelector('[onclick*="manuelScrape"]');
        if (manuelBtn) {
            manuelBtn.click();
        }
    }
    
    // Ctrl + R: Sayfayı yenile
    if (e.ctrlKey && e.key === 'r') {
        e.preventDefault();
        location.reload();
    }
    
    // ESC: Modalleri kapat
    if (e.key === 'Escape') {
        const modals = document.querySelectorAll('.modal.show');
        modals.forEach(modal => {
            const modalInstance = bootstrap.Modal.getInstance(modal);
            if (modalInstance) {
                modalInstance.hide();
            }
        });
    }
}

/**
 * Manuel duyuru çekme
 */
function manuelScrape() {
    const btn = event.target;
    const originalText = btn.innerHTML;
    
    // Loading durumu
    btn.innerHTML = '<i class="fas fa-spinner fa-spin me-1"></i>Çekiliyor...';
    btn.disabled = true;
    btn.classList.add('pulse-animation');
    
    fetch('/api/scrape/manual')
        .then(response => {
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            return response.json();
        })
        .then(data => {
            if (data.success) {
                showAlert('success', `✅ ${data.mesaj || 'Scraping başarılı'}`);
                
                // Başarı durumunda sayfa bilgilerini güncelle
                setTimeout(() => {
                    updatePageStats();
                }, 1000);
                
                // 3 saniye sonra sayfayı yenile
                setTimeout(() => {
                    location.reload();
                }, 3000);
            } else {
                showAlert('danger', `❌ ${data.mesaj || 'Scraping hatası'}`);
            }
        })
        .catch(error => {
            console.error('Scraping error:', error);
            showAlert('danger', '❌ Bağlantı hatası oluştu. Lütfen tekrar deneyin.');
        })
        .finally(() => {
            btn.innerHTML = originalText;
            btn.disabled = false;
            btn.classList.remove('pulse-animation');
        });
}

/**
 * Duyuru durumunu değiştir (aktif/pasif)
 */
function toggleDuyuru(duyuruId) {
    const card = document.querySelector(`[data-id="${duyuruId}"]`);
    const btn = card ? card.querySelector('.btn-outline-success, .btn-outline-warning') : null;
    
    if (!btn) {
        showAlert('danger', 'Duyuru bulunamadı');
        return;
    }
    
    const originalClass = btn.className;
    btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i>';
    btn.disabled = true;
    
    fetch(`/api/duyuru/${duyuruId}/toggle`, {
        method: 'GET',
        headers: {
            'Content-Type': 'application/json',
        }
    })
        .then(response => {
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            return response.json();
        })
        .then(data => {
            if (data.success) {
                // Button durumunu güncelle
                const icon = btn.querySelector('i');
                if (data.aktif) {
                    btn.className = 'btn btn-outline-success btn-sm';
                    icon.className = 'fas fa-toggle-on';
                } else {
                    btn.className = 'btn btn-outline-warning btn-sm';
                    icon.className = 'fas fa-toggle-off';
                }
                
                showAlert('success', data.mesaj || 'Durum başarıyla değiştirildi');
                
                // Kart animasyonu
                if (card) {
                    card.style.transform = 'scale(1.02)';
                    setTimeout(() => {
                        card.style.transform = 'scale(1)';
                    }, 200);
                }
            } else {
                btn.className = originalClass;
                btn.innerHTML = '<i class="fas fa-toggle-off"></i>';
                showAlert('danger', data.mesaj || 'İşlem başarısız');
            }
        })
        .catch(error => {
            console.error('Toggle error:', error);
            btn.className = originalClass;
            btn.innerHTML = '<i class="fas fa-toggle-off"></i>';
            showAlert('danger', 'Bağlantı hatası oluştu');
        })
        .finally(() => {
            btn.disabled = false;
        });
}

/**
 * Alert mesajı göster
 */
function showAlert(type, message, duration = 5000) {
    // Mevcut alert'leri kaldır
    const existingAlerts = document.querySelectorAll('.alert-floating');
    existingAlerts.forEach(alert => alert.remove());
    
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type} alert-dismissible fade show alert-floating`;
    alertDiv.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        z-index: 9999;
        min-width: 300px;
        max-width: 500px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.15);
        border-radius: 8px;
        animation: slideInRight 0.3s ease-out;
    `;
    
    alertDiv.innerHTML = `
        <div class="d-flex align-items-center">
            <div class="flex-grow-1">
                ${message}
            </div>
            <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
        </div>
    `;
    
    // CSS animasyonu ekle
    if (!document.getElementById('alert-animations')) {
        const style = document.createElement('style');
        style.id = 'alert-animations';
        style.textContent = `
            @keyframes slideInRight {
                from {
                    transform: translateX(100%);
                    opacity: 0;
                }
                to {
                    transform: translateX(0);
                    opacity: 1;
                }
            }
            @keyframes slideOutRight {
                from {
                    transform: translateX(0);
                    opacity: 1;
                }
                to {
                    transform: translateX(100%);
                    opacity: 0;
                }
            }
        `;
        document.head.appendChild(style);
    }
    
    document.body.appendChild(alertDiv);
    
    // Otomatik kapanma
    setTimeout(() => {
        if (alertDiv.parentNode) {
            alertDiv.style.animation = 'slideOutRight 0.3s ease-in';
            setTimeout(() => {
                if (alertDiv.parentNode) {
                    alertDiv.remove();
                }
            }, 300);
        }
    }, duration);
    
    // Click ile kapanma
    alertDiv.querySelector('.btn-close').addEventListener('click', () => {
        alertDiv.style.animation = 'slideOutRight 0.3s ease-in';
        setTimeout(() => {
            if (alertDiv.parentNode) {
                alertDiv.remove();
            }
        }, 300);
    });
}

/**
 * Sayfa istatistiklerini güncelle
 */
function updatePageStats() {
    // Ana sayfadaki istatistikleri güncelle
    const toplamDuyuruElement = document.getElementById('toplam-duyuru');
    const bugunDuyuruElement = document.getElementById('bugun-duyuru');
    
    // Simulated update - gerçek implementasyon için API endpoint gerekli
    if (toplamDuyuruElement) {
        const currentValue = parseInt(toplamDuyuruElement.textContent) || 0;
        animateNumber(toplamDuyuruElement, currentValue, currentValue + Math.floor(Math.random() * 3));
    }
    
    if (bugunDuyuruElement) {
        const currentValue = parseInt(bugunDuyuruElement.textContent) || 0;
        animateNumber(bugunDuyuruElement, currentValue, currentValue + 1);
    }
}

/**
 * Sayıları animasyonla güncelle
 */
function animateNumber(element, start, end, duration = 1000) {
    const range = end - start;
    const startTime = performance.now();
    
    function updateNumber(currentTime) {
        const elapsed = currentTime - startTime;
        const progress = Math.min(elapsed / duration, 1);
        
        const current = Math.floor(start + (range * progress));
        element.textContent = current;
        
        if (progress < 1) {
            requestAnimationFrame(updateNumber);
        }
    }
    
    requestAnimationFrame(updateNumber);
}

/**
 * Duyuru detay modalı göster
 */
function showDuyuruModal(duyuruId) {
    const modal = new bootstrap.Modal(document.getElementById('duyuruModal'));
    const modalBody = document.getElementById('modalBody');
    const modalTitle = document.getElementById('modalTitle');
    
    // Loading state
    modalBody.innerHTML = `
        <div class="text-center py-4">
            <div class="spinner-custom mx-auto"></div>
            <p class="mt-3 text-muted">Duyuru detayları yükleniyor...</p>
        </div>
    `;
    modalTitle.textContent = 'Duyuru Detayları';
    
    modal.show();
    
    // API'den duyuru detaylarını çek (simulated)
    setTimeout(() => {
        modalBody.innerHTML = `
            <div class="alert alert-info border-left-info">
                <h6><i class="fas fa-info-circle me-2"></i>Duyuru ID: ${duyuruId}</h6>
                <p class="mb-0">Duyuru detayları API endpoint'i henüz implementasyonda...</p>
            </div>
            <div class="row">
                <div class="col-md-6">
                    <h6>Temel Bilgiler</h6>
                    <ul class="list-unstyled">
                        <li><strong>ID:</strong> ${duyuruId}</li>
                        <li><strong>Durum:</strong> <span class="badge bg-success">Aktif</span></li>
                        <li><strong>Kaynak:</strong> Web Scraping</li>
                    </ul>
                </div>
                <div class="col-md-6">
                    <h6>İstatistikler</h6>
                    <ul class="list-unstyled">
                        <li><strong>Görüntülenme:</strong> -</li>
                        <li><strong>Discord Paylaşım:</strong> ✅</li>
                        <li><strong>Oluşturma:</strong> ${new Date().toLocaleDateString('tr-TR')}</li>
                    </ul>
                </div>
            </div>
        `;
    }, 800);
}

/**
 * Form validasyonu
 */
function validateForm(formElement) {
    const inputs = formElement.querySelectorAll('input[required], select[required], textarea[required]');
    let isValid = true;
    
    inputs.forEach(input => {
        const value = input.value.trim();
        const group = input.closest('.mb-3, .form-group');
        
        // Mevcut hata mesajlarını kaldır
        const existingError = group.querySelector('.error-message');
        if (existingError) {
            existingError.remove();
        }
        
        input.classList.remove('is-invalid', 'is-valid');
        
        if (!value) {
            input.classList.add('is-invalid');
            showFieldError(group, 'Bu alan zorunludur');
            isValid = false;
        } else {
            input.classList.add('is-valid');
            
            // Özel validasyonlar
            if (input.type === 'email' && !isValidEmail(value)) {
                input.classList.remove('is-valid');
                input.classList.add('is-invalid');
                showFieldError(group, 'Geçerli bir e-posta adresi girin');
                isValid = false;
            }
            
            if (input.type === 'url' && !isValidUrl(value)) {
                input.classList.remove('is-valid');
                input.classList.add('is-invalid');
                showFieldError(group, 'Geçerli bir URL girin');
                isValid = false;
            }
        }
    });
    
    return isValid;
}

/**
 * Alan hatası göster
 */
function showFieldError(group, message) {
    const errorDiv = document.createElement('div');
    errorDiv.className = 'error-message text-danger small mt-1';
    errorDiv.textContent = message;
    group.appendChild(errorDiv);
}

/**
 * E-posta validasyonu
 */
function isValidEmail(email) {
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return emailRegex.test(email);
}

/**
 * URL validasyonu
 */
function isValidUrl(url) {
    try {
        new URL(url);
        return true;
    } catch {
        return false;
    }
}

/**
 * Local Storage yardımcı fonksiyonları
 */
const Storage = {
    set: function(key, value) {
        try {
            localStorage.setItem(key, JSON.stringify(value));
            return true;
        } catch (e) {
            console.error('Storage set error:', e);
            return false;
        }
    },
    
    get: function(key, defaultValue = null) {
        try {
            const item = localStorage.getItem(key);
            return item ? JSON.parse(item) : defaultValue;
        } catch (e) {
            console.error('Storage get error:', e);
            return defaultValue;
        }
    },
    
    remove: function(key) {
        try {
            localStorage.removeItem(key);
            return true;
        } catch (e) {
            console.error('Storage remove error:', e);
            return false;
        }
    }
};

/**
 * Kullanıcı tercihlerini kaydet
 */
function saveUserPreferences() {
    const preferences = {
        theme: document.body.getAttribute('data-theme') || 'light',
        language: 'tr',
        autoRefresh: Storage.get('autoRefresh', true),
        notifications: Storage.get('notifications', true)
    };
    
    Storage.set('userPreferences', preferences);
}

/**
 * Kullanıcı tercihlerini yükle
 */
function loadUserPreferences() {
    const preferences = Storage.get('userPreferences', {});
    
    if (preferences.theme) {
        document.body.setAttribute('data-theme', preferences.theme);
    }
    
    if (preferences.autoRefresh) {
        startAutoRefresh();
    }
}

/**
 * Otomatik yenileme başlat
 */
function startAutoRefresh(interval = 300000) { // 5 dakika
    const autoRefreshEnabled = Storage.get('autoRefresh', false);
    
    if (autoRefreshEnabled) {
        setInterval(() => {
            console.log('Otomatik yenileme...');
            updatePageStats();
        }, interval);
    }
}

/**
 * Sayfa performansını izle
 */
function trackPerformance() {
    if ('performance' in window) {
        window.addEventListener('load', () => {
            const loadTime = performance.timing.loadEventEnd - performance.timing.navigationStart;
            console.log(`Sayfa yüklenme süresi: ${loadTime}ms`);
            
            // Performans verilerini kaydet (opsiyonel)
            if (loadTime > 3000) {
                console.warn('Sayfa yavaş yüklendi');
            }
        });
    }
}

/**
 * Hata yakalama ve raporlama
 */
window.addEventListener('error', function(e) {
    console.error('JavaScript hatası:', {
        message: e.message,
        filename: e.filename,
        lineno: e.lineno,
        colno: e.colno,
        error: e.error
    });
    
    // Kullanıcıya hata bildirimi göster
    showAlert('warning', 'Bir teknik sorun oluştu. Sayfa yenilemeyi deneyin.', 8000);
});

// Uygulama başlatma
document.addEventListener('DOMContentLoaded', () => {
    loadUserPreferences();
    trackPerformance();
});

// Sayfa kapatılırken tercihler kaydet
window.addEventListener('beforeunload', () => {
    saveUserPreferences();
});

// Export fonksiyonlar (ES6 modül kullanımı için)
window.DuyuruApp = {
    manuelScrape,
    toggleDuyuru,
    showAlert,
    showDuyuruModal,
    validateForm,
    Storage
};

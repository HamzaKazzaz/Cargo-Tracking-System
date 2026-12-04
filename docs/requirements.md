# Kargo Gönderi Takip Sistemi - Gereksinim Listesi

## 1. Fonksiyonel Gereksinimler (Functional Requirements)
* **FR-01 (Gönderi Oluşturma - `POST /shipments`):** Alıcı, gönderici ve paket bilgilerini alarak benzersiz takip numarası (`TR-XXXXXXXX`) ile ilk statüsü `ACCEPTED` olan gönderi kaydı oluşturur.
* **FR-02 (Kargo Sorgulama - `GET /shipments/{tracking_code}`):** Takip numarası ile sorgulanan kargonun anlık durumunu ve zaman damgalı tüm hareket geçmişini listeler. Bulunamayan kayıtlar için `404 Not Found` döner.
* **FR-03 (Durum Güncelleme - `PATCH /shipments/{tracking_code}/status`):** Kargonun durumunu adım adım günceller (`ACCEPTED` $\rightarrow$ `IN_TRANSIT` $\rightarrow$ `OUT_FOR_DELIVERY` $\rightarrow$ `DELIVERED`) ve lokasyon bilgisini hareket loglarına işler.
* **FR-04 (Gönderi Listeleme & Filtreleme - `GET /shipments`):** Sistemdeki gönderileri durumlarına (`status`) göre filtreleyerek listeler.
* **FR-05 (Gönderi İptali - `DELETE /shipments/{tracking_code}`):** Dağıtıma çıkmamış (`ACCEPTED`) gönderilerin iptal edilmesini sağlar.
* **FR-06 (Sistem Sağlık Kontrolü - `GET /health`):** Bulut ve konteyner izleme sistemleri için API ve SQLite veritabanı bağlantı durumunu raporlar.

## 2. Fonksiyonel Olmayan Gereksinimler (Non-Functional Requirements)
* **NFR-01 (Veri Kalıcılığı):** SQLite veritabanı ve SQLAlchemy ORM ile ilişkisel bütünlük (`1:N`) korunmalıdır.
* **NFR-02 (API Dokümantasyonu):** FastAPI üzerinde otomatik OpenAPI / Swagger UI (`/docs`) sunulmalıdır.
* **NFR-03 (Otomatik Testler):** Kritik uç noktalar `pytest` ile izole test veritabanında doğrulanmalıdır.
* **NFR-04 (Taşınabilirlik & Bulut):** Docker imajı ile paketlenebilir olmalı ve PaaS bulut ortamında kesintisiz çalışmalıdır.
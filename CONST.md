# CONST.md — Değişmez Proje Gerçekleri ve Sistem Sabitleri

> [!NOTE]
> Bu dosya projenin teknik mimarisini, değiştirilemez kurallarını, sistem sabitlerini ve temel kısıtlarını tanımlar.
> Bu dosyadaki kurallar ve sınırlar kullanıcı onayı olmaksızın gevşetilemez veya çiğnenemez.

---

## 1. Proje Kimliği ve Temel Amaç
- **Proje Adı:** eticaret ab testi
- **Oluşturulma Tarihi:** 2026-12-28 19:45
- **Açıklama:** E-Ticaret / Dijital Ürün Analitiği, Cohort, RFM & A/B Test Karar Platformu. Python 3.12 ve çift motorlu SQL (PostgreSQL 16 üretim / SQLite 3.49 yerel doğrulama) üzerinde gerçek açık veri setleriyle uçtan uca istatistiksel analiz ve karar otomasyonu sunar.

---

## 2. Değişmez Mimari Kurallar ve Kısıtlar
- **Anti-Halüsinasyon ve Kanıt Kuralı:** Raporlardaki (`reports/executive_summary.md`, `README.md`, dashboardlar) her metrik gerçek çalıştırılmış `reports/analysis_results.json` çıktısından gelmelidir; ölçülmeyen her değer açıkça `"ölçülmedi"` olarak işaretlenir.
- **SRM Kalkanı:** `SRM_ALPHA = 0.001` altında Sample Ratio Mismatch tespit edilirse deney kararı istisnasız `BLOCKED_SRM` olur.
- **Veri Gizliliği ve Repo Hijyeni:** `.env` ve ham/işlenmiş veri dosyaları (`data/raw/`, `data/processed/*`) asla git'e eklenmez.
- **Çift Motorlu SQL Tutarlılığı:** `sql/*.sql` (PostgreSQL 16) ile `sql/sqlite/*.sql` (SQLite 3.49) aynı iş mantığını (dinamik snapshot tarihi, iptal filtreleme, `NTILE(5)` RFM, `M0 = %100` cohort ve kümülatif LTV) korumalıdır.

---

## 3. Sistem Sabitleri ve Konfigürasyon Sınırları
- `DEFAULT_ALPHA = 0.05` (iki yönlü anlamlılık düzeyi)
- `DEFAULT_POWER = 0.80` (hedef istatistiksel güç)
- `SRM_ALPHA = 0.001` (Sample Ratio Mismatch Ki-Kare eşiği)
- `RANDOM_SEED = 42` (Bootstrap, Bayesian ve CUPED A/A tekrarlanabilirlik çekirdeği)
- `BOOTSTRAP_ITERATIONS = 5000`
- `BAYESIAN_DRAWS = 50000`
- `DEFAULT_ROPE = 0.001`
- **UCI Online Retail ürün dışı stok kodları:** `POST`, `D`, `DOT`, `M`, `BANK CHARGES`, `AMAZONFEE`, `S`, `CRUK`, `C2`, `B`

---

## 4. AGENTS.md (SSOT) Referansı
- Bu dosyada tanımlanan sabitler ve kurallar, `AGENTS.md` dosyasındaki tek kaynak ajan yönergelerinin ayrılmaz bir parçasıdır. Ajan, aldığı her kararda bu dosyadaki değişmez kısıtlarla çelişmediğini teyit etmek zorundadır.

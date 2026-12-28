# E-Ticaret / Dijital Ürün Analitiği, Cohort & A/B Test Karar Platformu

[![CI](https://github.com/Cenkckr/eticaret-ab-testi/actions/workflows/ci.yml/badge.svg)](https://github.com/Cenkckr/eticaret-ab-testi/actions/workflows/ci.yml)
[![Live Dashboard](https://img.shields.io/badge/Live%20Dashboard-GitHub%20Pages-1b7f79?logo=githubpages&logoColor=white)](https://cenkckr.github.io/eticaret-ab-testi/)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-PostgreSQL%2016%20%7C%20SQLite%203.49-336791?logo=postgresql&logoColor=white)

Gerçek açık veri setleri üzerinde **çift motorlu SQL** (PostgreSQL 16 üretim şeması + SQLite 3.49 yerel çalıştırma) ile RFM, Cohort Retention, ARPU/LTV analizi ve **güç analizi, SRM, frekansçı testler, Bayesian Beta-Binomial, CUPED varyans azaltma ve O'Brien-Fleming ardışık izleme** içeren uçtan uca, tekrarlanabilir A/B test karar platformu.

> **Canlı Etkileşimli Dashboard (GitHub Pages):** https://cenkckr.github.io/eticaret-ab-testi/

---

## 1. Problem Tanımı ve İş Amacı

Dijital ürün, e-ticaret, CRM ve oyun/monetizasyon ekipleri iki kritik kararı veriye dayalı yönetmek zorundadır:
1. **Müşteri Değeri ve Elde Tutma (Retention / LTV):** Gelirin hangi segmentlerde yoğunlaştığını (Pareto), aylık cohort'ların nasıl eridiğini ve CRM bütçesinin hangi segmente aktarılacağını ölçmek.
2. **Güvenilir Ürün Deneyleri (A/B Testing):** Veri bütünlüğü hatalarını (SRM, hatalı eşleşme), aşırı uç değerleri (outlier), erken durdurma (peeking) riskini ve çoklu test yanlış pozitiflerini eleyerek net **SHIP / DO_NOT_SHIP / ITERATE_EXTEND / BLOCKED_SRM** kararı vermek.

- **Etkileşimli Rapor:** [dashboards/interactive_dashboard.html](dashboards/interactive_dashboard.html) (örneklem büyüklüğü hesaplayıcı + sıralanabilir RFM tablosu)
- **Yönetici Karar Özeti:** [reports/executive_summary.md](reports/executive_summary.md)
- **Power BI / Tableau DAX Şeması:** [dashboards/powerbi_dax_measures.md](dashboards/powerbi_dax_measures.md)

---

## 2. Veri Seti ve EDA

Tüm veri setleri `python -m src.run_pipeline` ile otomatik indirilir (`data/raw/` git dışında tutulur). Aşağıdaki sayılar doğrudan [reports/analysis_results.json](reports/analysis_results.json) dosyasındaki gerçek çalıştırma çıktılarıdır:

| Veri Seti | Ham Satır | Temizlik & Kalite Denetimi | Temiz Örneklem | Temel Bulgu |
|---|---:|---|---:|---|
| **UCI Online Retail** | `541,909` | `-9,288` iptal (`C*`), `-134,697` eksik `CustomerID`, `-40` negatif/sıfır, `-1,544` ürün dışı kod, `-5,187` mükerrer | `391,153` satır / `18,402` sipariş / `4,334` müşteri | £8,737,227.64 net gelir, AOV £474.80, İlk %20 = **%74.60** gelir (Gini `0.7152`) |
| **Cookie Cats A/B** | `90,189` | `0` eksik, `0` mükerrer; `sum_gamerounds` aşırı uç değer: `p99.9 = 1,073.62`, **`max = 49,854`** (`91` kayıt) | `90,189` oyuncu (`gate_30`: `44,700`, `gate_40`: `45,489`) | SRM geçti (`p=0.0086`), D7: **`-0.82 pp` (`p=0.0016`)** → `DO_NOT_SHIP` |
| **E-Commerce `ab_data`** | `294,478` | **`-3,893` hatalı grup/sayfa eşleşmesi (%1.322)**, `-1` mükerrer `user_id` | `290,584` kullanıcı (`old_page`: `145,274`, `new_page`: `145,310`) | SRM geçti (`p=0.9468`), Conv: `-0.16 pp` (`p=0.1899`) → `DO_NOT_SHIP` |

---

## 3. SQL RFM/Cohort ve A/B Metodolojisi

### Çift Motorlu SQL Katmanı (`sql/` & `sql/sqlite/`)
- `schema.sql`: Normalize `customers`, `orders`, `order_items`, `ab_experiments` tabloları ve indeksler.
- `rfm.sql`: Dinamik referans tarihli (`MAX(invoice_date) + 1 day`), `NTILE(5)` pencere fonksiyonlu R/F/M skorlama ve 11 CRM segmenti (`Champions`, `Cant Lose Them`, `At Risk` vb.).
- `cohort.sql`: Aylık `cohort_month`, `cohort_index`, `retention_rate`, `arpu` ve pencere toplamlı `cumulative_ltv`.
- `funnel_kpi.sql`: Yaşam döngüsü hunisi ve Pareto ilk %20 gelir payı sorgusu.

### İstatistiksel A/B Motoru (`src/ab_engine.py`)
- **Deney Planlama:** İki oranlı ve sürekli metrikler için güç analizi (`statsmodels`), MDE eğrisi ve trafik bazlı süre tahmini.
- **Bütünlük Kalkanları:** SRM Ki-Kare testi (`α=0.001`), grup/maruziyet eşleşme denetimi.
- **Çoklu Çıkarım:** Havuzlanmış Z-test (Wald + Newcombe-Wilson %95 GA), Welch t-test (Cohen's d), Mann-Whitney U (rank-biserial) ve vektörleştirilmiş Bootstrap %95 GA.
- **Bayesian Beta-Binomial:** Eşlenik posterior örnekleme (`50,000` çekim), `P(B>A)`, **Beklenen Kayıp (Expected Loss)** ve ROPE.
- **CUPED Varyans Azaltma:** Deng vd. (2013) havuzlanmış $\theta$ kestiricisi — gerçek UCI Online Retail H1→H2 A/A testinde (`n=1,923`) **`%68.27` varyans azaltma (`3.152×` efektif örneklem)**.
- **Ardışık Test & Çoklu Test:** **O'Brien-Fleming** sınırları ile peeking denetimi; **Bonferroni, Holm ve Benjamini-Hochberg (FDR)** düzeltmeleri.
- **Otomatik Karar Matrisi:** SRM hatasında koşulsuz `BLOCKED_SRM`, aksi halde anlamlılık + pratik MDE + guardrail kurallarıyla karar.

---

## 4. Dashboard Görselleri

### Aylık Cohort Retention & Kümülatif LTV
![Cohort Retention Heatmap](dashboards/assets/01_cohort_retention_heatmap.png)
![Cohort Cumulative LTV](dashboards/assets/02_cohort_cumulative_ltv.png)

### SQL RFM Segmentasyon & Gelir Yoğunlaşması
![RFM Segments Overview](dashboards/assets/03_rfm_segments_overview.png)

### Cookie Cats & E-Commerce A/B Test Karar Panelleri
![Cookie Cats AB Decision](dashboards/assets/04_cookie_cats_ab_decision.png)
![E-Commerce AB Sequential Peeking](dashboards/assets/05_ecom_ab_sequential_peeking.png)

### Gerçek Veri Üzerinde CUPED Varyans Azaltma Kıyaslaması
![CUPED Variance Reduction](dashboards/assets/06_cuped_variance_reduction.png)

---

## 5. Kurulum & Tek Komut Çalıştırma

```powershell
# 1. Sanal ortam ve bağımlılıklar (sistemdeki bilimsel paketleri devralır)
python -m venv --system-site-packages .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Uçtan uca pipeline (veri indirme, SQLite, SQL RFM/Cohort, A/B, CUPED, 6 grafik, HTML dashboard)
.\.venv\Scripts\python.exe -m src.run_pipeline

# Önbelleklenmiş veri ile hızlı tekrar çalıştırma
.\.venv\Scripts\python.exe -m src.run_pipeline --skip-download

# 3. Otomatik testler (birim + SQLite + gerçek veri regresyon) ve kod kalite denetimi
.\.venv\Scripts\pytest.exe -v
.\.venv\Scripts\ruff.exe check src tests

# Yalnızca birim + SQLite testleri (ham veri olmadan CI ortamı gibi)
.\.venv\Scripts\pytest.exe -v -m "not real_data and not postgres"

# 4. Canlı PostgreSQL 16 ↔ SQLite 3.49 parite testi (Docker veya GitHub Actions CI)
docker compose up -d
$env:POSTGRES_DSN="postgresql://analytics:analytics_local@localhost:5432/abtest_analytics"
.\.venv\Scripts\pytest.exe -v -m postgres
```

**CI & Ölçülmeyen Yerel Adımlar:**
- **GitHub Actions CI (`.github/workflows/ci.yml`):** Her push/PR'da `ruff`, birim/SQLite testleri ve canlı `postgres:16-alpine` ↔ SQLite 3.49 parite testi otomatik çalışır (**canlı CI'da geçti**: run `52343648744`).
- **GitHub Pages (`.github/workflows/pages.yml`):** `dashboards/interactive_dashboard.html` ve grafik varlıklarını https://cenkckr.github.io/eticaret-ab-testi/ adresinde canlı yayınlar.
- **Yerelde Ölçülmeyenler:** Yerel Docker PostgreSQL container testi (`Docker daemon kapalı` — ancak CI'da canlı `postgres:16-alpine` doğrulandı), R çapraz doğrulama betiği (`r_validation/ab_validation.R`, `Rscript` kurulu değil) ve manuel Power BI Desktop `.pbix` ekran görüntüsü bu yerel ortamda **`ölçülmedi`**.

---

## 6. Proje Yapısı

```text
abtest/
├── data/
│   ├── README.md                  # Açık veri kaynakları ve veri kalitesi notları
│   ├── raw/                       # Ham indirilen dosyalar (.gitignore'da)
│   └── processed/                 # SQLite DB ve BI CSV dışa aktarımları (.gitignore'da)
├── sql/
│   ├── schema.sql                 # PostgreSQL 16 üretim şeması
│   ├── rfm.sql                    # PostgreSQL RFM segmentasyonu
│   ├── cohort.sql                 # PostgreSQL aylık cohort, retention, ARPU, LTV
│   ├── funnel_kpi.sql             # PostgreSQL huni & Pareto sorgusu
│   └── sqlite/                    # Yerel doğrulama için SQLite 3.49 karşılıkları
├── src/
│   ├── config.py                  # Yollar, URL'ler ve istatistik sabitleri
│   ├── data_loader.py             # Atomik indirici, temizleme/EDA ve SQLite yükleyici
│   ├── ab_engine.py               # Güç, SRM, Z/Welch/MW/Bootstrap, Bayesian, CUPED, OBF
│   ├── cohort_rfm.py              # SQL yürütücü, CRM playbook ve BI dışa aktarım
│   ├── funnel_metrics.py          # Huni, segment KPI ve Pareto/Gini hesaplayıcı
│   ├── visualizations.py          # 6 PNG grafik üreticisi
│   ├── dashboard_builder.py       # Etkileşimli HTML executive dashboard üreticisi
│   └── run_pipeline.py            # Ana orkestratör CLI
├── notebooks/
│   └── ab_test_framework.ipynb    # Çalıştırılmış analiz & doğrulama defteri
├── r_validation/
│   └── ab_validation.R            # Base-R çapraz doğrulama betiği
├── dashboards/
│   ├── interactive_dashboard.html # Sıfır-bağımlılıklı etkileşimli HTML dashboard
│   ├── powerbi_dax_measures.md    # Star schema ve Power BI DAX / Tableau rehberi
│   └── assets/                    # Üretilen 6 PNG görsel
├── reports/
│   ├── analysis_results.json      # Tüm gerçek istatistik ve KPI çıktıları
│   ├── executive_summary.md       # Tek sayfalık iş birimi karar özeti
│   └── PROGRESS.md                # Kilometre taşı günlüğü
├── tests/
│   ├── test_ab_engine.py            # A/B motoru birim testleri
│   ├── test_funnel_metrics.py       # Huni & Pareto testleri
│   ├── test_sql_cohort_rfm.py       # SQLite RFM/Cohort/Funnel entegrasyon testleri
│   ├── test_real_data_regression.py # 3 gerçek açık veri seti üzerinde regresyon testleri
│   └── test_postgres_parity.py      # PostgreSQL 16 ↔ SQLite 3.49 parite testleri (CI/Docker)
├── .github/workflows/
│   ├── ci.yml                       # Ruff + birim testleri + canlı PostgreSQL 16 CI
│   └── pages.yml                    # GitHub Pages dashboard dağıtımı
├── docker-compose.yml             # PostgreSQL 16-alpine servisi
├── pyproject.toml                 # pytest ve ruff ayarları
└── requirements.txt
```

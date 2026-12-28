# Veri Setleri (`data/`)

Bu klasör, analiz platformunun kullandığı **açık ve gerçek** veri setlerini barındırır. Ham dosyalar (`data/raw/`) ve türetilmiş CSV/DB çıktıları (`data/processed/`) `.gitignore` ile sürüm kontrolü dışında tutulur; tek komutla otomatik indirilir ve hazırlanır:

```powershell
python -m src.run_pipeline
```

## Kullanılan Açık Veri Setleri

| Veri Seti | Dosya Adı | Kaynak URL | Kullanım Amacı | Bilinen Veri Kalitesi Tuzakları |
|---|---|---|---|---|
| **UCI Online Retail** | `Online Retail.xlsx` | https://archive.ics.uci.edu/ml/machine-learning-databases/00352/Online%20Retail.xlsx | SQL RFM segmentasyonu, aylık Cohort/Retention/ARPU/LTV ve gerçek H1→H2 **CUPED** A/A varyans azaltma kıyaslaması | `C*` iptal faturaları, eksik `CustomerID`, negatif/sıfır miktar & fiyat, ürün dışı stok kodları (`POST`, `D`, `DOT`, `M`, `BANK CHARGES`, `AMAZONFEE`, `S`, `CRUK`) |
| **Cookie Cats Mobile Game A/B** | `cookie_cats.csv` | https://raw.githubusercontent.com/zunaira-ahmad/cookie-cats-ab-test/main/cookie_cats.csv | `gate_30` vs `gate_40` A/B testi: SRM, D1/D7 retention Z-test + Bayesian Beta-Binomial, oyun turu Welch/Mann-Whitney/Bootstrap, BH/Holm/Bonferroni | `sum_gamerounds` içinde aşırı uç değer (outlier) — hem ham hem uç değer temizlenmiş hem de parametrik olmayan testler raporlanır |
| **E-Commerce Landing Page A/B** | `ab_data.csv` | https://raw.githubusercontent.com/beery4010/Analyze-AB-Test-Results/master/ab_data.csv | `old_page` vs `new_page` A/B testi: atama bütünlüğü (mismatch) denetimi, SRM (temizlik öncesi/sonrası), Z-test, Bayesian ve **O'Brien-Fleming** günlük ardışık test | `control`/`new_page` ve `treatment`/`old_page` eşleşme hataları ile mükerrer `user_id` kayıtları |

## Üretilen BI Dışa Aktarımları (`data/processed/bi_exports/`)

Pipeline çalıştıktan sonra Power BI / Tableau Public'e doğrudan bağlanmak için aşağıdaki dosyalar üretilir:
- `rfm_customers.csv` — Müşteri bazında Recency, Frequency, Monetary, R/F/M skorları ve CRM segmenti
- `rfm_segments.csv` — Segment bazında özet KPI'lar ve CRM aksiyon önerileri
- `cohort_metrics.csv` — Aylık cohort, `cohort_index`, retention %, ARPU ve kümülatif LTV
- `ab_experiment_summary.csv` — Tüm deneylerin tek tabloda istatistik ve karar özeti

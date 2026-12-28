# PROGRESS.md — Oturum ve İlerleme Raporu

Bu dosya; seanslar boyunca tamamlanan kilometre taşlarını, mimari kararları, doğrulama kanıtlarını ve `backlog.md` `Done` bölümünden rotasyona uğrayan eski görev kayıtlarını kalıcı olarak belgeler.

---

## [2026-12-28 19:45] — Proje Başlangıç Kurulumu
- **Durum:** Tamamlandı
- **Kapsam:**
  - `AGENTS.md` tek kaynak (SSOT) ve `GEMINI.md` / `CLAUDE.md` ince yönlendiricileri kuruldu.
  - `@CONST.md` değişmez kurallar ve sistem sabitleri kütüğü oluşturuldu.
  - `@backlog.md` Anti-Half-Done kalkanı ve `@backlog-log.md` çalışma logu bağlandı.
  - `reports/` dizini merkezi analiz ve rapor arama merkezi olarak tayin edildi.
  - `.env` gizlilik koruması `.gitignore` ile sağlandı.
  - Yerel Git deposu başlatıldı ve ilk sürüm commit'lendi.

## [2026-12-28 19:57] — E-Ticaret Analitik, Cohort & A/B Test Karar Platformu v1.0
- **Durum:** Tamamlandı
- **Kapsam & Değişen Dosyalar:**
  - Ortam & Konfigürasyon: `requirements.txt`, `pyproject.toml`, `docker-compose.yml`, `data/README.md`, `.gitignore`, `AGENTS.md`.
  - Çift Motorlu SQL: `sql/{schema,rfm,cohort,funnel_kpi}.sql` (PostgreSQL 16) ve `sql/sqlite/{schema,rfm,cohort,funnel_kpi}.sql` (SQLite 3.49).
  - Python Platformu: `src/{config,data_loader,ab_engine,cohort_rfm,funnel_metrics,visualizations,dashboard_builder,run_pipeline}.py` ve `r_validation/ab_validation.R`.
  - Çıktılar: `reports/analysis_results.json`, `reports/executive_summary.md`, `dashboards/interactive_dashboard.html`, `dashboards/powerbi_dax_measures.md`, `dashboards/assets/01..06_*.png`, `notebooks/ab_test_framework.ipynb`, `README.md`.
  - Testler: `tests/{test_ab_engine,test_funnel_metrics,test_sql_cohort_rfm}.py`.
- **Gerçek Ölçülen Özet Bulgular:**
  - UCI Online Retail: `18,402` sipariş, `4,334` müşteri, `£8,737,227.64` net gelir, İlk %20 = `%74.60` gelir (Gini `0.7152`), M1 Retention `%22.55`.
  - Cookie Cats A/B (`n=90,189`): SRM geçti (`p=0.0086`), D7 Retention `-0.82 pp` (`p=0.0016`, BH `p=0.0062`), Bayesian `P(B>A)=%0.09` → `DO_NOT_SHIP`.
  - E-Commerce `ab_data` (`n=290,584` temiz): `3,893` hatalı eşleşme temizlendi, SRM geçti (`p=0.9468`), dönüşüm `-0.16 pp` (`p=0.1899`) → `DO_NOT_SHIP`.
  - CUPED (UCI H1→H2, `n=1,923`): **`%68.27`** varyans azaltma, **`3.152×`** efektif örneklem çarpanı.
- **Doğrulama:** `pytest -v` → `16 passed in 1.09s`; `ruff check src tests` → `All checks passed!`; `python -m src.run_pipeline --skip-download` → exit 0.
- **Ölçülmeyenler:** Canlı PostgreSQL container (Docker kapalı), `Rscript` çalıştırması (kurulu değil), Power BI `.pbix` manuel ekran görüntüsü.

## [2026-12-28 20:00] — `CONST.md` Sabitleri & GitHub Yayını
- **Durum:** Tamamlandı
- **Kapsam:**
  - Kullanıcı onayıyla `CONST.md` değişmez mimari kurallar (Anti-Halüsinasyon, SRM kalkanı, veri gizliliği, çift motorlu SQL tutarlılığı) ve istatistiksel sabitlerle (`DEFAULT_ALPHA=0.05`, `DEFAULT_POWER=0.80`, `SRM_ALPHA=0.001`, `RANDOM_SEED=42`, `BOOTSTRAP_ITERATIONS=5000`, `BAYESIAN_DRAWS=50000`, `DEFAULT_ROPE=0.001`, ürün dışı stok kodları) dolduruldu.
  - `.gitignore` içine `data/processed/*.json` eklendi.
  - `Cenkckr/eticaret-ab-testi` public GitHub reposu oluşturma ve push adımı başlatıldı.

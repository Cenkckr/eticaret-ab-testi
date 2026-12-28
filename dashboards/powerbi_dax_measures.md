# Power BI & Tableau Public Dashboard Mimarisi ve DAX Ölçüleri

> [!NOTE]
> Bu doküman, `data/processed/bi_exports/` altında pipeline tarafından üretilen temiz BI tablolarını Power BI Desktop veya Tableau Public'e bağlamak için **yıldız şema (Star Schema)** modelini ve hazır DAX ölçülerini içerir.
> Power BI Desktop GUI ekran görüntüsü (`.pbix` dışa aktarımı) bu ortamda manuel etkileşim gerektirdiğinden **`ölçülmedi`** olarak işaretlenmiştir. Hazır etkileşimli görünüm için [interactive_dashboard.html](interactive_dashboard.html) ve `dashboards/assets/*.png` dosyalarını kullanabilirsiniz.

---

## 1. Veri Modeli (Star Schema)

```mermaid
erDiagram
    rfm_segments ||--o{ rfm_customers : "segment"
    rfm_customers ||--o{ cohort_metrics : "cohort_month (mantiksal)"
    ab_experiment_summary {
        string experiment
        string metric
        float rate_control
        float rate_treatment
        float abs_lift
        float p_value
        float prob_b_beats_a
        bool srm_detected
        string decision
    }
    rfm_segments {
        string segment PK
        int customers
        float total_revenue
        float revenue_share_pct
        float avg_monetary
        float avg_order_value
        string crm_action
    }
    rfm_customers {
        int customer_id PK
        int recency_days
        int frequency
        float monetary
        int r_score
        int f_score
        int m_score
        string segment FK
    }
    cohort_metrics {
        date cohort_month
        int cohort_index
        int cohort_size
        int active_customers
        float retention_rate
        float period_revenue
        float arpu
        float cumulative_ltv
    }
```

---

## 2. Power BI DAX Ölçüleri (Kopyala-Yapıştır Hazır)

### Temel E-Ticaret KPI'ları
```dax
Total Net Revenue =
SUM ( rfm_customers[monetary] )

Active Customers =
DISTINCTCOUNT ( rfm_customers[customer_id] )

Total Orders =
SUM ( rfm_customers[frequency] )

Average Order Value (AOV) =
DIVIDE ( [Total Net Revenue], [Total Orders], 0 )

ARPU (Average Revenue Per Customer) =
DIVIDE ( [Total Net Revenue], [Active Customers], 0 )

Repeat Purchase Rate % =
VAR RepeatCust =
    CALCULATE (
        DISTINCTCOUNT ( rfm_customers[customer_id] ),
        rfm_customers[frequency] >= 2
    )
RETURN
    DIVIDE ( RepeatCust, [Active Customers], 0 )
```

### RFM Segment Payı
```dax
Segment Revenue Share % =
DIVIDE (
    [Total Net Revenue],
    CALCULATE ( [Total Net Revenue], ALL ( rfm_segments[segment] ) ),
    0
)

Segment Customer Share % =
DIVIDE (
    [Active Customers],
    CALCULATE ( [Active Customers], ALL ( rfm_segments[segment] ) ),
    0
)
```

### Cohort Retention & Kümülatif LTV
```dax
Cohort Retention % =
DIVIDE (
    SUM ( cohort_metrics[active_customers] ),
    SUM ( cohort_metrics[cohort_size] ),
    0
)

Cohort ARPU =
DIVIDE (
    SUM ( cohort_metrics[period_revenue] ),
    SUM ( cohort_metrics[cohort_size] ),
    0
)

Weighted Cumulative LTV =
DIVIDE (
    SUMX (
        cohort_metrics,
        cohort_metrics[cumulative_ltv] * cohort_metrics[cohort_size]
    ),
    SUM ( cohort_metrics[cohort_size] ),
    0
)
```

### A/B Test Karar Ölçüleri
```dax
AB Absolute Lift (pp) =
SUM ( ab_experiment_summary[abs_lift] ) * 100

AB Status Label =
VAR HasSRM = MAX ( ab_experiment_summary[srm_detected] )
VAR Dec = SELECTEDVALUE ( ab_experiment_summary[decision] )
RETURN
    IF ( HasSRM, "BLOCKED - SRM", Dec )
```

---

## 3. Tableau Public Kurulum Adımları

1. Önce `python -m src.run_pipeline` komutunu çalıştırarak `data/processed/bi_exports/*.csv` dosyalarını üretin.
2. Tableau Public'te **Text File** bağlantısı ile `cohort_metrics.csv`, `rfm_segments.csv` ve `ab_experiment_summary.csv` dosyalarını ekleyin.
3. Önerilen 3 Sayfa:
   - **Sayfa 1 (Retention & LTV):** `cohort_index` (Columns) × `cohort_month` (Rows) → Color: `AVG(retention_rate)` (Square Heatmap).
   - **Sayfa 2 (RFM Segmentasyon):** `segment` × `revenue_share_pct` ve `customer_share_pct` yan yana bar grafik + tooltip içinde `crm_action`.
   - **Sayfa 3 (A/B Karar Kartı):** `experiment` × `metric` × `abs_lift` (Renk: `decision`, Filtre: `srm_detected`).

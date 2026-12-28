# Yönetici Özeti — E-Ticaret Analitik, Cohort & A/B Test Karar Raporu

> **Kaynak:** `reports/analysis_results.json` (`2026-12-28 16:53 UTC` çalıştırma çıktısı). Bu rapordaki tüm metrikler gerçek açık veri setleri üzerinde çalıştırılan analizlerden alınmıştır; ölçülmeyen kalemler açıkça **`ölçülmedi`** olarak işaretlenmiştir.

---

## 1. E-Ticaret Gelir, Cohort Retention ve RFM Özeti (UCI Online Retail)

- **Veri Dönemi & Kalite:** `2010-12-01` → `2011-12-09` (not: `2011-12` ayı 9 Aralık'ta sona erer; kısmi aydır). `541,909` ham satırdan iptal faturaları (`9,288`), eksik `CustomerID` (`134,697`), negatif/sıfır miktar-fiyat (`40`), ürün dışı stok kodları (`1,544`) ve mükerrer kayıtlar (`5,187`) temizlenerek **`391,153` satır / `18,402` sipariş / `4,334` tekil müşteri** elde edildi.
- **Temel KPI'lar:** Toplam net gelir **£8,737,227.64**, ortalama sipariş tutarı (AOV) **£474.80**, medyan sipariş tutarı **£301.65**, İngiltere sipariş payı **%90.09** (`37` ülke).
- **Pareto & Yaşam Döngüsü:** En değerli **%20 müşteri toplam gelirin %74.60'ını** (£6,518,378.98) üretiyor (**Gini: `0.7152`**). Ortalama LTV **£2,015.97**, medyan LTV **£662.57** (oran: `3.04×`). Müşterilerin **%65.27'si (`2,829`)** tekrar sipariş (2+) verirken **%34.52'si (`1,496`)** 4+ siparişe ulaşıyor.
- **Cohort Retention & LTV (Ağırlıklı Ortalama):** `M0: %100` (£508.83) → `M1: %22.55` (£637.22 kümülatif LTV) → `M3: %25.63` (£971.92) → `M6: %27.18` (£1,554.80) → `M12: %26.47` (£5,032.55; 1 gözlemlenen cohort).
- **RFM Segment Öne Çıkanlar:**
  - **`Champions`:** Müşterilerin **%22.87'si (`991`)**, toplam gelirin **%65.62'si (£5,732,967.14)**; ort. LTV £5,785.03. Öneri: VIP erken erişim ve referans programı.
  - **`Loyal Customers`:** **%10.43 (`452`)**, gelir payı **%10.53 (£920,300.94)**. Öneri: sadakat çarpanı ve çapraz satış bundle'ları.
  - **`Cant Lose Them`:** **%5.10 (`221`)**, gelir payı **%6.29 (£549,136.77)**, ort. Recency `125.8` gün. Öneri: yüksek öncelikli birebir CRM kazanım teklifi.
  - **`At Risk`:** **%9.94 (`431`)**, gelir payı **%3.62 (£315,953.51)**. Öneri: hedefli win-back kampanyası ve anket.

---

## 2. Deney 1 Kararı — Cookie Cats (`gate_30` vs `gate_40`)

| Kontrol / Metrik | `gate_30` (Kontrol) | `gate_40` (Yeni) | Fark (Lift) | p-Değeri | Karar / Yorum |
|---|---:|---:|---:|---:|---|
| **SRM ($\alpha=0.001$)** | `44,700` (%49.56) | `45,489` (%50.44) | χ² = `6.9024` | `0.0086` | **GEÇTİ** (sınır üstü, ancak izleme önerilir) |
| **D1 Retention** | %44.82 (`20,034`) | %44.23 (`20,119`) | `-0.59 pp` (%-1.32) | `0.0744` | Anlamsız; `P(B>A)=%3.74` |
| **D7 Retention (Birincil)** | %19.02 (`8,502`) | %18.20 (`8,279`) | **`-0.82 pp`** (%-4.31) | **`0.0016`** | **Anlamlı düşüş**; 95% GA `[-1.33, -0.31] pp` |
| **Oyun Turu (Ham Welch)** | ort. `52.46` | ort. `51.30` | `-1.16` | `0.3759` | Uç değer (`max=49,854`) varyansı şişiriyor (`std=256.72`) |
| **Oyun Turu (p99.9 Trim)** | ort. `50.09` | ort. `49.81` | `-0.28` | `0.6467` | Bootstrap GA `[-1.50, +0.94]`; fark yok |
| **Oyun Turu (Mann-Whitney)** | med. `17.0` | med. `16.0` | r = `-0.0075` | `0.0502` | Sınırda, çoklu testte anlamsız |

- **Çoklu Test Düzeltmesi (D7 Retention):** Bonferroni = `0.0062`, Holm = `0.0062`, **BH-FDR = `0.0062`** (tüm yöntemlerde anlamlı düşüş korunuyor). Diğer metrikler BH-FDR sonrası reddedilemedi (`retention_1: 0.0992`, `MW: 0.0992`, `trimmed Welch: 0.6467`).
- **Bayesian Karar:** `P(gate_40 > gate_30) = %0.094`, **Beklenen Kayıp (B seçilirse) = `0.008191`** (A seçilirse `0.000001`).
- **Nihai Karar: `DO_NOT_SHIP`** — Kapıyı 30. seviyeden 40. seviyeye taşımayın; `gate_30` korunmalıdır.

---

## 3. Deney 2 Kararı — E-Ticaret Landing Page (`old_page` vs `new_page`)

- **Veri Bütünlüğü Denetimi:** `294,478` ham satırda **`3,893` hatalı grup/sayfa eşleşmesi (%1.322)** (`control`+`new_page` / `treatment`+`old_page`) ve `1` mükerrer kullanıcı tespit edilip temizlendi (`290,584` tekil kullanıcı).
- **SRM Kontrolü:** Temiz veride χ² = `0.0045`, `p = 0.9468` (**GEÇTİ**).
- **Dönüşüm Testi:** `control (old_page)` %12.04 (`17,489/145,274`) vs `treatment (new_page)` %11.88 (`17,264/145,310`). Fark **`-0.16 pp`** (%-1.31), `z = -1.3109`, **`p = 0.1899`**, 95% GA `[-0.39, +0.08] pp`.
- **Bayesian & Ardışık İzleme:** `P(new > old) = %9.57`, Beklenen Kayıp(B) = `0.001628`, ROPE (±0.1 pp) olasılığı = `%30.19`. **O'Brien-Fleming** `23` günlük ardışık takipte hem naif eşik (`±1.96`) hem OBF sınırı `0` gün aşıldı.
- **Nihai Karar: `DO_NOT_SHIP`** — Yeni sayfa için istatistiksel veya ticari bir kazanç kanıtı yoktur; `old_page` korunmalıdır.

---

## 4. Metodoloji Kıyaslaması — Gerçek Veri Üzerinde CUPED (H1 → H2)

UCI Online Retail'de hem H1 (`< 2011-06-01`) hem H2 (`>= 2011-06-01`) döneminde aktif olan `1,923` tekrar müşteri üzerinde rastgele 50/50 A/A bölünmesi yapıldı (%99 winsorized harcama: H1 cap £13,845.81, H2 cap £26,384.04):
- **Pre/Post Korelasyon:** `r = 0.8266` (`θ = 1.4381`)
- **Varyans Azaltma:** **`%68.27`** (`SE` ve `%95 GA` genişliğinde **`%43.64` daralma**)
- **Efektif Örneklem Çarpanı:** **`3.152×`** (aynı istatistiksel güç için ~%68 daha az kullanıcı/süre!)
- **A/A Güvenilirlik:** Hem ham (`p = 0.3566`) hem CUPED (`p = 0.8610`) yanlış pozitif üretmedi; 95% GA `[-£447.57, +£161.30]` → **`[-£186.91, +£156.26]`** bandına daraldı.

---

## 5. Ölçülmeyen Kalemler (Açık Bildirim)

- **Canlı PostgreSQL 16 Container Testi:** `ölçülmedi` (Docker daemon bu ortamda kapalı; şema/sorgular `sql/*.sql` altında hazır, yerel doğrulama SQLite 3.49 üzerinde çalıştırıldı).
- **R Çapraz Doğrulama Betiği (`r_validation/ab_validation.R`):** `ölçülmedi` (`Rscript` sistemde kurulu değil).
- **Power BI Desktop `.pbix` Ekran Görüntüsü:** `ölçülmedi` (manuel GUI dışa aktarımı gerektirir; DAX ölçüleri `dashboards/powerbi_dax_measures.md` dosyasında hazırdır).

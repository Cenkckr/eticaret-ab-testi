# backlog.md — Yarım Kalan İş Kalkanı (Anti-Half-Done Shield)

> [!IMPORTANT] **Anti-Half-Done & Hafif Pano Kuralı**
> - Ne zaman bir görev oturum sonuna kadar yetişmez, engellenir veya yarıda bırakılırsa; nerede kalındığını, nelerin tamamlandığını ve bir sonraki somut kabul kriterini buraya yazmak ZORUNLUDUR.
> - `✅ Tamamlanan Görevler Arşivi (Done)` bölümünde **yalnızca son 8 görev** (her biri 1–2 satır) tutulur; daha eski ve detaylı kayıtlar `reports/PROGRESS.md` dosyasına taşınır (hedef tavan: `<= 150 satır / 15 KB`).

---

## 🚀 Aktif / Yürütülen Görev (In Progress)
*(Şu an üzerinde çalışılan tek odak görevi)*

- **Aktif Görev:** Yok (E-ticaret analitik, cohort & A/B test platformu uçtan uca tamamlandı).
- **Sonraki Odak:** İsteğe bağlı: `CONST.md` sabitlerinin onayla doldurulması, canlı PostgreSQL/R doğrulaması ve GitHub'a push.

---

## 🛑 Yarım Kalan İş / Askıdaki Görevler (Anti-Half-Done Checkpoint)
*(Oturum biterken veya kesinti anında doldurulan alan)*

- **Beklemede Olan Görev:** Yok

<!--
Örnek format:
### [Görev Adı] — Durdurulma Tarihi: YYYY-MM-DD HH:MM
- **Tamamlanan Kısımlar:** Yapılan işlerin özeti ve dosya yolları.
- **Kaldığı Yer & Blokaj:** Hangi fonksiyon/test aşamasında kesildi, neden durdu?
- **Doğrulama Durumu:** Testler geçti mi, hata mesajı var mı?
- **Sonraki Somut Kabul Kriteri (Next Action):** Bir sonraki oturumda yapılacak ilk 1-2 net eylem.
-->

---

## 📋 Bekleyen Görevler (Backlog Items)
*(Öncelik sırasına göre planlanan geliştirmeler)*

- [ ] 1. Kullanıcı onayıyla `CONST.md` istatistiksel sabitlerinin doldurulması
- [ ] 2. Docker daemon açıldığında `docker compose up -d` ile canlı PostgreSQL 16 doğrulaması (`ölçülmedi`)
- [ ] 3. Rscript kurulduğunda `r_validation/ab_validation.R` çapraz doğrulaması (`ölçülmedi`)
- [ ] 4. Power BI Desktop üzerinde `dashboards/powerbi_dax_measures.md` ile manuel `.pbix` dışa aktarımı (`ölçülmedi`)

---

## ✅ Tamamlanan Görevler Arşivi (Done)
*(Yalnızca son 8 görev — detaylar ve eskiler `reports/PROGRESS.md` içinde)*

- [x] **[2026-12-28 19:57] Uçtan uca E-Ticaret Analitik, Cohort & A/B Platformu v1.0:** Çift motorlu SQL (PostgreSQL 16 + SQLite 3.49), `src/` Python motoru (Bayesian, CUPED, O'Brien-Fleming, BH/Holm/Bonferroni), 3 gerçek açık veri seti çalıştırması, 6 PNG grafik, etkileşimli HTML dashboard, çalıştırılmış notebook, DAX rehberi, `reports/executive_summary.md`, `README.md` ve `16/16` pytest + ruff geçişi.
- [x] **[2026-12-28 19:45] Proje başlangıç kurulumu:** `AGENTS.md` (SSOT), `GEMINI.md`/`CLAUDE.md` yönlendiricileri, `CONST.md`, `notes.md`, `backlog.md`, `backlog-log.md`, `reports/` ve yerel Git deposu oluşturuldu.

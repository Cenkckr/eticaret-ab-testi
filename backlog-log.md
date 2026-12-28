# backlog-log.md — Ajan Operasyon ve Ara Karalama Defteri

> [!NOTE] **Kullanım ve Temizleme Kuralı**
> - Bu dosya (`backlog-log.md`), ajanın `backlog.md`'deki aktif görevi yürütürken kullandığı canlı çalışma defteridir.
> - Ajan; hipotezlerini, ara komut çıktılarını, debug notlarını ve doğrulama sonuçlarını buraya yazar.
> - **Görev başarıyla tamamlanıp doğrulandığında, bu dosya aşağıdaki 4 satırlık temiz özetle sıfırlanır.** Görev yarıda kalırsa, `backlog.md`'deki Anti-Half-Done kaydının kanıtı olarak korunur.

---

## 📝 Canlı Çalışma Notları (Active Workspace Log)
*(Aktif görev yürütülürken buraya yazılır; görev doğrulanıp kapanınca aşağıdaki 4 satıra sıfırlanır)*

- **Son Tamamlanan Görev:** CV/Portföy hazırlaştırma — gerçek veri regresyon testleri, PostgreSQL CI paritesi, GitHub Pages ve repo vitrin temizliği (2026-12-28 20:03)
- **Son Güncelleme:** 2026-12-28 20:03
- **Doğrulama Özeti:** `pytest -v` → `21 passed, 1 deselected`; `pytest -v -m "not real_data and not postgres"` → `16 passed, 6 deselected`; `ruff check src tests` → `All checks passed!`; `test_postgres_parity` yerelde `ölçülmedi` (Docker kapalı / `psycopg` kurulu değil).
- **Durum:** Hazır / Temiz

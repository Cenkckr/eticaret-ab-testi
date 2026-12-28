"""Self-contained interactive HTML Executive Dashboard builder."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.config import INTERACTIVE_DASHBOARD_PATH


def build_interactive_dashboard(
    results: dict[str, Any],
    out_path: Path = INTERACTIVE_DASHBOARD_PATH,
) -> Path:
    """Build a zero-dependency interactive HTML dashboard embedding real analysis JSON."""
    payload = json.dumps(results, ensure_ascii=False)

    html = f"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>E-Ticaret Analitik, Cohort & A/B Test Karar Platformu</title>
  <style>
    :root {{
      --navy: #1f4e79;
      --teal: #1b7f79;
      --bg: #f4f6f9;
      --card: #ffffff;
      --text: #1e293b;
      --muted: #64748b;
      --border: #e2e8f0;
      --green: #16a34a;
      --red: #dc2626;
      --orange: #d97706;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg); color: var(--text); line-height: 1.5;
    }}
    header {{
      background: linear-gradient(135deg, #102a43 0%, #1f4e79 65%, #1b7f79 100%);
      color: #fff; padding: 24px 32px; box-shadow: 0 2px 10px rgba(0,0,0,0.12);
    }}
    header h1 {{ margin: 0 0 6px 0; font-size: 22px; }}
    header p {{ margin: 0; opacity: 0.88; font-size: 13.5px; }}
    .tabs {{
      display: flex; flex-wrap: wrap; gap: 6px; padding: 14px 32px;
      background: #fff; border-bottom: 1px solid var(--border); position: sticky; top: 0; z-index: 10;
    }}
    .tab-btn {{
      border: 1px solid var(--border); background: #f8fafc; color: var(--text);
      padding: 8px 14px; border-radius: 6px; cursor: pointer; font-weight: 600; font-size: 13px;
    }}
    .tab-btn.active {{ background: var(--navy); color: #fff; border-color: var(--navy); }}
    main {{ max-width: 1320px; margin: 22px auto; padding: 0 24px 48px; }}
    .panel {{ display: none; }}
    .panel.active {{ display: block; }}
    .kpi-grid {{
      display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
      gap: 14px; margin-bottom: 20px;
    }}
    .kpi-card {{
      background: var(--card); border: 1px solid var(--border); border-radius: 10px;
      padding: 16px 18px; box-shadow: 0 1px 3px rgba(0,0,0,0.04);
    }}
    .kpi-label {{ font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }}
    .kpi-val {{ font-size: 24px; font-weight: 700; color: var(--navy); margin-top: 4px; }}
    .kpi-sub {{ font-size: 12px; color: var(--muted); margin-top: 3px; }}
    .card {{
      background: var(--card); border: 1px solid var(--border); border-radius: 10px;
      padding: 20px; margin-bottom: 18px; box-shadow: 0 1px 3px rgba(0,0,0,0.04);
    }}
    .card h2 {{ margin: 0 0 12px 0; font-size: 16.5px; color: var(--navy); }}
    .chart-img {{ width: 100%; height: auto; border-radius: 6px; border: 1px solid var(--border); }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ padding: 9px 10px; border-bottom: 1px solid var(--border); text-align: left; }}
    th {{ background: #f1f5f9; font-weight: 600; cursor: pointer; user-select: none; }}
    tr:hover td {{ background: #f8fafc; }}
    .badge {{
      display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 11.5px; font-weight: 700;
    }}
    .badge-red {{ background: #fee2e2; color: var(--red); }}
    .badge-green {{ background: #dcfce7; color: var(--green); }}
    .badge-orange {{ background: #fef3c7; color: var(--orange); }}
    .calc-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }}
    .calc-grid label {{ display: block; font-size: 12px; color: var(--muted); margin-bottom: 4px; }}
    .calc-grid input {{
      width: 100%; padding: 8px 10px; border: 1px solid var(--border); border-radius: 6px; font-size: 14px;
    }}
    footer {{ text-align: center; font-size: 12px; color: var(--muted); padding: 18px; }}
  </style>
</head>
<body>
  <header>
    <h1>E-Ticaret / Dijital Ürün Analitiği, Cohort &amp; A/B Test Karar Platformu</h1>
    <p id="header-sub">Gerçek açık veri çıktıları — reports/analysis_results.json ile otomatik üretildi</p>
  </header>

  <nav class="tabs">
    <button class="tab-btn active" data-tab="overview">Genel Bakış</button>
    <button class="tab-btn" data-tab="cohort">Cohort &amp; LTV</button>
    <button class="tab-btn" data-tab="rfm">RFM &amp; CRM Playbook</button>
    <button class="tab-btn" data-tab="cc">Cookie Cats A/B</button>
    <button class="tab-btn" data-tab="ecom">E-Ticaret A/B &amp; Peeking</button>
    <button class="tab-btn" data-tab="cuped">CUPED &amp; Güç Hesaplayıcı</button>
  </nav>

  <main>
    <section id="tab-overview" class="panel active">
      <div class="kpi-grid" id="overview-kpis"></div>
      <div class="card">
        <h2>Karar Özeti (Tüm Deneyler)</h2>
        <table>
          <thead><tr><th>Deney</th><th>Birincil Metrik</th><th>Etki (Lift)</th><th>p-Değeri</th><th>SRM</th><th>Karar</th></tr></thead>
          <tbody id="decision-summary-body"></tbody>
        </table>
      </div>
      <div class="card">
        <h2>Müşteri Yaşam Döngüsü Hunisi (UCI Online Retail)</h2>
        <table>
          <thead><tr><th>Aşama</th><th>Müşteri</th><th>Adım Dönüşüm %</th><th>Kayıp (Drop-off) %</th><th>Kümülatif %</th></tr></thead>
          <tbody id="ecom-funnel-body"></tbody>
        </table>
      </div>
    </section>

    <section id="tab-cohort" class="panel">
      <div class="card">
        <h2>Aylık Cohort Retention Matrisi</h2>
        <img class="chart-img" src="assets/01_cohort_retention_heatmap.png" alt="Cohort Retention Heatmap" />
      </div>
      <div class="card">
        <h2>Kümülatif LTV Eğrileri</h2>
        <img class="chart-img" src="assets/02_cohort_cumulative_ltv.png" alt="Cumulative LTV" />
      </div>
    </section>

    <section id="tab-rfm" class="panel">
      <div class="card">
        <h2>RFM Segment Dağılımı &amp; Gelir Payı</h2>
        <img class="chart-img" src="assets/03_rfm_segments_overview.png" alt="RFM Segments" />
      </div>
      <div class="card">
        <h2>RFM Segment KPI &amp; CRM Aksiyon Tablosu (Başlığa tıklayıp sırala)</h2>
        <table id="rfm-table">
          <thead>
            <tr>
              <th data-col="segment">Segment</th>
              <th data-col="customers">Müşteri</th>
              <th data-col="customer_share_pct">Müşteri %</th>
              <th data-col="revenue_share_pct">Gelir %</th>
              <th data-col="total_revenue">Toplam Gelir (£)</th>
              <th data-col="avg_monetary">Ort. LTV (£)</th>
              <th data-col="avg_frequency">Ort. Sipariş</th>
              <th data-col="avg_recency_days">Ort. Recency (gün)</th>
              <th>CRM Aksiyonu</th>
            </tr>
          </thead>
          <tbody id="rfm-tbody"></tbody>
        </table>
      </div>
    </section>

    <section id="tab-cc" class="panel">
      <div class="card">
        <h2>Cookie Cats A/B Karar Paneli (gate_30 vs gate_40)</h2>
        <img class="chart-img" src="assets/04_cookie_cats_ab_decision.png" alt="Cookie Cats AB" />
      </div>
      <div class="card">
        <h2>Çoklu Test Düzeltmesi (Bonferroni / Holm / BH-FDR)</h2>
        <table>
          <thead><tr><th>Metrik</th><th>Ham p-Değeri</th><th>Bonferroni p</th><th>Holm p</th><th>BH-FDR p</th><th>BH Karar (α=0.05)</th></tr></thead>
          <tbody id="cc-multitest-body"></tbody>
        </table>
      </div>
    </section>

    <section id="tab-ecom" class="panel">
      <div class="card">
        <h2>E-Ticaret Landing Page A/B &amp; O'Brien-Fleming Ardışık İzleme</h2>
        <img class="chart-img" src="assets/05_ecom_ab_sequential_peeking.png" alt="Ecommerce AB Sequential" />
      </div>
      <div class="card">
        <h2>Veri Bütünlüğü &amp; SRM Denetimi</h2>
        <div id="ecom-integrity-box"></div>
      </div>
    </section>

    <section id="tab-cuped" class="panel">
      <div class="card">
        <h2>CUPED Varyans Azaltma (Gerçek UCI Online Retail H1 → H2)</h2>
        <img class="chart-img" src="assets/06_cuped_variance_reduction.png" alt="CUPED Variance Reduction" />
      </div>
      <div class="card">
        <h2>Etkileşimli Örneklem Büyüklüğü &amp; Süre Hesaplayıcı (İki Oranlı Z-Test)</h2>
        <div class="calc-grid">
          <div><label>Baz Dönüşüm Oranı (%)</label><input id="calc-base" type="number" step="0.1" value="12.0" /></div>
          <div><label>Hedef Göreli Artış MDE (%)</label><input id="calc-mde" type="number" step="0.5" value="5.0" /></div>
          <div><label>Anlamlılık Düzeyi α</label><input id="calc-alpha" type="number" step="0.01" value="0.05" /></div>
          <div><label>İstatistiksel Güç (1-β)</label><input id="calc-power" type="number" step="0.05" value="0.80" /></div>
          <div><label>Günlük Toplam Trafik</label><input id="calc-traffic" type="number" step="500" value="10000" /></div>
        </div>
        <div class="kpi-grid" style="margin-top:16px;" id="calc-output"></div>
      </div>
    </section>
  </main>

  <footer>Tüm sayılar <code>reports/analysis_results.json</code> dosyasındaki gerçek analiz çıktılarından üretilmiştir.</footer>

  <script>
    const DATA = {payload};

    document.querySelectorAll('.tab-btn').forEach(btn => {{
      btn.addEventListener('click', () => {{
        document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
        document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
        btn.classList.add('active');
        document.getElementById('tab-' + btn.dataset.tab).classList.add('active');
      }});
    }});

    const fmtGBP = v => '£' + Number(v).toLocaleString('en-US', {{ maximumFractionDigits: 0 }});
    const fmtNum = v => Number(v).toLocaleString('en-US');

    function badgeFor(status) {{
      if (status === 'SHIP') return `<span class="badge badge-green">${{status}}</span>`;
      if (status === 'DO_NOT_SHIP' || status === 'BLOCKED_SRM') return `<span class="badge badge-red">${{status}}</span>`;
      return `<span class="badge badge-orange">${{status}}</span>`;
    }}

    // Header & Overview KPIs
    const retailAudit = DATA.online_retail.eda_audit;
    const pareto = DATA.online_retail.pareto;
    const m1 = DATA.online_retail.cohort_summary.milestones.M1 || {{}};
    const cc = DATA.cookie_cats;
    const ec = DATA.ecom_ab;
    const cup = DATA.cuped_benchmark;

    document.getElementById('header-sub').textContent =
      `Son çalıştırma: ${{DATA.generated_at}} | Veri dönemi: ${{retailAudit.date_min}} → ${{retailAudit.date_max}}`;

    const kpis = [
      ['Net Gelir (UCI Retail)', fmtGBP(retailAudit.total_net_revenue), `${{fmtNum(retailAudit.clean_orders)}} temiz sipariş`],
      ['Aktif Müşteri', fmtNum(retailAudit.unique_customers), `AOV: ${{fmtGBP(retailAudit.avg_order_value)}}`],
      ['Pareto (İlk %20 Payı)', `${{pareto.top_share_pct}}%`, `Gini: ${{pareto.gini}} | Medyan LTV: ${{fmtGBP(pareto.median_ltv)}}`],
      ['M1 Cohort Retention', `${{m1.weighted_retention_pct ?? 'ölçülmedi'}}%`, `${{DATA.online_retail.cohort_summary.total_cohorts}} aylık cohort`],
      ['CUPED Varyans Azaltma', `${{cup.variance_reduction_pct}}%`, `${{cup.effective_sample_multiplier}}× efektif örneklem`],
    ];
    document.getElementById('overview-kpis').innerHTML = kpis.map(
      ([l, v, s]) => `<div class="kpi-card"><div class="kpi-label">${{l}}</div><div class="kpi-val">${{v}}</div><div class="kpi-sub">${{s}}</div></div>`
    ).join('');

    // Decisions summary
    const decRows = [
      ['Cookie Cats (gate_30 vs gate_40)', 'D7 Retention', `${{(cc.retention_7_ztest.abs_lift * 100).toFixed(2)}} pp`, cc.retention_7_ztest.p_value.toFixed(4), cc.srm.srm_detected ? 'FAIL' : 'PASS', cc.decision.status],
      ['E-Commerce AB (old vs new_page)', 'Conversion Rate', `${{(ec.conversion_ztest.abs_lift * 100).toFixed(2)}} pp`, ec.conversion_ztest.p_value.toFixed(4), ec.srm_clean.srm_detected ? 'FAIL' : 'PASS', ec.decision.status],
    ];
    document.getElementById('decision-summary-body').innerHTML = decRows.map(
      r => `<tr><td>${{r[0]}}</td><td>${{r[1]}}</td><td>${{r[2]}}</td><td>${{r[3]}}</td><td>${{r[4]}}</td><td>${{badgeFor(r[5])}}</td></tr>`
    ).join('');

    // E-commerce funnel
    document.getElementById('ecom-funnel-body').innerHTML = DATA.online_retail.lifecycle_funnel.map(
      r => `<tr><td>${{r.stage}}</td><td>${{fmtNum(r.users)}}</td><td>${{r.step_conversion_pct}}%</td><td>${{r.step_dropoff_pct}}%</td><td>${{r.cumulative_conversion_pct}}%</td></tr>`
    ).join('');

    // RFM sortable table
    let rfmRows = [...DATA.online_retail.rfm_segments];
    let sortDir = -1;
    function renderRFM() {{
      document.getElementById('rfm-tbody').innerHTML = rfmRows.map(r => `
        <tr>
          <td><strong>${{r.segment}}</strong></td>
          <td>${{fmtNum(r.customers)}}</td>
          <td>${{r.customer_share_pct}}%</td>
          <td>${{r.revenue_share_pct}}%</td>
          <td>${{fmtGBP(r.total_revenue)}}</td>
          <td>${{fmtGBP(r.avg_monetary)}}</td>
          <td>${{r.avg_frequency}}</td>
          <td>${{r.avg_recency_days}}</td>
          <td>${{r.crm_action}}</td>
        </tr>`).join('');
    }}
    document.querySelectorAll('#rfm-table th[data-col]').forEach(th => {{
      th.addEventListener('click', () => {{
        const col = th.dataset.col;
        sortDir *= -1;
        rfmRows.sort((a, b) => (a[col] > b[col] ? 1 : -1) * sortDir);
        renderRFM();
      }});
    }});
    renderRFM();

    // Cookie Cats multitest
    document.getElementById('cc-multitest-body').innerHTML = cc.multiple_testing.map(r => `
      <tr>
        <td>${{r.metric}}</td>
        <td>${{r.raw_p_value.toFixed(5)}}</td>
        <td>${{r.bonferroni_p.toFixed(5)}}</td>
        <td>${{r.holm_p.toFixed(5)}}</td>
        <td>${{r.fdr_bh_p.toFixed(5)}}</td>
        <td>${{r.fdr_bh_reject ? '<span class="badge badge-red">Red (Anlamlı)</span>' : '<span class="badge badge-orange">Yetersiz</span>'}}</td>
      </tr>`).join('');

    // Ecom integrity box
    const ea = ec.eda_audit;
    document.getElementById('ecom-integrity-box').innerHTML = `
      <p><strong>Ham Satır:</strong> ${{fmtNum(ea.raw_rows)}} |
      <strong>Hatalı Eşleşme Çıkarıldı:</strong> ${{fmtNum(ea.mismatch_rows_removed)}} (${{ea.mismatch_rate_pct}}%) |
      <strong>Mükerrer Kullanıcı:</strong> ${{fmtNum(ea.duplicate_users_removed)}} |
      <strong>Temiz Tekil Kullanıcı:</strong> ${{fmtNum(ea.clean_unique_users)}}</p>
      <p><strong>SRM (Temiz Veri):</strong> χ²=${{ec.srm_clean.chi2_stat}}, p=${{ec.srm_clean.p_value.toFixed(4)}} (${{ec.srm_clean.srm_detected ? 'SRM TESPİT EDİLDİ' : 'GEÇTİ'}})</p>
      <p><strong>Ardışık İzleme Uyarısı:</strong> ${{ec.sequential_summary.naive_peeking_cross_days}} günde naif p&lt;0.05 eşiği aşıldı mı?
      O'Brien-Fleming sınırı aşılan gün sayısı: <strong>${{ec.sequential_summary.obf_cross_days}}</strong>.</p>`;

    // Interactive sample size calculator (Normal approx matching statsmodels Cohen's h)
    function normInv(p) {{
      // Beasley-Springer-Moro approximation
      const a = [-3.969683028665376e1, 2.209460984245205e2, -2.759285104469687e2, 1.383577518672690e2, -3.066479806614716e1, 2.506628277459239e0];
      const b = [-5.447609879822406e1, 1.615858368580409e2, -1.556989798598866e2, 6.680131188771972e1, -1.328068155288572e1];
      const q = p < 0.5 ? p : 1 - p;
      const r = Math.sqrt(-2 * Math.log(q));
      const x = (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5]) / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1);
      return p < 0.5 ? -x : x;
    }}
    function updateCalc() {{
      const p1 = Math.max(0.001, Math.min(0.99, Number(document.getElementById('calc-base').value) / 100));
      const mde = Math.max(0.001, Number(document.getElementById('calc-mde').value) / 100);
      const alpha = Math.max(0.001, Math.min(0.2, Number(document.getElementById('calc-alpha').value)));
      const power = Math.max(0.5, Math.min(0.99, Number(document.getElementById('calc-power').value)));
      const traffic = Math.max(100, Number(document.getElementById('calc-traffic').value));
      const p2 = Math.min(0.999, p1 * (1 + mde));
      const h = Math.abs(2 * Math.asin(Math.sqrt(p2)) - 2 * Math.asin(Math.sqrt(p1)));
      const za = normInv(1 - alpha / 2);
      const zb = normInv(power);
      const nArm = Math.ceil(2 * Math.pow((za + zb) / h, 2));
      const nTot = nArm * 2;
      const days = Math.ceil(nTot / traffic);
      document.getElementById('calc-output').innerHTML = `
        <div class="kpi-card"><div class="kpi-label">Varyant Başına n</div><div class="kpi-val">${{fmtNum(nArm)}}</div></div>
        <div class="kpi-card"><div class="kpi-label">Toplam Örneklem</div><div class="kpi-val">${{fmtNum(nTot)}}</div></div>
        <div class="kpi-card"><div class="kpi-label">Hedef Oran</div><div class="kpi-val">${{(p2*100).toFixed(2)}}%</div></div>
        <div class="kpi-card"><div class="kpi-label">Tahmini Süre</div><div class="kpi-val">${{days}} gün</div></div>`;
    }}
    ['calc-base','calc-mde','calc-alpha','calc-power','calc-traffic'].forEach(id =>
      document.getElementById(id).addEventListener('input', updateCalc)
    );
    updateCalc();
  </script>
</body>
</html>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    return out_path

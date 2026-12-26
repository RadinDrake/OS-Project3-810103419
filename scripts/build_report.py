#!/usr/bin/env python3
"""Generate the Persian RTL HTML and PDF report for OS-CA3 from real experiment medians."""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MEDIANS_PATH = ROOT / "runs" / "experiment_medians.json"
REPORT_DIR = ROOT / "report"
HTML_PATH = REPORT_DIR / "report.html"
PDF_PATH = REPORT_DIR / "OS-CA3-Report.pdf"


def fmt(v, digits=3):
    if isinstance(v, int):
        return str(v)
    return f"{v:.{digits}f}"


def svg_bar_chart(title, items, unit, max_val=None, color="#1d4ed8"):
    """Build a crisp inline LTR/RTL-safe SVG horizontal bar chart."""
    width = 660
    bar_h = 26
    gap = 12
    top_pad = 36
    left_pad = 180
    right_pad = 95
    plot_w = width - left_pad - right_pad
    height = top_pad + len(items) * (bar_h + gap) + 16
    if max_val is None:
        max_val = max((v for _, v in items), default=1.0) * 1.15 or 1.0

    bars = []
    for idx, (label, val) in enumerate(items):
        y = top_pad + idx * (bar_h + gap)
        bw = max(2.0, (val / max_val) * plot_w)
        c = color[idx % len(color)] if isinstance(color, list) else color
        bars.append(
            f'<text x="{left_pad - 10}" y="{y + 17}" text-anchor="end" '
            f'font-size="12" fill="#1e293b" font-family="DejaVu Sans Mono, Noto Sans Arabic, sans-serif">{label}</text>'
            f'<rect x="{left_pad}" y="{y}" width="{plot_w}" height="{bar_h}" rx="4" fill="#f1f5f9"/>'
            f'<rect x="{left_pad}" y="{y}" width="{bw:.1f}" height="{bar_h}" rx="4" fill="{c}"/>'
            f'<text x="{left_pad + bw + 8:.1f}" y="{y + 17}" text-anchor="start" '
            f'font-size="12" font-weight="600" fill="#0f172a" font-family="DejaVu Sans Mono, sans-serif">'
            f'{val:.2f} {unit}</text>'
        )

    return (
        f'<div class="chart-box" dir="ltr">'
        f'<svg viewBox="0 0 {width} {height}" width="100%" xmlns="http://www.w3.org/2000/svg">'
        f'<text x="{width/2}" y="22" text-anchor="middle" font-size="13.5" font-weight="700" '
        f'fill="#0f172a" font-family="Noto Sans Arabic, sans-serif">{title}</text>'
        + "".join(bars)
        + "</svg></div>"
    )


def build_html(data: dict) -> str:
    ex = {k: v["median"] for k, v in data["experiments"].items()}
    ec = {k: v["metrics"] for k, v in data["edge_cases"].items()}

    chart_a = svg_bar_chart(
        "گروه الف — مقایسه نرخ تکمیل (ارسال بر ثانیه) در light.csv با ۳ جایگاه",
        [
            ("workers=1", ex["w1"]["throughput"]),
            ("workers=4", ex["w4"]["throughput"]),
            ("workers=8", ex["w8"]["throughput"]),
            ("Theoretical (3 slots)", 150.0),
        ],
        "sub/s",
        max_val=170.0,
        color=["#64748b", "#2563eb", "#1d4ed8", "#10b981"],
    )

    chart_b = svg_bar_chart(
        "گروه ب — اثر ظرفیت GPU در برابر CPU روی نرخ تکمیل در gpu_busy.csv",
        [
            ("gpu=1, cpu=8", ex["gpu1"]["throughput"]),
            ("gpu=1, cpu=16", ex["cpu16"]["throughput"]),
            ("gpu=2, cpu=8", ex["gpu2"]["throughput"]),
        ],
        "sub/s",
        max_val=68.0,
        color=["#dc2626", "#ea580c", "#16a34a"],
    )

    chart_c = svg_bar_chart(
        "گروه ج — میانگین انتظار نویسنده (commit_wait_ms) در global در برابر rw",
        [
            ("global (read=15ms)", ex["global15"]["mean_commit_wait_ms"]),
            ("rw (read=15ms)", ex["rw15"]["mean_commit_wait_ms"]),
            ("global (read=0ms)", ex["global0"]["mean_commit_wait_ms"]),
            ("rw (read=0ms)", ex["rw0"]["mean_commit_wait_ms"]),
        ],
        "ms",
        max_val=95.0,
        color=["#dc2626", "#2563eb", "#64748b", "#0891b2"],
    )

    return f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8"/>
<title>گزارش پروژه ۳ سیستم عامل — MiniJudge</title>
<style>
  @page {{
    size: A4;
    margin: 16mm 15mm 16mm 15mm;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Noto Sans Arabic", "Noto Naskh Arabic", sans-serif;
    font-size: 10.2pt;
    line-height: 1.72;
    color: #1e293b;
    margin: 0;
    padding: 0;
    direction: rtl;
  }}
  .cover {{
    border: 1.5px solid #1e3a8a;
    border-radius: 10px;
    padding: 20px 24px;
    background: linear-gradient(135deg, #eff6ff 0%, #ffffff 100%);
    margin-bottom: 18px;
  }}
  .cover h1 {{
    margin: 0 0 6px 0;
    font-size: 18pt;
    color: #1e3a8a;
    border: none;
    padding: 0;
  }}
  .cover .sub {{
    font-size: 11.5pt;
    color: #334155;
    margin-bottom: 10px;
  }}
  .cover .meta {{
    font-size: 9.6pt;
    color: #475569;
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
  }}
  h2 {{
    font-size: 13pt;
    color: #1e3a8a;
    border-bottom: 2px solid #bfdbfe;
    padding-bottom: 4px;
    margin: 18px 0 10px 0;
    page-break-after: avoid;
  }}
  h3 {{
    font-size: 11pt;
    color: #0f172a;
    margin: 12px 0 6px 0;
    page-break-after: avoid;
  }}
  p {{ margin: 0 0 8px 0; text-align: justify; }}
  ul, ol {{ margin: 4px 0 10px 0; padding-right: 20px; }}
  li {{ margin-bottom: 4px; }}
  code {{
    font-family: "DejaVu Sans Mono", monospace;
    font-size: 8.8pt;
    background: #f1f5f9;
    color: #0f172a;
    padding: 1px 4px;
    border-radius: 3px;
    direction: ltr;
    unicode-bidi: isolate;
  }}
  pre {{
    font-family: "DejaVu Sans Mono", monospace;
    font-size: 8.5pt;
    background: #0f172a;
    color: #e2e8f0;
    padding: 10px 12px;
    border-radius: 6px;
    direction: ltr;
    text-align: left;
    overflow-x: auto;
    line-height: 1.45;
    margin: 6px 0 10px 0;
    page-break-inside: avoid;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 12px 0;
    font-size: 8.1pt;
    page-break-inside: avoid;
  }}
  th, td {{
    border: 1px solid #cbd5e1;
    padding: 4px 5px;
    text-align: center;
  }}
  th {{
    background: #eff6ff;
    color: #1e3a8a;
    font-weight: 700;
  }}
  tr:nth-child(even) td {{ background: #f8fafc; }}
  td.rtl-text, th.rtl-text {{ text-align: right; }}
  .ltr {{ direction: ltr; unicode-bidi: isolate; font-family: "DejaVu Sans Mono", monospace; font-size: 8.6pt; }}
  .callout {{
    background: #f8fafc;
    border-right: 4px solid #2563eb;
    padding: 8px 12px;
    border-radius: 4px;
    margin: 8px 0 10px 0;
    page-break-inside: avoid;
  }}
  .warn {{
    background: #fef2f2;
    border-right: 4px solid #dc2626;
    padding: 8px 12px;
    border-radius: 4px;
    margin: 8px 0 10px 0;
    page-break-inside: avoid;
  }}
  .chart-box {{
    border: 1px solid #e2e8f0;
    border-radius: 6px;
    padding: 8px;
    margin: 10px 0 12px 0;
    background: #ffffff;
    page-break-inside: avoid;
  }}
  .page-break {{ page-break-before: always; }}
</style>
</head>
<body>

<div class="cover">
  <h1>گزارش پروژه شماره ۳ درس سیستم عامل</h1>
  <div class="sub">همگام‌سازی در سامانه داوری همروند (<code>MiniJudge</code>)</div>
  <div class="meta">
    <span><strong>مدرس:</strong> دکتر کارگهی</span>
    <span><strong>زبان پیاده‌سازی:</strong> C++20 (<code>g++</code>)</span>
    <span><strong>فایل اجرایی:</strong> <code>minijudge</code></span>
  </div>
</div>

<!-- ==================== CHAPTER 1 ==================== -->
<h2>۱. پرسش‌های نظری درباره Test-and-Set (TAS)</h2>

<h3>۱-۱. دو هسته و یک قفل آزاد</h3>
<p>
اگر هر داور ابتدا مقدار قفل را بخواند و در دستوری جداگانه عدد ۱ بنویسد، حتی با اتمیک بودن هر دستور به تنهایی، ترتیب اجرای زیر باعث ورود هم‌زمان هر دو هسته به ناحیه بحرانی می‌شود:
</p>
<ol>
  <li>هسته ۱ دستور <code>load(lock)</code> را اجرا می‌کند و مقدار <code>0</code> می‌بیند.</li>
  <li>هسته ۲ دستور <code>load(lock)</code> را اجرا می‌کند و هنوز مقدار <code>0</code> می‌بیند.</li>
  <li>هسته ۱ دستور <code>store(lock, 1)</code> را اجرا کرده و وارد ناحیه بحرانی می‌شود.</li>
  <li>هسته ۲ نیز به دلیل دیدن <code>0</code> در گام ۲، دستور <code>store(lock, 1)</code> را اجرا کرده و وارد ناحیه بحرانی می‌شود (نقض انحصار متقابل).</li>
</ol>
<p>
<strong>نقش TAS:</strong> دستور <code>TAS</code> خواندن مقدار قبلی و نوشتن مقدار <code>1</code> را در یک عمل تجزیه‌ناپذیر (Read-Modify-Write) ادغام می‌کند. در نتیجه امکان درهم‌تنیدگی میان خواندنِ هسته ۱ و خواندنِ هسته ۲ (گام‌های ۱ و ۲) از بین می‌رود: هر هسته‌ای که اول اجرا شود <code>0</code> می‌گیرد و قفل را به <code>1</code> تبدیل می‌کند، و هسته دوم الزاماً مقدار <code>1</code> دریافت کرده و وارد ناحیه بحرانی نمی‌شود.
</p>

<h3>۱-۲. یک هسته و دو ریسه</h3>
<ul>
  <li><strong>چه باید رخ دهد تا قفل آزاد شود؟</strong> داور دوم روی همان تک‌هسته با انتظار فعال (Spin) تمام کوانتوم زمانی خود را می‌سوزاند تا زمان‌بند با وقفه تایمر (Preemption) او را کنار بگذارد و CPU را دوباره به داور اول (دارنده قفل) بدهد تا ناحیه بحرانی را تمام کرده و <code>lock = 0</code> را ثبت کند.</li>
  <li><strong>اگر زمان‌بند همیشه به داور دومِ آماده اجرا اولویت دهد:</strong> رخداد <strong>وارونگی اولویت / بن‌بست زنده (Priority Inversion / Livelock)</strong> پیش می‌آید. داور دوم همیشه آماده اجراست (در حلقه <code>while</code> می‌چرخد) و هرگز داور اول نوبت CPU نمی‌گیرد؛ بنابراین قفل هیچ‌گاه آزاد نمی‌شود.</li>
  <li><strong>مقایسه با دو هسته مستقل:</strong> روی دو هسته مستقل، داور اول هم‌زمان روی هسته خودش پیشروی می‌کند و پس از پایان ناحیه بحرانی قفل را آزاد می‌کند؛ بنابراین انتظار فعال داور دوم مانع اجرای دارنده قفل نمی‌شود و بن‌بست زنده رخ نمی‌دهد (هرچند انرژی و پهنای باند کش هدر می‌رود).</li>
</ul>

<h3>۱-۳. هشت هسته با حافظه‌های نهان (Cache) جداگانه</h3>
<ul>
  <li><strong>تغییر مالکیت خط کش با TAS مداوم:</strong> چون <code>TAS</code> یک عملیات نوشتن انجام می‌دهد، در پروتکل‌های انسجام کش (مانند MESI) هر اجرای <code>TAS</code> نیازمند وضعیت انحصاری (Modified/Exclusive) روی خط کش است. در نتیجه هفت هسته منتظر پیوسته پیام‌های باطل‌سازی (Invalidate) روی گذرگاه/شبکه بین‌هسته‌ای ارسال می‌کنند و خط کش مدام بین کش‌های خصوصی جهش می‌کند (Cache Line Bouncing)، که حتی دارنده قفل را هنگام آزادسازی کند می‌کند.</li>
  <li><strong>بهینه‌سازی Test-and-Test-and-Set (TTAS):</strong> اگر هسته‌های منتظر ابتدا با <code>load</code> ساده مقدار قفل را بخوانند و تنها پس از دیدن <code>0</code> دستور <code>TAS</code> بزنند، در تمام مدت قفل بودن خط کش در حالت <code>Shared</code> در کش محلی هر هفت هسته باقی می‌ماند و هیچ ترافیک گذرگاهی و باطل‌سازی ایجاد نمی‌شود.</li>
  <li><strong>لحظه آزاد شدن قفل:</strong> هنگامی که دارنده قفل <code>0</code> می‌نویسد، خط کش در تمام هفت هسته منتظر باطل می‌شود. هر هفت هسته با Cache Miss مقدار <code>0</code> را می‌خوانند و هم‌زمان به سمت اجرای <code>TAS</code> هجوم می‌برند (Thundering Herd)؛ در این لحظه یک موج کوتاه رقابت و باطل‌سازی رخ می‌دهد، یک هسته برنده می‌شود و شش هسته دیگر دوباره به حلقه خواندن محلی برمی‌گردند.</li>
</ul>

<h3>۱-۴. یک هسته سریع و یک هسته کم‌مصرف</h3>
<ul>
  <li><strong>هنگام در دست داشتن قفل توسط هسته کم‌مصرف:</strong> هسته سریع در تمام مدتِ چهاربرابریِ کار هسته کم‌مصرف، بی‌وقفه در حلقه انتظار فعال می‌چرخد، توان مصرفی بالا می‌برد و با ایجاد ترافیک انسجام کش، ممکن است کار هسته کم‌مصرف را نیز کندتر کند.</li>
  <li><strong>آیا TAS سقفی برای زمان انتظار تضمین می‌کند؟</strong> خیر؛ <code>TAS</code> خاصیت <strong>انتظار کران‌دار (Bounded Waiting)</strong> ندارد و می‌تواند باعث <strong>گرسنگی (Starvation)</strong> شود.</li>
  <li><strong>ترتیب اجرای ممکن:</strong> (۱) داور سریع قفل را آزاد کرده و بلافاصله دوباره <code>TAS</code> می‌زند؛ چون خط کش همچنان در کش خصوصی هسته سریع در وضعیت Modified است و هسته سریع فرکانس بالاتری دارد، قبل از رسیدن درخواست هسته کم‌مصرف دوباره قفل را می‌گیرد. (۲) داور کم‌مصرف <code>1</code> می‌بیند و منتظر می‌ماند. (۳) با تکرار پیوسته این چرخه، داور کم‌مصرف می‌تواند برای مدت نامحدود محروم بماند.</li>
</ul>

<h3>۱-۵. ترتیب مشاهده تغییرات در حافظه (Memory Ordering)</h3>
<p>
اگر عملیات قفل نیز <code>relaxed</code> باشند، روی معماری‌های با ترتیب حافظه ضعیف (مانند ARM یا RISC-V) <strong>دیدن مقدار ۴۲ تضمین نمی‌شود</strong>. عملیات <code>relaxed</code> فقط اتمیک بودن همان متغیر و ترتیب اصلاح آن را تضمین می‌کند و هیچ رابطه <em>Happens-Before</em> بین نوشتن شمارنده در ریسه اول و خواندن شمارنده در ریسه دوم برقرار نمی‌کند؛ در نتیجه کامپایلر یا پردازنده می‌تواند نوشتن <code>lock = 0</code> را پیش از دیده شدن نوشتن شمارنده (۴۲) در حافظه، یا خواندن شمارنده در ریسه دوم را پیش از خواندن قفل مرتب‌سازی مجدد کند.
</p>
<p>
<strong>نقش <code>release</code> و <code>acquire</code>:</strong> ذخیره آزادسازی قفل با <code>memory_order_release</code> تضمین می‌کند تمام نوشتن‌های پیش از آن (تغییر شمارنده به ۴۲) در حافظه قابل رؤیت شوند و به بعد از آزادسازی منتقل نشوند. موفقیت <code>TAS</code> با <code>memory_order_acquire</code> در داور دوم با آن <code>release</code> جفت (<em>Synchronizes-With</em>) می‌شود و مانع انتقال خواندن‌های ناحیه بحرانی به پیش از گرفتن قفل می‌گردد. بدین ترتیب زنجیره <em>Happens-Before</em> برقرار شده و داور دوم قطعاً مقدار ۴۲ را می‌بیند.
</p>

<!-- ==================== CHAPTER 2 ==================== -->
<h2>۲. معماری پیاده‌سازی و ابزارهای همگام‌سازی</h2>
<p>
پروژه به زبان <code>C++20</code> و به‌صورت پودمانی در پوشه <code>src/</code> پیاده‌سازی شده است و با دستور <code>make</code> فایل اجرایی <code>minijudge</code> تولید می‌شود. هیچ‌یک از ابزارهای ممنوعه (قفل سراسری، صف همروند آماده، <code>std::shared_mutex</code> یا انتظار فعال) به کار نرفته است.
</p>
<table>
  <thead>
    <tr>
      <th>فایل / ماژول</th>
      <th>مسئولیت</th>
      <th>ابزارهای همگام‌سازی استاندارد</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td class="ltr">src/counter.cpp</td>
      <td class="rtl-text">بازسازی خطای شمارنده در سه نسخه <code>Broken</code>، <code>Fixed</code> و <code>FetchAdd</code></td>
      <td class="ltr">std::atomic, std::barrier, std::mutex</td>
    </tr>
    <tr>
      <td class="ltr">src/bounded_queue.hpp</td>
      <td class="rtl-text">صف محدود FIFO تولیدکننده-مصرف‌کننده و انتقال پیام پایان (<code>id=-1</code>)</td>
      <td class="ltr">std::counting_semaphore (×2), std::mutex</td>
    </tr>
    <tr>
      <td class="ltr">src/engine.cpp</td>
      <td class="rtl-text">مدیریت ریسه‌های تولیدکننده، داور، خواننده و حالت <code>slots</code></td>
      <td class="ltr">std::counting_semaphore, std::atomic, std::thread</td>
    </tr>
    <tr>
      <td class="ltr">src/resource_manager.hpp</td>
      <td class="rtl-text">مانیتور تخصیص همه-یا-هیچ چندمنبعی (CPU, MEM, GPU)</td>
      <td class="ltr">std::mutex, std::condition_variable</td>
    </tr>
    <tr>
      <td class="ltr">src/scoreboard.hpp</td>
      <td class="rtl-text">جدول نتایج با دو سیاست <code>global</code> و <code>rw</code> (اولویت نویسنده)</td>
      <td class="ltr">std::mutex, std::condition_variable (×2)</td>
    </tr>
    <tr>
      <td class="ltr">src/event_logger.hpp</td>
      <td class="rtl-text">ثبت ایمن و غیرکاهشی رویدادها در حافظه به ترتیب واقعی تغییر وضعیت</td>
      <td class="ltr">std::mutex (leaf lock), steady_clock</td>
    </tr>
    <tr>
      <td class="ltr">src/cli.cpp, src/csv_io.cpp</td>
      <td class="rtl-text">اعتبارسنجی سخت‌گیرانه گزینه‌ها و CSV ورودی و تولید سه فایل خروجی</td>
      <td class="rtl-text">اجرا پیش و پس از پنجره زمان‌گیری</td>
    </tr>
  </tbody>
</table>
<p>
<strong>نکته مهم طراحی در ثبت رویدادها:</strong> قفل <code>EventLogger</code> یک <em>قفل برگی (Leaf Lock)</em> است که هیچ قفل دیگری نمی‌گیرد. ثبت رویدادهای تغییر وضعیت (مانند <code>enqueue</code>، <code>dequeue</code>، <code>resource_acquire</code>، <code>read_enter</code> و <code>write_enter</code>) درون ناحیه بحرانی همان جزء انجام می‌شود و زمان یکنواخت (<code>steady_clock</code>) داخل قفل لاگر گرفته می‌شود؛ بنابراین ترتیب سطرهای <code>events.csv</code> دقیقاً منطبق بر ترتیب واقعی تغییر وضعیت‌ها و با زمان کاملاً غیرکاهشی است.
</p>

<!-- ==================== CHAPTER 3 ==================== -->
<h2>۳. بخش اول — تحلیل خطای شمارنده مشترک</h2>
<div class="callout">
  <strong>خروجی تکرارپذیر دستور <code>./minijudge counter</code> (در ۱۰ اجرای متوالی):</strong><br/>
  <span class="ltr">Expected=2000 Broken=1000 Fixed=2000 FetchAdd=2000</span>
</div>
<ul>
  <li><strong>چرا با وجود اتمیک بودن خواندن و نوشتن، یک افزایش از دست می‌رود؟</strong> عمل افزایش شامل سه مرحله خواندن، جمع با ۱ و نوشتن (Read-Modify-Write) است. اتمیک بودن <code>load</code> و <code>store</code> به صورت جداگانه جلوی درهم‌تنیدگی بین آن‌ها را نمی‌گیرد. با قرار دادن <code>std::barrier</code> میان خواندن و نوشتن، در هر دور هر دو ریسه مقدار مشترک <code>k</code> را می‌خوانند، هر دو <code>k+1</code> محاسبه می‌کنند و هر دو <code>k+1</code> را می‌نویسند؛ در نتیجه از ۲ افزایش هر دور یکی گم می‌شود و در پایان ۱۰۰۰ دور مقدار دقیقاً <code>1000</code> است.</li>
  <li><strong>تفاوت Race Condition و Data Race در این مثال:</strong> در نسخه <code>Broken</code>، چون متغیر از نوع <code>std::atomic&lt;int&gt;</code> است و دسترسی‌ها اتمیک هستند، در سطح استاندارد C++ هیچ <strong>Data Race</strong> (دسترسی هم‌زمان غیراتمیک به یک محل حافظه که حداقل یکی نوشتن باشد) وجود ندارد و رفتار برنامه تعریف‌نشده (UB) نیست (تأییدشده با ThreadSanitizer بدون هیچ هشدار). با این حال برنامه دارای <strong>Race Condition</strong> منطقی (خطای هم‌زمان‌سازی در سطح الگوریتم) است، زیرا درستی خروجی به ترتیب زمان‌بندی ریسه‌ها وابسته شده و گم‌شدن به‌روزرسانی رخ می‌دهد.</li>
  <li><strong>مقایسه سه نسخه و مرز ناحیه بحرانی <code>Fixed</code>:</strong> نسخه <code>Broken</code> به دلیل شکافتن Read-Modify-Write همیشه <code>1000</code> می‌دهد. نسخه <code>Fixed</code> با استفاده از <code>std::mutex</code> و <code>std::lock_guard</code> انحصار متقابل ایجاد می‌کند و همیشه <code>2000</code> می‌دهد؛ ناحیه بحرانی آن دقیقاً از لحظه قفل‌شدن <code>mtx</code> (سازنده <code>lock_guard</code> پیش از <code>++counter</code>) آغاز می‌شود و در لحظه آزادسازی <code>mtx</code> (مخرب <code>lock_guard</code> بلافاصله پس از <code>++counter</code>) پایان می‌یابد. نسخه <code>FetchAdd</code> کل Read-Modify-Write را با یک دستور سخت‌افزاری اتمیک <code>fetch_add(1)</code> بدون قفل انجام می‌دهد و به نتیجه <code>2000</code> با سربار کمتر می‌رسد.</li>
  <li><strong>اگر دو ریسه پیش از رسیدن به سد دوطرفه مجبور به گرفتن یک قفل مشترک باشند:</strong> بن‌بست قطعی رخ می‌دهد. ترتیب اجرا: (۱) ریسه ۱ قفل <code>m</code> را می‌گیرد و به <code>barrier.arrive_and_wait()</code> می‌رسد و برای رسیدن ریسه ۲ متوقف می‌شود در حالی که همچنان قفل <code>m</code> را در دست دارد. (۲) ریسه ۲ برای ورود و رسیدن به سد تلاش می‌کند قفل <code>m</code> را بگیرد و روی <code>lock(m)</code> متوقف می‌شود. (۳) ریسه ۱ منتظر رسیدن ریسه ۲ به سد است و ریسه ۲ منتظر آزاد شدن <code>m</code> توسط ریسه ۱ است (انتظار دوری و بن‌بست).</li>
</ul>

<!-- ==================== CHAPTER 4 ==================== -->
<h2>۴. پرسش‌های تحلیلی بخش‌های دوم تا پنجم</h2>

<h3>۴-۱. صف محدود (بخش دوم)</h3>
<ul>
  <li><strong>چرا یک Mutex به تنهایی برای انتظار بدون انتظار فعال کافی نیست؟</strong> قفل Mutex فقط انحصار متقابل (Mutual Exclusion) فراهم می‌کند و مکانیزمی برای خواباندن ریسه تا برقراری یک شرط (مثل خالی شدن یک خانه یا رسیدن کار جدید) ندارد. اگر تولیدکننده ببیند صف پر است و قفل را باز کند و در حلقه‌ای دوباره قفل را بگیرد و اندازه صف را چک کند، دچار <strong>انتظار فعال (Busy-Waiting)</strong> و هدررفت CPU می‌شود. استفاده از سمافورهای <code>empty_slots</code> و <code>full_slots</code> (یا متغیر شرطی) ریسه را در هسته سیستم‌عامل به خواب می‌برد تا تغییر وضعیت رخ دهد.</li>
  <li><strong>مثال تفاوت ترتیب پایان داوری با ترتیب خروج FIFO از صف:</strong> فرض کنید ارسال ۱ با <code>duration_ms=70</code> (سنگین) در لحظه <code>t=1ms</code> توسط داور ۰ از صف خارج می‌شود، و بلافاصله ارسال ۲ با <code>duration_ms=20</code> (سبک) در لحظه <code>t=2ms</code> توسط داور ۱ از صف خارج می‌شود. اگر منابع هر دو موجود باشد، داور ۱ در <code>t≈22ms</code> داوری ارسال ۲ را تمام و ثبت می‌کند، در حالی که داور ۰ در <code>t≈71ms</code> به پایان می‌رسد. پس ترتیب خروج از صف <code>[1, 2]</code> ولی ترتیب پایان داوری <code>[2, 1]</code> است.</li>
</ul>

<h3>۴-۲. محدود کردن داوری‌های هم‌زمان با جایگاه‌ها (بخش سوم)</h3>
<p>
در حالت <code>slots</code>، سمافور شمارشی با مقدار اولیه <code>S</code> (مثلاً ۳) حداکثر تعداد داوری هم‌زمان را محدود می‌کند. اگر تعداد داورها <code>W &gt; S</code> باشد، در هر لحظه حداکثر <code>S</code> داور می‌توانند هم‌زمان در مرحله اجرا (<code>run_start</code> تا <code>run_end</code>) باشند و <code>W - S</code> داور باقی‌مانده پشت سمافور <code>slot_sem</code> به خواب می‌روند. از این رو افزودن داور بیش از تعداد جایگاه‌ها نه تنها هم‌زمانی را بالا نمی‌برد، بلکه صرفاً طول صف انتظار روی سمافور و سربار تعویض زمینه را افزایش می‌دهد.
</p>

<h3>۴-۳. مدیریت چندمنبعی و بن‌بست در تخصیص تک‌به‌تک (بخش چهارم)</h3>
<ul>
  <li><strong>سناریوی تخصیص تک‌به‌تک (۱ CPU و ۱ GPU):</strong> داور ۱ ابتدا <code>CPU</code> را می‌گیرد و برای گرفتن <code>GPU</code> منتظر داور ۲ می‌ماند؛ هم‌زمان داور ۲ ابتدا <code>GPU</code> را گرفته و برای گرفتن <code>CPU</code> منتظر داور ۱ می‌ماند.</li>
  <li><strong>شرایط چهارگانه کافمن (Coffman):</strong> هر چهار شرط برقرارند: (۱) <em>انحصار متقابل</em> (هر واحد CPU/GPU در هر لحظه فقط متعلق به یک داور است)، (۲) <em>نگه‌داشتن و انتظار (Hold and Wait)</em> (هر داور یک منبع را نگه داشته و منتظر دیگری است)، (۳) <em>عدم پس‌گیری (No Preemption)</em> (منابع تا پایان داوری گرفته نمی‌شوند)، و (۴) <em>انتظار دوری (Circular Wait)</em> (داور ۱ منتظر داور ۲ و داور ۲ منتظر داور ۱).</li>
  <li><strong>کدام شرط با تخصیص «همه یا هیچ» حذف می‌شود؟</strong> شرط <strong>نگه‌داشتن و انتظار (Hold and Wait)</strong>؛ زیرا داور تا زمانی که تمام منابع مورد نیازش یکجا آزاد نباشند هیچ منبعی را تصاحب نمی‌کند.</li>
  <li><strong>آیا این سیاست برای جلوگیری از هر نوع بن‌بست در کل برنامه کافی است؟</strong> خیر. این سیاست فقط بن‌بست در تخصیص منابع داخل <code>ResourceManager</code> را حذف می‌کند و جلوی بن‌بست‌های ناشی از ترتیب نادرست قفل‌گذاری در سایر بخش‌ها (مانند قفل‌کردن Mutex پیش از سمافور در قطعه معیوب الف، گرفتن دو Mutex با ترتیب متضاد، یا ارسال نکردن پیام پایان برای خروج داورها) را نمی‌گیرد.</li>
</ul>

<h3>۴-۴. جدول نتایج و گرسنگی در سیاست‌های خواننده-نویسنده (بخش پنجم)</h3>
<ul>
  <li><strong>گرسنگی خواننده در سیاست اولویت نویسنده:</strong> فرض کنید خواننده R1 درخواست خواندن می‌دهد ولی نویسنده W1 مشغول نوشتن است. پیش از پایان W1، نویسنده W2 وارد صف انتظار می‌شود (<code>waiting_writers=1</code>). پس از پایان W1، نوبت به W2 می‌رسد و پیش از پایان W2 نویسنده W3 می‌رسد؛ چون شرط ورود خواننده <code>!writing &amp;&amp; waiting_writers == 0</code> است، با ورود پیوسته نویسندگان، R1 می‌تواند برای همیشه پشت صف نویسندگان منتظر بماند.</li>
  <li><strong>گرسنگی نویسنده در سیاست اولویت خواننده:</strong> خواننده R1 وارد جدول می‌شود و نویسنده W1 می‌رسد و منتظر می‌ماند تا <code>active_readers == 0</code> شود. پیش از خروج R1، خواننده R2 به صورت هم‌زمان وارد می‌شود (<code>active_readers=2</code>). R1 خارج می‌شود ولی R3 پیش از خروج R2 وارد می‌شود. به این ترتیب تعداد خوانندگان فعال هرگز صفر نمی‌شود و W1 دچار گرسنگی می‌شود.</li>
  <li><strong>آیا نویسندگان در پیاده‌سازی ما حتماً به ترتیب ورود نوبت می‌گیرند؟</strong> خیر. در پیاده‌سازی ما با <code>std::condition_variable::notify_one()</code>، نه صف انتظار <code>condition_variable</code> در استاندارد C++ و سیستم‌عامل الزاماً FIFO تضمین‌شده است، و نه پس از آزادشدن <code>rw_mtx</code> و بیدار شدن یک نویسنده، تضمینی وجود دارد که نویسنده تازه‌واردی که هم‌زمان برای <code>rw_mtx</code> رقابت می‌کند پیش از او قفل را نگیرد (Barging). با این حال ایمنی (Safety) و اولویت نویسنده نسبت به خواننده کاملاً حفظ می‌شود.</li>
</ul>

<!-- ==================== CHAPTER 5 ==================== -->
<h2 class="page-break">۵. تحلیل سه قطعه کد معیوب</h2>

<h3>قطعه معیوب الف — تولیدکننده در صف پر (قفل پیش از سمافور)</h3>
<pre>lock(queue_mutex)
wait(empty_slots)
queue.push(job)
unlock(queue_mutex)
signal(full_slots)</pre>
<div class="warn">
  <strong>علت خطا:</strong> گرفتن <code>queue_mutex</code> پیش از انتظار روی سمافور <code>empty_slots</code> موجب <strong>بن‌بست (Deadlock)</strong> می‌شود.<br/>
  <strong>ترتیب اجرا:</strong> (۱) صف پر است، پس مقدار <code>empty_slots == 0</code> است. (۲) تولیدکننده <code>queue_mutex</code> را می‌گیرد و روی <code>wait(empty_slots)</code> به خواب می‌رود در حالی که <code>queue_mutex</code> را آزاد نکرده است. (۳) داور برای برداشتن یک ارسال و آزاد کردن یک خانه، ابتدا <code>wait(full_slots)</code> را رد می‌کند و سپس روی <code>lock(queue_mutex)</code> متوقف می‌شود. (۴) تولیدکننده منتظر <code>signal(empty_slots)</code> از سوی داور است و داور منتظر <code>unlock(queue_mutex)</code> از سوی تولیدکننده.<br/>
  <strong>اصلاح:</strong> جابه‌جایی ترتیب دو خط اول — ابتدا <code>wait(empty_slots)</code> بیرون از قفل اجرا شود و سپس <code>lock(queue_mutex)</code> گرفته شود (همان‌گونه که در <code>src/bounded_queue.hpp</code> پیاده‌سازی شده است).
</div>

<h3>قطعه معیوب ب — برگشت از انتظار با <code>if</code> به‌جای <code>while</code></h3>
<pre>lock(m)
if (!fits(need, available))
    condition.wait(m) // releases m while waiting
available -= need
unlock(m)</pre>
<div class="warn">
  <strong>چرا <code>wait</code> باید هنگام انتظار قفل <code>m</code> را آزاد کند؟</strong> اگر قفل آزاد نشود، هیچ داور دیگری نمی‌تواند برای آزاد کردن منابع (<code>available += returned</code>) وارد مانیتور شود و بن‌بست رخ می‌دهد.<br/>
  <strong>ترتیب اجرای خطای Stolen Wakeup:</strong> فرض کنید منابع آزاد <code>(2,6,0)</code> است و داور ۱ نیازمند <code>(2,6,1)</code> در <code>wait</code> خوابیده است. (۱) داور ۰ پس از پایان کار <code>(2,6,1)</code> آزاد می‌کند و <code>notify</code> می‌زند (موجودی: <code>(4,12,1)</code>). (۲) داور ۱ بیدار می‌شود ولی پیش از آنکه قفل <code>m</code> را دوباره بگیرد، داور ۲ (تازه‌وارد) قفل <code>m</code> را می‌گیرد، <code>(2,6,1)</code> را برمی‌دارد و خارج می‌شود (موجودی: <code>(2,6,0)</code>). (۳) اکنون داور ۱ قفل <code>m</code> را می‌گیرد و چون از <code>if</code> استفاده شده، بدون بررسی مجدد شرط، <code>available -= need</code> را اجرا می‌کند و موجودی GPU به <strong><code>-1</code></strong> می‌رسد (نقض ایمنی و تخصیص بیش از ظرفیت).<br/>
  <strong>بیدار شدن بی‌دلیل (Spurious Wakeup):</strong> سیستم‌عامل می‌تواند ریسه را بدون <code>notify</code> بیدار کند؛ با <code>if</code> ریسه بدون کافی بودن منابع از شرط عبور کرده و منابع را منفی می‌کند.<br/>
  <strong>اصلاح:</strong> شرط باید همیشه پس از هر بازگشت از <code>wait</code> و با حلقه <code>while (!fits(need, available)) condition.wait(m);</code> (یا معادل C++20 آن <code>cv.wait(lk, [&amp;]{{ return fits(...); }})</code>) بررسی شود.
</div>

<h3>قطعه معیوب ج — بیدار کردن تنها یک داور با <code>notify_one()</code></h3>
<pre>lock(m)
available += returned_resources
unlock(m)
condition.notify_one()</pre>
<div class="warn">
  <strong>علت خطا و مثال عددی:</strong> فرض کنید ظرفیت کل <code>(8, 16, 2)</code> و موجودی آزاد فعلی <code>(0, 4, 0)</code> است. دو داور منتظرند: داور A نیازمند <code>(2, 6, 1)</code> (سنگین) و داور B نیازمند <code>(1, 2, 0)</code> (سبک). اکنون داور C منابع <code>(1, 2, 0)</code> را آزاد می‌کند (موجودی جدید: <code>(1, 6, 0)</code>) و <code>notify_one()</code> صدا می‌زند. اگر سیستم‌عامل داور A را بیدار کند، داور A می‌بیند هنوز GPU آزاد نیست (<code>0 &lt; 1</code>) پس دوباره به خواب می‌رود و <code>notify</code> جدیدی صادر نمی‌شود. داور B که نیازش <code>(1, 2, 0)</code> کاملاً قابل تأمین بود همچنان در خواب می‌ماند. اگر تا مدتی طولانی (یا هرگز) منبع دیگری آزاد نشود، <strong>پیشرفت (Liveness) نقض شده</strong> و هر دو داور با وجود منابع کافی برای داور B در انتظار می‌مانند.<br/>
  <strong>اصلاح:</strong> استفاده از <code>condition.notify_all()</code> هنگام آزادسازی منابع تا تمام داورهای منتظر شرط خود را دوباره بسنجند و هر کدام که نیازش قابل تأمین است پیشروی کند.<br/>
  <strong>آیا تخصیص «همه یا هیچ» جلوی گرسنگی درخواست بزرگ را می‌گیرد؟</strong> خیر! حتی با <code>notify_all()</code> و تخصیص همه-یا-هیچ، اگر پیوسته درخواست‌های کوچک برسند و منابع آزاد را بلافاصله تصاحب کنند، یک درخواست بزرگ ممکن است هیچ‌گاه همه منابعش را هم‌زمان آزاد نبیند و دچار گرسنگی شود (البته در سامانه ما به دلیل محدود بودن ورودی، در نهایت همه درخواست‌های کوچک تمام می‌شوند و درخواست بزرگ اجرا می‌شود).
</div>

<!-- ==================== CHAPTER 6 ==================== -->
<h2>۶. استدلال درستی برنامه: ایمنی (Safety) و پیشرفت (Liveness)</h2>

<h3>۶-۱. شرط‌های همیشگی ایمنی (Safety Invariants)</h3>
<table>
  <thead>
    <tr>
      <th>جزء</th>
      <th>شرط همیشگی (Invariant)</th>
      <th>چگونگی حفظ توسط عملیات</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>صف محدود</strong><br/><code>BoundedQueue</code></td>
      <td class="ltr">0 &lt;= size &lt;= capacity<br/>FIFO order preserved</td>
      <td class="rtl-text"><code>push</code> تنها پس از <code>empty_slots.acquire()</code> (که تضمین می‌کند <code>size &lt; capacity</code>) زیر قفل <code>mtx_</code> یک عنصر می‌افزاید و سپس <code>full_slots.release()</code> می‌کند. <code>pop</code> تنها پس از <code>full_slots.acquire()</code> (تضمین <code>size &gt; 0</code>) زیر <code>mtx_</code> از سر صف برمی‌دارد و <code>empty_slots.release()</code> می‌کند.</td>
    </tr>
    <tr>
      <td><strong>مدیر منابع</strong><br/><code>ResourceManager</code></td>
      <td class="ltr">0 &lt;= used[i] &lt;= cap[i]<br/>avail[i] + used[i] == cap[i]</td>
      <td class="rtl-text"><code>acquire</code> زیر <code>mtx_</code> در حلقه <code>cv_.wait(lk, fits)</code> فقط زمانی <code>used += need</code> انجام می‌دهد که برای هر سه منبع <code>cap - used &gt;= need</code> باشد. <code>release</code> دقیقاً همان <code>need</code> تخصیص‌داده‌شده را کم می‌کند؛ پس <code>used</code> هرگز منفی یا بیش از <code>cap</code> نمی‌شود و در پایان صفر است.</td>
    </tr>
    <tr>
      <td><strong>جایگاه‌ها</strong><br/><code>slots mode</code></td>
      <td class="ltr">0 &lt;= active &lt;= slots</td>
      <td class="rtl-text">سمافور شمارشی با مقدار اولیه <code>slots</code> اجازه بیش از <code>slots</code> داور هم‌زمان را نمی‌دهد؛ کاهش <code>active</code> پیش از <code>sem.release()</code> و افزایش آن پس از <code>sem.acquire()</code> انجام می‌شود.</td>
    </tr>
    <tr>
      <td><strong>قفل RW جدول</strong><br/><code>Scoreboard</code></td>
      <td class="ltr">writing in {{0,1}}<br/>writing==1 =&gt; readers==0<br/>waiting&gt;0 =&gt; no new read_enter</td>
      <td class="rtl-text">نویسنده فقط وقتی <code>!writing &amp;&amp; readers == 0</code> وارد می‌شود و <code>writing = true</code> می‌گذارد. خواننده فقط وقتی <code>!writing &amp;&amp; waiting_writers == 0</code> وارد می‌شود. بنابراین هیچ هم‌پوشانی نویسنده با خواننده یا نویسنده دیگر ممکن نیست.</td>
    </tr>
    <tr>
      <td><strong>جدول نتایج</strong><br/><code>Scoreboard</code></td>
      <td class="ltr">completed == |results|<br/>accepted == sum(r.accepted)</td>
      <td class="rtl-text">افزودن سطر به <code>results</code> و افزایش <code>completed</code> و <code>accepted</code> فقط درون ناحیه انحصاری نوشتن انجام می‌شود. خوانندگان تنها زمانی به جدول دسترسی دارند که <code>writing == 0</code> باشد؛ بنابراین هرگز وضعیت میانی دیده نمی‌شود و <code>bad_reads == 0</code> تضمین است.</td>
    </tr>
  </tbody>
</table>

<h3>۶-۲. استدلال پیشرفت (Liveness) و خاتمه</h3>
<ul>
  <li><strong>فرض‌های لازم:</strong> (۱) فایل ورودی متناهی است، (۲) مدت هر داوری (<code>duration_ms</code>) و مدت خواندن (<code>read_ms</code>) متناهی است، و (۳) زمان‌بند سیستم‌عامل منصف است (هر ریسه آماده در نهایت زمان CPU می‌گیرد).</li>
  <li><strong>پیشرفت در صف:</strong> هر تولیدکننده منتظر روی <code>empty_slots</code> با <code>pop</code> یک داور بیدار می‌شود و هر داور منتظر روی <code>full_slots</code> با <code>push</code> تولیدکننده (یا پیام پایان <code>-1</code> توسط ریسه اصلی) بیدار می‌شود. پس از اتمام تمام تولیدکننده‌ها (<code>join</code>)، دقیقاً به تعداد <code>workers</code> پیام پایان در صف قرار می‌گیرد تا همه داورها خارج شوند. هیچ ارسالی گم نمی‌شود چون هر ارسال معتبر دقیقاً یک بار یا <code>reject</code> یا یک بار <code>enqueue</code> و یک بار <code>dequeue</code> می‌شود.</li>
  <li><strong>پیشرفت در مدیر منابع و جایگاه‌ها:</strong> هر ارسالی که به صف رسیده قبلاً شرط <code>need &lt;= cap</code> را گذرانده است. چون زمان هر داوری متناهی است، داورهای در حال اجرا منابعشان را آزاد کرده و <code>notify_all()</code> (یا <code>slot_sem.release()</code>) صدا می‌زنند؛ لذا حداقل یک ارسال منتظر (و در بدترین حالت با خالی شدن کامل سیستم، هر ارسال قابل‌اجرا) حتماً می‌تواند منابعش را یکجا بگیرد و اجرا شود.</li>
  <li><strong>پیشرفت در جدول نتایج و توقف خواننده‌ها:</strong> خوانندگان فعال پس از <code>read_ms</code> خارج می‌شوند و آخرین خواننده با <code>can_write_cv.notify_one()</code> نویسنده منتظر را بیدار می‌کند. نویسنده پس از ثبت نتیجه، در صورت وجود نویسنده منتظر دیگر یکی را بیدار می‌کند و در غیر این صورت با <code>can_read_cv.notify_all()</code> همه خوانندگان منتظر را بیدار می‌کند. پس از <code>join</code> همه داورها، هیچ نویسنده‌ای باقی نمانده، پرچم <code>stop_readers</code> فعال می‌شود و تمام خواننده‌ها بدون گیر کردن خاتمه می‌یابند (حتی در <code>empty.csv</code>).</li>
  <li><strong>حدود اثبات تجربی:</strong> گذراندن ده‌ها اجرای موفق و حتی ThreadSanitizer درستی برنامه را به تنهایی برای تمام زمان‌بندی‌های ممکن یا نبود گرسنگی اثبات نمی‌کند؛ اثبات واقعی متکی بر شرط‌های ایمنی و استدلال ساختاری بالاست و آزمون‌ها آن را تأیید عملی می‌کنند.</li>
</ul>

<!-- ==================== CHAPTER 7 ==================== -->
<h2 class="page-break">۷. آزمایش‌ها، پیش‌بینی‌ها، نتایج و تحلیل عملکرد</h2>
<p>
هر پیکربندی <strong>۳ بار</strong> در پوشه‌های مجزا زیر <code>runs/</code> اجرا شده، تمامی ناوردهای آن با <code>scripts/verify.py</code> بررسی شده و <strong>میانه (Median)</strong> معیارها گزارش شده است.
</p>

<h3>۷-۱. گروه الف — صف یک‌خانه‌ای و مقیاس‌پذیری تعداد داورها</h3>
<div class="callout">
  <strong>پیش‌بینی پیش از اجرا:</strong>
  (۱) در <code>burst.csv</code> با <code>--queue 1</code>، اندازه صف هیچ‌گاه از ۱ فراتر نمی‌رود (حتی برای پیام‌های پایان) و همه ۲۰۰ ارسال بدون بن‌بست پردازش می‌شوند.
  (۲) در <code>light.csv</code> (۸۰ ارسال با زمان ثابت ۲۰ میلی‌ثانیه و ۳ جایگاه بدون خواننده)، سقف نظری نرخ تکمیل برابر است با:
  برای ۱ داور <code>1 × 1000 / 20 = 50 sub/s</code> (زمان حدود <code>1600 ms</code> و انتظار جایگاه صفر)،
  برای ۴ داور <code>3 × 1000 / 20 = 150 sub/s</code> (زمان حدود <code>⌈80/3⌉ × 20 = 540 ms</code> و انتظار جایگاه حدود <code>(4-3)/3 × 20 ≈ 6.7 ms</code>)،
  و برای ۸ داور همچنان <code>150 sub/s</code> (زمان حدود <code>540 ms</code> ولی انتظار جایگاه به حدود <code>(8-3)/3 × 20 ≈ 33 ms</code> افزایش می‌یابد).
</div>

<table>
  <thead>
    <tr>
      <th>پیکربندی</th>
      <th>ورودی</th>
      <th>تکمیل</th>
      <th>سقف صف</th>
      <th>سقف جایگاه</th>
      <th><code>elapsed</code><br/>(ms)</th>
      <th>نرخ تکمیل<br/>(<code>sub/s</code>)</th>
      <th>میانگین صف<br/>(ms)</th>
      <th>میانگین جایگاه<br/>(ms)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td class="ltr">q1 (w=8, q=1)</td>
      <td class="ltr">burst.csv</td>
      <td>{int(ex["q1"]["completed"])}</td>
      <td>{int(ex["q1"]["max_queue_size"])}</td>
      <td>{int(ex["q1"]["max_active_slots"])}</td>
      <td class="ltr">{fmt(ex["q1"]["elapsed_ms"])}</td>
      <td class="ltr">{fmt(ex["q1"]["throughput"])}</td>
      <td class="ltr">{fmt(ex["q1"]["mean_queue_ms"])}</td>
      <td class="ltr">{fmt(ex["q1"]["mean_resource_ms"])}</td>
    </tr>
    <tr>
      <td class="ltr">w1 (workers=1)</td>
      <td class="ltr">light.csv</td>
      <td>{int(ex["w1"]["completed"])}</td>
      <td>{int(ex["w1"]["max_queue_size"])}</td>
      <td>{int(ex["w1"]["max_active_slots"])}</td>
      <td class="ltr">{fmt(ex["w1"]["elapsed_ms"])}</td>
      <td class="ltr">{fmt(ex["w1"]["throughput"])}</td>
      <td class="ltr">{fmt(ex["w1"]["mean_queue_ms"])}</td>
      <td class="ltr">{fmt(ex["w1"]["mean_resource_ms"])}</td>
    </tr>
    <tr>
      <td class="ltr">w4 (workers=4)</td>
      <td class="ltr">light.csv</td>
      <td>{int(ex["w4"]["completed"])}</td>
      <td>{int(ex["w4"]["max_queue_size"])}</td>
      <td>{int(ex["w4"]["max_active_slots"])}</td>
      <td class="ltr">{fmt(ex["w4"]["elapsed_ms"])}</td>
      <td class="ltr">{fmt(ex["w4"]["throughput"])}</td>
      <td class="ltr">{fmt(ex["w4"]["mean_queue_ms"])}</td>
      <td class="ltr">{fmt(ex["w4"]["mean_resource_ms"])}</td>
    </tr>
    <tr>
      <td class="ltr">w8 (workers=8)</td>
      <td class="ltr">light.csv</td>
      <td>{int(ex["w8"]["completed"])}</td>
      <td>{int(ex["w8"]["max_queue_size"])}</td>
      <td>{int(ex["w8"]["max_active_slots"])}</td>
      <td class="ltr">{fmt(ex["w8"]["elapsed_ms"])}</td>
      <td class="ltr">{fmt(ex["w8"]["throughput"])}</td>
      <td class="ltr">{fmt(ex["w8"]["mean_queue_ms"])}</td>
      <td class="ltr">{fmt(ex["w8"]["mean_resource_ms"])}</td>
    </tr>
  </tbody>
</table>
{chart_a}
<p>
<strong>تفسیر و مقایسه با پیش‌بینی:</strong> نتایج تقریباً دقیقاً با پیش‌بینی هم‌خوان است. اختلاف جزئی با سقف نظری (۱۴۷٫۵ در برابر ۱۵۰ و زمان ۵۴۲٫۳ در برابر ۵۴۰ میلی‌ثانیه) ناشی از دقت تایمر <code>sleep_for</code> هسته لینوکس (حدود <code>0.06 ms</code> بیش‌خوابی در هر ارسال)، سربار همگام‌سازی و ثبت رویدادهاست. <strong>نقطه اشباع دقیقاً در <code>workers = slots = 3</code> است</strong>: رفتن از ۴ به ۸ داور هیچ افزایشی در نرخ تکمیل ایجاد نمی‌کند (۱۴۷٫۵۳ به ۱۴۷٫۴۸)، اما چون ۸ داور کارها را سریع‌تر از صف بیرون می‌کشند و ۵ داور اضافی پشت سمافور ۳جایگاهی صف می‌بندند، میانگین انتظار جایگاه (<code>mean_resource_ms</code>) تقریباً ۵ برابر شده و از <code>6.530 ms</code> به <code>31.868 ms</code> جهش می‌کند. در <code>q1</code> نیز سقف صف دقیقاً <code>1</code> ماند و همه ۲۰۰ ارسال و ۸ پیام پایان به‌سلامت خاتمه یافتند.
</p>

<h3>۷-۲. گروه ب — تشخیص منبع گلوگاه و اثر تنوع نیاز منابع</h3>
<div class="callout">
  <strong>پیش‌بینی پیش از اجرا:</strong>
  در <code>gpu_busy.csv</code> هر ۳۶ ارسال نیازمند <code>(2, 4, 1)</code> با مدت <code>35 ms</code> هستند. با <code>gpu=1</code> در هر لحظه فقط ۱ ارسال اجرا می‌شود (زمان حدود <code>36 × 35 = 1260 ms</code>، نرخ حدود <code>28.6 sub/s</code>). با دو برابر شدن GPU به <code>2</code>، هم‌زمانی دو برابر شده (زمان حدود <code>630 ms</code>، نرخ حدود <code>57 sub/s</code>) و انتظار منابع به شدت افت می‌کند؛ اما با <code>gpu=1, cpu=16</code> هیچ بهبودی رخ نمی‌دهد چون گلوگاه GPU است. در <code>mixed.csv</code> نیز ارسال‌های سنگین <code>(2,6,1)</code> به دلیل نیاز هم‌زمان به ۶ واحد MEM و ۱ GPU انتظار منابع بسیار بیشتری نسبت به ارسال‌های سبک <code>(1,2,0)</code> خواهند داشت.
</div>

<table>
  <thead>
    <tr>
      <th>پیکربندی</th>
      <th>ورودی</th>
      <th>تکمیل</th>
      <th><code>elapsed</code><br/>(ms)</th>
      <th>نرخ تکمیل<br/>(<code>sub/s</code>)</th>
      <th>میانگین صف<br/>(ms)</th>
      <th>میانگین منبع<br/>(ms)</th>
      <th>انتظار ثبت<br/>(ms)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td class="ltr">gpu1 (gpu=1, cpu=8)</td>
      <td class="ltr">gpu_busy.csv</td>
      <td>{int(ex["gpu1"]["completed"])}</td>
      <td class="ltr">{fmt(ex["gpu1"]["elapsed_ms"])}</td>
      <td class="ltr">{fmt(ex["gpu1"]["throughput"])}</td>
      <td class="ltr">{fmt(ex["gpu1"]["mean_queue_ms"])}</td>
      <td class="ltr">{fmt(ex["gpu1"]["mean_resource_ms"])}</td>
      <td class="ltr">{fmt(ex["gpu1"]["mean_commit_wait_ms"])}</td>
    </tr>
    <tr>
      <td class="ltr">gpu2 (gpu=2, cpu=8)</td>
      <td class="ltr">gpu_busy.csv</td>
      <td>{int(ex["gpu2"]["completed"])}</td>
      <td class="ltr">{fmt(ex["gpu2"]["elapsed_ms"])}</td>
      <td class="ltr">{fmt(ex["gpu2"]["throughput"])}</td>
      <td class="ltr">{fmt(ex["gpu2"]["mean_queue_ms"])}</td>
      <td class="ltr">{fmt(ex["gpu2"]["mean_resource_ms"])}</td>
      <td class="ltr">{fmt(ex["gpu2"]["mean_commit_wait_ms"])}</td>
    </tr>
    <tr>
      <td class="ltr">cpu16 (gpu=1, cpu=16)</td>
      <td class="ltr">gpu_busy.csv</td>
      <td>{int(ex["cpu16"]["completed"])}</td>
      <td class="ltr">{fmt(ex["cpu16"]["elapsed_ms"])}</td>
      <td class="ltr">{fmt(ex["cpu16"]["throughput"])}</td>
      <td class="ltr">{fmt(ex["cpu16"]["mean_queue_ms"])}</td>
      <td class="ltr">{fmt(ex["cpu16"]["mean_resource_ms"])}</td>
      <td class="ltr">{fmt(ex["cpu16"]["mean_commit_wait_ms"])}</td>
    </tr>
    <tr>
      <td class="ltr">mixed (multi, rw)</td>
      <td class="ltr">mixed.csv</td>
      <td>{int(ex["mixed"]["completed"])}</td>
      <td class="ltr">{fmt(ex["mixed"]["elapsed_ms"])}</td>
      <td class="ltr">{fmt(ex["mixed"]["throughput"])}</td>
      <td class="ltr">{fmt(ex["mixed"]["mean_queue_ms"])}</td>
      <td class="ltr">{fmt(ex["mixed"]["mean_resource_ms"])}</td>
      <td class="ltr">{fmt(ex["mixed"]["mean_commit_wait_ms"])}</td>
    </tr>
  </tbody>
</table>
{chart_b}

<table>
  <thead>
    <tr>
      <th>تفکیک نوع ارسال در <code>mixed.csv</code> (میانه ۳ اجرا)</th>
      <th>تعداد ارسال</th>
      <th>نیاز منابع <code>(CPU,MEM,GPU)</code></th>
      <th>میانگین <code>resource_ms</code></th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>سبک (Light)</strong></td>
      <td>۲۰</td>
      <td class="ltr">(1, 2, 0)</td>
      <td class="ltr"><strong>{fmt(ex["mixed"]["mean_resource_ms_light"])} ms</strong></td>
    </tr>
    <tr>
      <td><strong>متوسط (Medium)</strong></td>
      <td>۲۰</td>
      <td class="ltr">(3, 4, 0)</td>
      <td class="ltr">{fmt(ex["mixed"]["mean_resource_ms_medium"])} ms</td>
    </tr>
    <tr>
      <td><strong>سنگین (Heavy)</strong></td>
      <td>۲۰</td>
      <td class="ltr">(2, 6, 1)</td>
      <td class="ltr"><strong>{fmt(ex["mixed"]["mean_resource_ms_heavy"])} ms</strong></td>
    </tr>
  </tbody>
</table>
<p>
<strong>تفسیر:</strong> افزایش GPU از ۱ به ۲ نرخ تکمیل را تقریباً دقیقاً ۲ برابر کرد (<code>28.380</code> به <code>56.576 sub/s</code>) و زمان انتظار منابع را بیش از ۵۸٪ کاهش داد (<code>213.911</code> به <code>89.251 ms</code>). در مقابل، دو برابر کردن CPU با <code>gpu=1</code> تقریباً هیچ اثری نداشت (<code>28.376 sub/s</code> و <code>213.852 ms</code>)، که ثابت می‌کند <strong>گلوگاه مطلق GPU است</strong>. در <code>mixed.csv</code>، میانگین انتظار منابع ارسال‌های سنگین (<code>{fmt(ex["mixed"]["mean_resource_ms_heavy"])} ms</code>) حدود ۲٫۷ برابر ارسال‌های سبک (<code>{fmt(ex["mixed"]["mean_resource_ms_light"])} ms</code>) است؛ زیرا مدیر منابع ترتیب FIFO اجباری ندارد و هنگامی که یک ارسال بدون GPU تمام می‌شود، منابع آزادشده (مثلاً <code>(1,2,0)</code>) برای ارسال سنگینِ منتظر کافی نیستند (چون دو GPU همچنان درگیرند)، اما یک ارسال سبک که دیرتر از صف خارج شده فوراً جا می‌گیرد و جلو می‌افتد.
</p>

<h3>۷-۳. گروه ج — مقایسه قفل سراسری جدول (<code>global</code>) و قفل خواننده-نویسنده (<code>rw</code>)</h3>
<div class="callout">
  <strong>پیش‌بینی پیش از اجرا:</strong>
  با <code>--readers 6 --read-ms 15</code>، در <code>global</code> هر ۶ خواننده پشت یک Mutex صف می‌کشند (حداکثر ۱ خواننده هم‌زمان) و نویسندگان باید ده‌ها میلی‌ثانیه پشت خوانندگان ۱۵ms منتظر بمانند؛ در نتیجه نرخ تکمیل افت می‌کند. در <code>rw</code> با اولویت نویسنده، هر ۶ خواننده می‌توانند هم‌زمان بخوانند و به محض ورود نویسنده، خواننده جدیدی راه داده نمی‌شود؛ بنابراین انتظار نویسنده به حداکثر یک پنجره خواندن (~۸ms) کاهش یافته و نرخ تکمیل به طور محسوس بالاتر خواهد بود. اما در <code>--read-ms 0</code>، به دلیل کوتاه بودن ناچیز خواندن، هم‌پوشانی خوانندگان کم و رقابت روی قفل ناچیز است، بنابراین مزیت <code>rw</code> از بین می‌رود و حتی سربار اضافی آن می‌تواند باعث برابری یا کمی کندی جزئی نسبت به <code>global</code> شود.
</div>

<table>
  <thead>
    <tr>
      <th>پیکربندی</th>
      <th><code>elapsed</code><br/>(ms)</th>
      <th>نرخ تکمیل<br/>(<code>sub/s</code>)</th>
      <th>بیشترین خواننده هم‌زمان</th>
      <th>تعداد خواندن<br/>(<code>reads</code>)</th>
      <th><code>bad_reads</code></th>
      <th>انتظار نویسنده<br/>(ms)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td class="ltr">global15 (read=15ms)</td>
      <td class="ltr">{fmt(ex["global15"]["elapsed_ms"])}</td>
      <td class="ltr">{fmt(ex["global15"]["throughput"])}</td>
      <td><strong>{int(ex["global15"]["max_concurrent_readers"])}</strong></td>
      <td>{int(ex["global15"]["reads"])}</td>
      <td>{int(ex["global15"]["bad_reads"])}</td>
      <td class="ltr"><strong>{fmt(ex["global15"]["mean_commit_wait_ms"])}</strong></td>
    </tr>
    <tr>
      <td class="ltr">rw15 (read=15ms)</td>
      <td class="ltr">{fmt(ex["rw15"]["elapsed_ms"])}</td>
      <td class="ltr">{fmt(ex["rw15"]["throughput"])}</td>
      <td><strong>{int(ex["rw15"]["max_concurrent_readers"])}</strong></td>
      <td>{int(ex["rw15"]["reads"])}</td>
      <td>{int(ex["rw15"]["bad_reads"])}</td>
      <td class="ltr"><strong>{fmt(ex["rw15"]["mean_commit_wait_ms"])}</strong></td>
    </tr>
    <tr>
      <td class="ltr">global0 (read=0ms)</td>
      <td class="ltr">{fmt(ex["global0"]["elapsed_ms"])}</td>
      <td class="ltr">{fmt(ex["global0"]["throughput"])}</td>
      <td><strong>{int(ex["global0"]["max_concurrent_readers"])}</strong></td>
      <td>{int(ex["global0"]["reads"])}</td>
      <td>{int(ex["global0"]["bad_reads"])}</td>
      <td class="ltr">{fmt(ex["global0"]["mean_commit_wait_ms"])}</td>
    </tr>
    <tr>
      <td class="ltr">rw0 (read=0ms)</td>
      <td class="ltr">{fmt(ex["rw0"]["elapsed_ms"])}</td>
      <td class="ltr">{fmt(ex["rw0"]["throughput"])}</td>
      <td><strong>{int(ex["rw0"]["max_concurrent_readers"])}</strong></td>
      <td>{int(ex["rw0"]["reads"])}</td>
      <td>{int(ex["rw0"]["bad_reads"])}</td>
      <td class="ltr">{fmt(ex["rw0"]["mean_commit_wait_ms"])}</td>
    </tr>
  </tbody>
</table>
{chart_c}
<p>
<strong>آیا <code>rw</code> همیشه بهتر است؟</strong> خیر! جدول بالا پاسخ روشنی می‌دهد:
</p>
<ul>
  <li><strong>در خواندن‌های طولانی (<code>read-ms=15</code>):</strong> روش <code>rw</code> برتری قاطع دارد؛ میانگین انتظار نویسنده <strong>۱۰ برابر کمتر</strong> شد (از <code>{fmt(ex["global15"]["mean_commit_wait_ms"])} ms</code> به <code>{fmt(ex["rw15"]["mean_commit_wait_ms"])} ms</code>)، نرخ تکمیل <strong>۲۲٫۳٪ بیشتر</strong> شد (<code>55.22</code> به <code>67.55 sub/s</code>)، هر ۶ خواننده هم‌زمان وارد شدند (در برابر ۱ در <code>global</code>) و تعداد کل خواندن‌ها ۴ برابر افزایش یافت (۳۱۲ در برابر ۷۷)، در حالی که <code>bad_reads = 0</code> حفظ شد. سیاست اولویت نویسنده باعث شد نویسندگان حداکثر منتظر پایان دسته فعلی خوانندگان (به‌طور میانگین حدود نیمی از ۱۵ms) بمانند.</li>
  <li><strong>در خواندن‌های خیلی کوتاه (<code>read-ms=0</code>):</strong> خواندن‌ها میکروثانیه‌ای هستند و هم‌پوشانی محدودی دارند (بیشترین خواننده هم‌زمان در <code>rw0</code> به ۳ افت کرد) و انتظار نویسنده در هر دو روش تقریباً صفر (<code>0.000 ms</code>) است. در این شرایط، سربار اضافی <code>rw</code> (دو بار گرفتن/آزاد کردن <code>rw_mtx</code> در هر دسترسی، مدیریت متغیرهای شرطی و ثبت رویداد <code>write_wait</code>) نسبت به یک <code>std::mutex</code> ساده در <code>global0</code> سودی ندارد و حتی <code>global0</code> کمی سریع‌تر تمام شد (<code>871.65 ms</code> در برابر <code>897.13 ms</code>، در محدوده نویز زمان‌بندی).</li>
</ul>

<!-- ==================== CHAPTER 8 ==================== -->
<h2>۸. آزمون‌های نهایی و راستی‌آزمایی خودکار</h2>
<p>
تمامی حالت‌های آزمون نهایی صفحه ۱۳، اعتبارسنجی ورودی‌های معیوب (CSV و CLI)، چهار ترکیب <code>(slots|multi) × (global|rw)</code> و بررسی نبود Data Race با <code>ThreadSanitizer</code> (<code>-fsanitize=thread</code>) با موفقیت کامل و کد خروج <code>0</code> اجرا شدند:
</p>
<table>
  <thead>
    <tr>
      <th>حالت آزمایش</th>
      <th><code>input</code></th>
      <th><code>rejected</code></th>
      <th><code>completed</code></th>
      <th><code>accepted</code></th>
      <th><code>bad_reads</code></th>
      <th>نتیجه بررسی</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td class="ltr">empty.csv</td>
      <td>{ec["edge_empty"]["input"]}</td>
      <td>{ec["edge_empty"]["rejected"]}</td>
      <td>{ec["edge_empty"]["completed"]}</td>
      <td>{ec["edge_empty"]["accepted"]}</td>
      <td>{ec["edge_empty"]["bad_reads"]}</td>
      <td class="rtl-text">خاتمه تمیز تمام داورها و خواننده‌ها بدون گیر کردن؛ نرخ و میانگین‌ها صفر</td>
    </tr>
    <tr>
      <td class="ltr">invalid.csv</td>
      <td>{ec["edge_invalid"]["input"]}</td>
      <td>{ec["edge_invalid"]["rejected"]}</td>
      <td>{ec["edge_invalid"]["completed"]}</td>
      <td>{ec["edge_invalid"]["accepted"]}</td>
      <td>{ec["edge_invalid"]["bad_reads"]}</td>
      <td class="rtl-text">فقط شناسه‌های ۱، ۲ و ۳ (بیش از ظرفیت) پیش از صف <code>reject</code> شدند؛ شناسه‌های ۴ و ۵ داوری شدند</td>
    </tr>
    <tr>
      <td class="ltr">--queue 1 (burst)</td>
      <td>{int(ex["q1"]["input"])}</td>
      <td>{int(ex["q1"]["rejected"])}</td>
      <td>{int(ex["q1"]["completed"])}</td>
      <td>{int(ex["q1"]["accepted"])}</td>
      <td>{int(ex["q1"]["bad_reads"])}</td>
      <td class="rtl-text">بیشینه اندازه صف حتی برای پیام‌های پایان دقیقاً <code>1</code>؛ هر ۲۰۰ ارسال دقیقاً یک بار ثبت شد</td>
    </tr>
    <tr>
      <td class="ltr">--gpu 0 (mixed)</td>
      <td>{ec["edge_gpu0"]["input"]}</td>
      <td>{ec["edge_gpu0"]["rejected"]}</td>
      <td>{ec["edge_gpu0"]["completed"]}</td>
      <td>{ec["edge_gpu0"]["accepted"]}</td>
      <td>{ec["edge_gpu0"]["bad_reads"]}</td>
      <td class="rtl-text">دقیقاً ۲۰ ارسال نیازمند GPU پیش از صف رد شدند و ۴۰ ارسال غیرGPU (۲۹ قبول) داوری شدند</td>
    </tr>
  </tbody>
</table>
<p>
در پایان تمام ۳۹ اجرای ثبت‌شده، رابطه‌های <code>input == rejected + completed</code>، <code>completed == |results|</code>، <code>bad_reads == 0</code>، آزاد بودن کامل منابع (<code>used == (0,0,0)</code>)، غیرکاهشی بودن <code>time_ms</code> و رعایت دقیق انحصار متقابل و اولویت نویسنده در <code>events.csv</code> به‌طور خودکار تأیید شدند.
</p>

</body>
</html>
"""


def main():
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    data = json.loads(MEDIANS_PATH.read_text())
    HTML_PATH.write_text(build_html(data), encoding="utf-8")
    print(f"Wrote {HTML_PATH}")

    chrome_bin = "/usr/bin/google-chrome-stable"
    if not Path(chrome_bin).exists():
        chrome_bin = "google-chrome"
    cmd = [
        chrome_bin,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--no-pdf-header-footer",
        f"--print-to-pdf={PDF_PATH}",
        HTML_PATH.as_uri(),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise RuntimeError(f"Chrome PDF export failed:\n{proc.stderr}")
    print(f"Wrote {PDF_PATH} ({PDF_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    main()

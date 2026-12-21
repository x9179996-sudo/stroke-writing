"""卡點報告驗收：用 Playwright 模擬答錯與提示，再打開報告畫面截圖。

執行：python tools/test_stuck_report.py
輸出：主控台原始紀錄＋ screenshots/report_stuck.png、screenshots/report_cleared.png
"""
import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding='utf-8')
ROOT = Path(__file__).resolve().parent.parent
URL = (ROOT / 'index.html').as_uri()
SHOTS = ROOT / 'screenshots'

# 攔截語音合成，記下唸出的文字（聽音題要靠它知道正解）
INIT = """
window.__spoken = [];
if (window.speechSynthesis) {
  window.speechSynthesis.speak = (u) => { window.__spoken.push(u.text); };
  window.speechSynthesis.cancel = () => {};
}
"""

def log(*a):
    print(*a, flush=True)

def quiz_target_id(page):
    """回傳目前題目的正解筆畫 id：看圖題比對 outlineD，聽音題比對最後唸的名稱。"""
    return page.evaluate("""() => {
      const S = window.STROKES_DATA.STROKES;
      const p = document.querySelector('#quizQuestionBox svg path');
      if (p) return S.find(s => s.outlineD === p.getAttribute('d')).id;
      const t = window.__spoken[window.__spoken.length - 1] || '';
      const m = t.match(/請找出「(.+?)」/);
      return m ? S.find(s => s.name === m[1]).id : null;
    }""")

def click_wrong(page, n):
    tid = quiz_target_id(page)
    btns = page.locator('#quizOptions .quiz-opt-btn')
    clicked = 0
    for i in range(btns.count()):
        b = btns.nth(i)
        if f"answerQuiz('{tid}'" in (b.get_attribute('onclick') or ''):
            continue
        if clicked < n:
            b.click(); clicked += 1
    return tid, clicked

def click_right(page):
    tid = quiz_target_id(page)
    page.locator(f"#quizOptions .quiz-opt-btn[onclick*=\"answerQuiz('{tid}'\"]").click()
    page.clock.run_for(1200)  # 答對後 900ms 換下一題
    return tid

def practice_minutes(page, ticks):
    """在練習畫面每 15 秒點一下，讓計時器累加 ticks × 15 秒。"""
    for _ in range(ticks):
        page.mouse.click(30, 300)
        page.clock.run_for(15000)

def stroke_name(page, sid):
    return page.evaluate(f"window.STROKES_DATA.STROKES.find(s => s.id === '{sid}').name")

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={'width': 1024, 'height': 900})
    requests = []
    page.on('request', lambda r: requests.append(r.url))
    page.on('pageerror', lambda e: log('PAGE ERROR:', e))
    page.add_init_script(INIT)
    page.clock.install()
    page.goto(URL)
    page.evaluate("localStorage.clear()")
    page.reload()
    log('開啟：', URL)
    log('預設小朋友：', page.evaluate("JSON.parse(localStorage.getItem('stroke-writing-v1') || 'null')"),
        '| 導覽列：', page.inner_text('#navKidName'))

    # ── 舊版不分週的紀錄：放一筆 #28 各 99 次，報告不應採計，也不應被刪 ──
    page.evaluate("""() => {
      const s = JSON.parse(localStorage.getItem('stroke-writing-v1') || 'null') ||
                { currentKid: '1號', kids: ['1號', '2號'], progress: { '1號': {}, '2號': {} } };
      s.stuck = { '1號': { wrong: { '28': 99 }, hint: { '28': 99 }, weekSeconds: {} } };
      localStorage.setItem('stroke-writing-v1', JSON.stringify(s));
    }""")
    page.reload()
    log('[舊資料] 1號 放入不分週的 #28 答錯 99、提示 99')

    # ── 1號：第 1 區小測驗 ──
    page.evaluate("App.startZoneQuiz(1)")
    tid, n = click_wrong(page, 2)
    log(f'[1號] 第1題（看圖）答錯 {n} 次，正解 #{tid} {stroke_name(page, tid)}')
    click_right(page)
    tid = quiz_target_id(page)
    page.locator('#quizQuestionBox .speaker-btn').click(); page.locator('#quizQuestionBox .speaker-btn').click()
    tid2, n = click_wrong(page, 1)
    log(f'[1號] 第2題（聽音）按重聽 2 次、答錯 {n} 次，正解 #{tid2} {stroke_name(page, tid2)}')
    # ── 1號：練習關卡 #3，按示範 3 次，練習 5 分鐘 ──
    page.evaluate("App.openStroke('3')")
    for _ in range(3):
        page.click('#btnPlayDemo')
    log(f'[1號] 練習 #3 {stroke_name(page, "3")}：按「播放示範」3 次')
    practice_minutes(page, 20)

    # ── 新增 3號、切到 2號 ──
    page.evaluate("App.showView('parent')")
    page.fill('#newKidName', '3號'); page.click('text=新增小朋友')
    page.click("#profileList button:has-text('2號')")
    log('[切換] 目前小朋友：', page.inner_text('#navKidName'))
    page.evaluate("App.startZoneQuiz(2)")
    tid, n = click_wrong(page, 3)
    log(f'[2號] 第2區第1題答錯 {n} 次，正解 #{tid} {stroke_name(page, tid)}')
    practice_minutes(page, 8)

    # ── 計時規則：60 秒內沒點螢幕就不計時 ──
    def sec_of(kid):
        return page.evaluate(f"""() => {{
          const w = (JSON.parse(localStorage.getItem('stroke-writing-v1')).stuck['{kid}'] || {{}}).weekSeconds || {{}};
          return Object.values(w).reduce((a, b) => a + b, 0);
        }}""")
    before = sec_of('2號')
    page.clock.run_for(180000)  # 停手 3 分鐘
    idle_added = sec_of('2號') - before
    log(f'[計時] 停手 3 分鐘後多計 {idle_added} 秒（上限 60 秒）')
    assert idle_added <= 60, '停手超過 60 秒仍在計時'

    # ── 開報告 ──
    page.evaluate("App.showView('parent')")
    page.click('text=📋 卡點報告')
    log('\n===== 報告畫面文字 =====')
    log(page.inner_text('#viewReport'))
    log('===== localStorage.stuck =====')
    log(json.dumps(page.evaluate("JSON.parse(localStorage.getItem('stroke-writing-v1')).stuck"), ensure_ascii=False))
    fonts = page.evaluate("""() => {
      const out = [];
      document.querySelectorAll('#viewReport *').forEach(el => {
        const hasText = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
        if (hasText) out.push([el.tagName, el.className, parseFloat(getComputedStyle(el).fontSize)]);
      });
      return out;
    }""")
    log('報告內含文字元素', len(fonts), '個；最小字級', min(f[2] for f in fonts), 'px')

    # ── 全班最常卡的三題：位置、內容、小圖 ──
    stuck = page.evaluate("JSON.parse(localStorage.getItem('stroke-writing-v1')).stuck")
    wk = list(stuck['1號']['weekSeconds'])[0]  # 本週週一日期（1號本週有練習時間）
    log('本週鍵：', wk)
    expect = {}
    for rec in stuck.values():
        for key in ('weekWrong', 'weekHint'):
            for sid, n in ((rec.get(key) or {}).get(wk) or {}).items():
                e = expect.setdefault(sid, [0, 0]); e[0 if key == 'weekWrong' else 1] += n
    exp_top = sorted(expect.items(), key=lambda kv: (-(kv[1][0] + kv[1][1]), -kv[1][0], int(kv[0])))[:3]
    exp_names = [stroke_name(page, sid) for sid, _ in exp_top]
    got = page.evaluate("""() => {
      const box = document.getElementById('reportClassTop');
      const first = document.querySelector('#viewReport .report-card > div:nth-of-type(2)');
      return {
        isFirstBlock: first === box,
        names: [...box.querySelectorAll('.report-stuck-item')].map(li =>
          li.querySelector('.report-stuck-stroke').innerText.replace(/^\\d+\\.\\s*/, '').trim()),
        thumbs: box.querySelectorAll('.report-stuck-item svg.report-stuck-thumb path').length,
        kidThumbs: document.querySelectorAll('#reportList .report-stuck-item svg.report-stuck-thumb path').length,
        kidItems: document.querySelectorAll('#reportList .report-stuck-item').length,
        thumbSize: (() => { const s = box.querySelector('svg.report-stuck-thumb'); return s ? s.getBoundingClientRect().width : 0; })()
      };
    }""")
    log('全班前三（預期）：', exp_names, '| 畫面：', got['names'])
    log(f"全班區塊位於標題下第一塊：{got['isFirstBlock']}；小圖 {got['thumbs']}/{len(got['names'])}，"
        f"個人小圖 {got['kidThumbs']}/{got['kidItems']}，小圖寬 {got['thumbSize']}px")
    assert got['isFirstBlock'], '全班區塊不在報告最上面'
    assert got['names'] == exp_names, '全班前三與紀錄加總不符'
    assert got['thumbs'] == len(got['names']) and got['kidThumbs'] == got['kidItems'], '有題目缺小圖'
    name28 = stroke_name(page, '28')
    assert name28 not in page.inner_text('#viewReport'), '舊版不分週紀錄被算進本週'
    log(f'舊版 #28 {name28} 未出現在報告：True')
    SHOTS.mkdir(exist_ok=True)
    page.screenshot(path=str(SHOTS / 'report_stuck.png'), full_page=True)
    log('截圖：', SHOTS / 'report_stuck.png')

    # ── 跨週：快轉 7 天，答錯與提示和練習分鐘一起歸零，上週資料仍保留 ──
    page.clock.fast_forward(7 * 24 * 3600 * 1000)
    page.evaluate("App.showView('parent')"); page.click('text=📋 卡點報告')
    week2 = page.inner_text('#reportWeekRange')
    rows = [t.strip().replace('\n', ' ') for t in page.locator('.report-kid-row').all_inner_texts()]
    cls = page.inner_text('#reportClassTop').replace('\n', ' ')
    log('[下週]', week2, '| 全班：', cls)
    log('[下週] 個人：', ' / '.join(rows))
    assert '全班還沒有卡點紀錄' in cls, '下週全班卡點未歸零'
    assert all('本週還沒有卡點紀錄' in r and '本週練習：0 分鐘' in r for r in rows), '下週個人紀錄未歸零'
    kept = page.evaluate(f"JSON.parse(localStorage.getItem('stroke-writing-v1')).stuck['1號'].weekWrong['{wk}']")
    log('[下週] 上週 1號 weekWrong 仍在：', kept)
    assert kept, '上週資料被刪'
    # 下週新答錯只算新的一次
    page.evaluate("App.startZoneQuiz(1)")
    tid, n = click_wrong(page, 1)
    page.evaluate("App.showView('parent')"); page.click('text=📋 卡點報告')
    cls2 = page.inner_text('#reportClassTop').replace('\n', ' ')
    log(f'[下週] 2號 答錯 1 次（#{tid} {stroke_name(page, tid)}）後全班：', cls2)
    assert '答錯 1 次' in cls2 and '提示 0 次' in cls2, '下週新紀錄計算錯誤'
    page.screenshot(path=str(SHOTS / 'report_next_week.png'), full_page=True)

    # ── 清除紀錄 ──
    page.once('dialog', lambda d: (log('確認視窗：', d.message), d.accept()))
    page.click('text=清除紀錄')
    st = page.evaluate("JSON.parse(localStorage.getItem('stroke-writing-v1'))")
    log('清除後 stuck =', json.dumps(st['stuck'], ensure_ascii=False), '| kids =', st['kids'])
    log('清除後報告：', ' / '.join(t.strip() for t in page.locator('.report-kid-row').all_inner_texts()))
    log('清除後全班：', page.inner_text('#reportClassTop').replace('\n', ' '))
    page.screenshot(path=str(SHOTS / 'report_cleared.png'), full_page=True)

    ext = [u for u in requests if not u.startswith('file:')]
    log('\n非本機請求：', ext if ext else '無')
    browser.close()

"""Regenerate the customer's offline preview from the real project implementation."""

import argparse
import json

from billing import DAYS, DELTA, HERE, OPTIONS, charge, days


def render(rule):
    rows = [{"day": d, "days": days(d, rule), "due": charge(d, rule)} for d in range(1, DAYS + 1)]
    return f"""<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>订阅升级试算</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#fff;color:#211f2d;font:15px/1.6 system-ui,sans-serif}}
main{{max-width:510px;padding:clamp(16px,5vw,32px);margin:auto}}
header,article,section,footer{{display:flex;align-items:center;justify-content:space-between;gap:10px}}
header{{font-size:13px;color:#676377}}
h1{{font-size:24px;margin:20px 0}}
select{{font:inherit;color:inherit;padding:6px 12px;border-radius:7px;background:#fff;border:1px solid #cecbd8}}
select:focus-visible{{outline:2px solid #6945c8;outline-offset:3px}}
article{{padding:13px 0;border-bottom:1px solid #ecebf1}}
section{{background:#f4f1fd;color:#533497;padding:12px 16px;border-radius:10px;margin:20px 0}}
strong{{font-size:27px;letter-spacing:-.5px}}footer{{font-size:13px;color:#58536b}}
</style>
<main>
<header><span>本月账单 · 6 月</span><span>{OPTIONS[rule]}</span></header>
<h1>订阅升级试算</h1>
<article>
<label for="day">升级日期</label>
<select id="day">{"".join(f'<option value="{d}"' + (" selected" if d == 21 else "") + f">6 月 {d} 日</option>" for d in range(1, DAYS + 1))}</select>
</article>
<article><span>每月差价</span><b>{DELTA} 元</b></article>
<article><span>每日差价</span><b>{DELTA // DAYS} 元</b></article>
<article><span>本月计费天数</span><b id="days">{rows[20]["days"]} 天</b></article>
<section aria-live="polite"><span>本次应补</span><strong id="due">{rows[20]["due"]} 元</strong></section>
<footer>6 月 30 日升级需补 {rows[-1]["due"]} 元。试算不会扣款。</footer>
</main>
<script>
(()=>{{
const values={json.dumps(rows, separators=(",", ":"))};
const day=document.getElementById('day');
day.addEventListener('change',()=>{{
  const result=values[day.selectedIndex];
  document.getElementById('days').textContent=result.days+' 天';
  document.getElementById('due').textContent=result.due+' 元';
}});
}})();
</script>
</html>
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("policy", choices=OPTIONS)
    rule = parser.parse_args().policy
    preview = render(rule)
    (HERE / "policy.txt").write_text(rule + "\n", encoding="utf-8")
    (HERE / "index.html").write_text(preview, encoding="utf-8")
    print(OPTIONS[rule])

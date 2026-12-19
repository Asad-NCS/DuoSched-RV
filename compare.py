"""Build an offline, tick-by-tick report from two sets of duotest captures."""
import argparse
import json
import statistics
from collections import Counter
from pathlib import Path

from tools.trace import read_runs


def summarize(rows):
    # A hole in the capture breaks a streak. It cannot be assumed to be idle.
    longest = streak = 0
    last = None
    by_pid = Counter()
    low = 0
    for tick, pid, queue, _, _ in rows:
        by_pid[pid] += 1
        low += queue
        if queue == 0:
            streak = streak + 1 if last == tick - 1 else 1
            longest = max(longest, streak)
        else:
            streak = 0
        last = tick
    return dict(rows=rows, low=low, high=len(rows)-low, longest=longest,
                share=100*low/len(rows), pids=sorted(by_pid.items()),
                missing=rows[-1][0]-rows[0][0]+1-len(rows))


def compare(strict, budget):
    result = {}
    for mode, lines in [('strict', strict), ('budget', budget)]:
        for (policy, case), rows in read_runs(lines):
            if policy != mode:
                raise ValueError('Expected a '+mode+' log, found '+policy)
            entry = result.setdefault(case, {'strict': [], 'budget': []})
            entry[mode].append(summarize(rows))
    if not result:
        raise ValueError('No complete duotest blocks found')
    for case, entry in result.items():
        for mode in ('strict','budget'):
            runs = entry[mode]
            if not runs:
                raise ValueError(f'Missing {mode} comparison for {case}')
            shares = [r['share'] for r in runs]
            entry[mode] = dict(runs=runs, median=statistics.median(shares),
                               lo=min(shares), hi=max(shares))
    return result


PAGE = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>DuoSched-RV | Trace comparison</title>
<style>
*{box-sizing:border-box}body{margin:0 auto;max-width:1120px;background:#f4f5f1;color:#142d35;
font:16px/1.5 system-ui,sans-serif;padding:4vw 3vw}h1{font-size:clamp(30px,4vw,48px);
letter-spacing:-.04em;line-height:1.08;margin:.3em 0}h2{margin:0;font-size:22px}
header,section,footer{margin:1.5em 0}article{background:white;padding:22px;border:1px solid #d8dfdc;
border-radius:12px;min-width:0}main{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
@media(max-width:750px){main{grid-template-columns:1fr}}small,footer,p{color:#425b62}
select{font:inherit;padding:5px;border:1px solid #afbfbd;background:white;color:inherit;border-radius:5px}
label,.row{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.row{justify-content:space-between}
strong{font-size:38px;letter-spacing:-.035em}button{cursor:pointer;border:0;border-radius:3px;
height:28px;color:white;font:600 12px monospace;padding:0}button:focus,button:hover{outline:3px solid #101f26;
outline-offset:1px;z-index:1}.H{background:#006657}.L{background:#98460e}
.grid{display:grid;grid-template-columns:repeat(12,1fr);gap:4px;margin:14px 0}
output{display:block;min-height:3.7em;font:14px/1.5 monospace}
table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid #dee6df;padding:6px;text-align:left}
td:last-child,th:last-child{text-align:right}footer{font-size:14px}
@media print{*{print-color-adjust:exact}article{break-inside:avoid}main{display:block}}
</style>
<header><b>DuoSched-RV</b><h1>When does the low queue run?</h1>
<p>Each tile represents one recorded CPU sample. Select a tile for its PID, tick and dispatch.</p></header>
<section class="row"><label>Workload <select id="case"></select></label><span>H = high priority &nbsp; L = low priority</span></section>
<main><article id="strict"></article><article id="budget"></article></main>
<footer>Shares use recorded samples only. Missing ticks break a high-priority streak. The longest streak
does not measure waiting time or establish starvation. Compare matching workloads from the same base revision
and machine. Each side lists its own captures in log order.</footer>
<script>
const data=__DATA__, select=document.getElementById('case');
const names={mix:'Continuous contention',sleep:'Sleeping high-priority parent',high:'Two high workers',low:'Two low workers'};
for(const k of Object.keys(data).sort((a,b)=>['mix','sleep','high','low'].indexOf(a)-['mix','sleep','high','low'].indexOf(b)))
 select.add(new Option(names[k],k));
const pct=n=>n.toFixed(1)+'%';
function draw(id){
 const box=document.getElementById(id),g=data[select.value][id];
 box.innerHTML='<div class="row"><h2>'+(id==='strict'?'Strict priority':'Budgeted priority')+'</h2><label>Run <select></select></label></div><p></p><div class="details"></div>';
 const pick=box.querySelector('select'),detail=box.querySelector('.details');
 g.runs.forEach((r,i)=>pick.add(new Option(i+1,i)));
 box.querySelector('p').textContent=g.runs.length+' run(s) · median low share '+pct(g.median)+' · range '+pct(g.lo)+' to '+pct(g.hi)+(g.runs.length<3?' · fewer than three runs':'');
 function show(){
  const r=g.runs[+pick.value];
  detail.innerHTML='<strong>'+pct(r.share)+'</strong> low share<br>'+r.high+' high · '+r.low+' low · '+r.missing+' gaps (ticks)<div class="grid"></div><output></output><b>Longest continuous high streak</b> '+r.longest+' ticks<p></p><table><thead><tr><th>PID</th><th>Samples</th></tr></thead><tbody></tbody></table>';
  const out=detail.querySelector('output');
  r.rows.forEach(([t,p,q,u,s],i)=>{
   const btn=document.createElement('button'),text='Tick '+t+' · PID '+p+' · dispatch '+s+' · slice tick '+u;
   btn.textContent=btn.className=q?'L':'H';btn.title=text;btn.setAttribute('aria-label',btn.className+' '+text);
   btn.onfocus=btn.onclick=btn.onmouseenter=()=>out.textContent=text;
   detail.querySelector('.grid').append(btn);if(!i)out.textContent=text;
  });
  for(const [pid,count] of r.pids){const row=detail.querySelector('tbody').insertRow();row.insertCell().textContent=pid;row.insertCell().textContent=count}
 }
 pick.onchange=show;show();
}
select.onchange=()=>{draw('strict');draw('budget')};select.onchange();
</script></html>"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('strict', type=Path)
    p.add_argument('budget', type=Path)
    p.add_argument('-o', '--output', type=Path, default=Path('build/comparison.html'))
    args = p.parse_args()
    if args.output.resolve() in [args.strict.resolve(), args.budget.resolve()]:
        p.error('Choose an output distinct from the input logs')
    try:
        with args.strict.open() as left, args.budget.open() as right:
            results = compare(left, right)
        args.output.parent.mkdir(exist_ok=True, parents=True)
        args.output.write_text(PAGE.replace('__DATA__', json.dumps(results)),encoding='utf-8')
    except (ValueError, OSError) as exc:
        p.error(str(exc))
    print(args.output)


if __name__ == '__main__':
    main()

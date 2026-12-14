"""Independent wastewater data-engineering demo; official RIVM source."""
import argparse, csv, datetime as dt, hashlib, io, json, math, sqlite3, urllib.request
from pathlib import Path
SOURCE="https://data.rivm.nl/covid-19/COVID-19_rioolwaterdata.csv"
FIELDS=("Date_measurement","RWZI_AWZI_code","RWZI_AWZI_name","RNA_flow_per_100000")
def ingest(raw, db):
    text=raw.decode("utf-8-sig")
    reader=csv.DictReader(io.StringIO(text),delimiter=";" if ";" in text.splitlines()[0] else ",")
    if not set(FIELDS).issubset(reader.fieldnames or []): raise ValueError("Unexpected source schema")
    db.executescript("""CREATE TABLE station(code TEXT PRIMARY KEY,name TEXT NOT NULL);
CREATE TABLE measurement(code TEXT NOT NULL REFERENCES station(code),day TEXT NOT NULL,viral_load REAL NOT NULL CHECK(viral_load>=0),PRIMARY KEY(code,day,viral_load));""")
    stats={"source_rows":0,"missing_or_invalid":0,"duplicate_rows":0}
    db.execute("PRAGMA foreign_keys=ON")
    for row in reader:
        stats["source_rows"]+=1
        try:
            day=dt.date.fromisoformat(row[FIELDS[0]].strip()).isoformat()
            code=row[FIELDS[1]].strip(); name=row[FIELDS[2]].strip()
            v=float(row[FIELDS[3]].strip().replace(",","."))
            if not code or not name or not math.isfinite(v) or v<0: raise ValueError()
        except (ValueError,TypeError,AttributeError,KeyError):
            stats["missing_or_invalid"]+=1; continue
        db.execute("INSERT INTO station VALUES(?,?) ON CONFLICT(code) DO UPDATE SET name=excluded.name",(code,name))
        c=db.execute("INSERT OR IGNORE INTO measurement VALUES(?,?,?)",(code,day,v))
        if not c.rowcount: stats["duplicate_rows"]+=1
    db.commit()
    stats["valid_rows"]=db.execute("SELECT COUNT(*) FROM measurement").fetchone()[0]
    if not stats["valid_rows"]: raise ValueError("No valid measurements")
    return stats
QUERY="""WITH daily AS (SELECT code,day,AVG(viral_load) AS daily_mean FROM measurement GROUP BY code,day)
SELECT s.code,s.name,substr(d.day,1,7) AS month,COUNT(*) AS sampled_days,AVG(d.daily_mean) AS mean_viral_load
FROM daily d JOIN station s ON d.code=s.code GROUP BY s.code,s.name,substr(d.day,1,7) ORDER BY s.name,month"""
def run(raw,out):
    out.mkdir(parents=True,exist_ok=True)
    file=out/"wastewater.sqlite"
    if file.exists(): file.unlink()
    with sqlite3.connect(file) as db:
        stats=ingest(raw,db)
        cur=db.execute(QUERY)
        rows=[dict(zip([c[0] for c in cur.description],r)) for r in cur]
        first,last=db.execute("SELECT MIN(day),MAX(day) FROM measurement").fetchone()
        stats.update({"first_sample":first,"last_sample":last,"stations":db.execute("SELECT COUNT(*) FROM station").fetchone()[0]})
    stats.update({"source":SOURCE,"sha256":hashlib.sha256(raw).hexdigest(),"processed_utc":dt.datetime.now(dt.timezone.utc).isoformat()})
    with (out/"monthly.csv").open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    (out/"quality.json").write_text(json.dumps(stats,indent=2),encoding="utf-8")
    (out/"index.html").write_text(HTML.replace("__PAYLOAD__",json.dumps({"rows":rows,"stats":stats},allow_nan=False).replace("<","\\u003c")),encoding="utf-8")
    print(json.dumps(stats))
HTML="""<!doctype html><html lang="nl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Wastewater & Public Health Explorer</title><style>
*{box-sizing:border-box}body{margin:0;background:#f3f6f8;color:#23394b;font:16px/1.55 system-ui}header{background:#17364e;color:white;padding:36px 5%}header h1{font-size:clamp(27px,4vw,44px);margin:0}main{max-width:1100px;margin:auto;padding:20px}section{background:white;border:1px solid #d6e0e7;border-radius:10px;padding:22px;margin:14px 0}label{display:inline-block;margin:8px}select{font:inherit;max-width:100%;padding:7px}svg{width:100%;height:auto}table{border-collapse:collapse;width:100%}td,th{padding:7px;text-align:left;border-bottom:1px solid #ddd}a{color:#176e78}.note{font-size:14px;color:#516476}</style><header><p>SIMONE KOCKELKORN · INDEPENDENT LEARNING PROJECT</p><h1>Wastewater &amp; Public Health Explorer</h1><p>Python · SQL · data quality · public wastewater surveillance</p></header><main><section><h2>RIVM historische rioolwatermetingen</h2><p id="quality"></p><label>Zuiveringsinstallatie <select id="station"></select></label><label>Periode <select id="period"><option value="12">Laatste 12 maanden</option><option value="24">Laatste 24 maanden</option><option value="999">Alle maanden</option></select></label><h3 id="title"></h3><svg id="chart" viewBox="0 0 760 340" role="img" aria-label="Maandgemiddelden virusvracht"></svg><p class="note">Maandgemiddelde van beschikbare daggemiddelden; niet gewogen naar inwoners en geen schatting van besmettingen. Ontbrekende maanden blijven leeg. De periode eindigt bij de laatste beschikbare meting van de gekozen installatie.</p><table><thead><tr><th>Maand</th><th>Meetdagen</th><th>Gem. RNA per 100.000</th></tr></thead><tbody id="table"></tbody></table></section><section><h2>Reproduceerbaarheid</h2><p><a href="monthly.csv">CSV voor Power BI</a> · <a href="wastewater.sqlite">SQLite-database</a> · <a href="quality.json">Datakwaliteitsrapport</a> · <a href="https://data.overheid.nl/dataset/80756-covid-19-nationale-sars-cov-2-afvalwatersurveillance">RIVM bron en metadata</a></p><p class="note">Geen officiële Rijnland-applicatie. COVID-19-monitoring is historisch; deze toepassing is geen medisch advies. Geen geografische coördinaten afgeleid uit namen.</p></section></main><script>
const data=__PAYLOAD__, $=id=>document.getElementById(id), num=new Intl.NumberFormat('nl-NL',{maximumFractionDigits:0});
const stations=new Map(data.rows.map(r=>[r.code,r.name]));
for(const [code,name] of stations){const o=document.createElement('option');o.value=code;o.textContent=name+' ('+code+')';$('station').append(o)}
const preferred=[...stations].find(([c,n])=>n.toLowerCase().includes('leiden'));if(preferred)$('station').value=preferred[0];
$('quality').textContent=num.format(data.stats.valid_rows)+' geldige metingen · '+data.stats.stations+' installaties · '+data.stats.first_sample+' – '+data.stats.last_sample+' · '+data.stats.missing_or_invalid+' ongeldige/ontbrekende records';
function el(tag,attrs={},text=''){const e=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);if(text)e.textContent=text;return e}
function update(){const all=data.rows.filter(r=>r.code===$('station').value).sort((a,b)=>a.month.localeCompare(b.month));if(!all.length)return;const m=s=>Number(s.slice(0,4))*12+Number(s.slice(5,7))-1;const end=m(all.at(-1).month),start=Math.max(m(all[0].month),end-Number($('period').value)+1),rows=all.filter(r=>m(r.month)>=start);$('title').textContent=stations.get($('station').value);const svg=$('chart');svg.replaceChildren();const max=Math.max(1,...rows.map(r=>r.mean_viral_load)),x=r=>95+(m(r.month)-start)*640/Math.max(1,end-start),y=r=>280-r.mean_viral_load/max*245;for(let i=0;i<=4;i++){const yy=280-i*245/4;svg.append(el('line',{x1:95,x2:735,y1:yy,y2:yy,stroke:'#d6e0e7'}),el('text',{x:87,y:yy+4,'text-anchor':'end','font-size':11},num.format(max*i/4)))}for(let i=1;i<rows.length;i++)if(m(rows[i].month)-m(rows[i-1].month)===1)svg.append(el('line',{x1:x(rows[i-1]),x2:x(rows[i]),y1:y(rows[i-1]),y2:y(rows[i]),stroke:'#176e78','stroke-width':2}));for(const r of rows){const c=el('circle',{cx:x(r),cy:y(r),r:3,fill:'#176e78'});c.append(el('title',{},r.month+': '+num.format(r.mean_viral_load)));svg.append(c)}svg.append(el('text',{x:95,y:310,'font-size':12},rows[0].month),el('text',{x:735,y:310,'text-anchor':'end','font-size':12},rows.at(-1).month));$('table').replaceChildren();for(const r of [...rows].reverse()){const tr=document.createElement('tr');for(const v of [r.month,r.sampled_days,num.format(r.mean_viral_load)]){const td=document.createElement('td');td.textContent=v;tr.append(td)}$('table').append(tr)}}$('station').onchange=update;$('period').onchange=update;update();
</script></html>"""
def self_test():
    sample=(";".join(FIELDS)+"\n2026-01-01;001;TEST;10\n2026-01-01;001;TEST;10\n2026-01-01;001;TEST;20\n2026-01-03;001;TEST;30\n2026-01-04;001;TEST;\n").encode()
    with sqlite3.connect(":memory:") as db:
        s=ingest(sample,db); assert s=={"source_rows":5,"missing_or_invalid":1,"duplicate_rows":1,"valid_rows":3}
        row=db.execute(QUERY).fetchone(); assert row[3]==2 and row[4]==22.5
    print("Fixture checks passed: schema, duplicates, missing values, daily/monthly aggregation")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,default=Path("output"));p.add_argument("--csv",type=Path);p.add_argument("--self-test",action="store_true");a=p.parse_args()
    self_test()
    if not a.self_test:
        raw=a.csv.read_bytes() if a.csv else urllib.request.urlopen(SOURCE,timeout=60).read()
        run(raw,a.out)

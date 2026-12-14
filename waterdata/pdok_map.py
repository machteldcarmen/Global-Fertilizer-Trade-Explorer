"""Independent PDOK/RWS public wastewater infrastructure layer (CC0)."""
import json, math, sys, urllib.request, urllib.parse
from pathlib import Path
BASE="https://api.pdok.nl/rws/richtlijn-stedelijk-afvalwater/ogc/v1/collections/rsa_rwzi/items"
def fetch():
    url=BASE+"?f=json&limit=100"
    seen=set(); records=[]
    while url:
        if url in seen or len(seen)>=100: raise ValueError("Pagination loop or unexpected size")
        if urllib.parse.urlparse(url).hostname!="api.pdok.nl": raise ValueError("Unexpected pagination host")
        seen.add(url)
        req=urllib.request.Request(url,headers={"Accept":"application/geo+json, application/json"})
        with urllib.request.urlopen(req,timeout=40) as r: page=json.load(r)
        if page.get("type")!="FeatureCollection": raise ValueError("Expected feature collection")
        records.extend(page["features"])
        links=[l["href"] for l in page.get("links",[]) if l.get("rel")=="next"]
        url=urllib.parse.urljoin(url,links[0]) if links else None
    return records
def clean(records):
    features=[]; codes=set(); invalid=0
    for f in records:
        p=f.get("properties") or {}
        try:
            code=str(p["uwwcode"]).strip()
            name=str(p["uwwname"]).strip()
            x=float(p["uwwlongitude"]); y=float(p["uwwlatitude"])
            if not code or not name or not (3<x<8 and 50<y<54) or code in codes: raise ValueError()
        except (ValueError,TypeError,KeyError):
            invalid+=1; continue
        codes.add(code)
        features.append({"type":"Feature","geometry":{"type":"Point","coordinates":[x,y]},"properties":{"code":code,"name":name,"report":p.get("repcode"),"capacity":p.get("uwwcapacity")}})
    if not features: raise ValueError("No valid geographic locations")
    return {"type":"FeatureCollection","features":features},{"source":BASE,"rows":len(records),"valid":len(features),"excluded":invalid}
def run(out):
    data,stats=clean(fetch())
    out.mkdir(parents=True,exist_ok=True)
    (out/"plants.geojson").write_text(json.dumps(data),encoding="utf-8")
    (out/"geo-quality.json").write_text(json.dumps(stats,indent=2),encoding="utf-8")
    (out/"map.html").write_text(HTML.replace("__DATA__",json.dumps(data).replace("<","\\u003c")).replace("__STATS__",json.dumps(stats)),encoding="utf-8")
    print(json.dumps(stats))
HTML="""<!doctype html><html lang="nl"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Waterketen — geografische viewer</title><link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"><style>body{margin:0;background:#f3f6f8;color:#23394b;font:16px/1.5 system-ui}header{background:#17364e;color:white;padding:25px 5%}main{max-width:1100px;margin:auto;padding:20px}#map{height:540px;background:#dce7eb}input{font:inherit;padding:8px;max-width:95%}a{color:#176e78}table{width:100%;border-collapse:collapse}td,th{padding:7px;text-align:left;border-bottom:1px solid #ccc}</style><header><p>SIMONE KOCKELKORN · INDEPENDENT LEARNING PROJECT</p><h1>Waterketen — geografische viewer</h1><p>Openbare Rijkswaterstaat/PDOK-data · OGC API · GeoJSON</p></header><main><p><a href="./">Terug naar RIVM-tijdreeksen</a> · <a href="plants.geojson">GeoJSON</a> · <a href="geo-quality.json">Datakwaliteit</a></p><p id="stats"></p><label>Filter op naam of code <input id="filter" type="search" placeholder="Leiden"></label> <button id="reset">Alle locaties</button><div id="map"></div><p>Locaties uit de RSA-rapportage; niet automatisch gekoppeld aan RIVM-monsters. Capaciteit indien gerapporteerd door de bron.</p><table><thead><tr><th>Installatie</th><th>Code</th><th>Rapportage</th></tr></thead><tbody id="rows"></tbody></table><p>Bron: <a href="https://api.pdok.nl/rws/richtlijn-stedelijk-afvalwater/ogc/v1/">Rijkswaterstaat / PDOK, Richtlijn Stedelijk Afvalwater (CC0)</a>. Kaartachtergrond © OpenStreetMap contributors.</p></main><script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script><script>
const data=__DATA__,stats=__STATS__,get=id=>document.getElementById(id);
get('stats').textContent=stats.valid+' geldige locaties · '+stats.excluded+' uitgesloten records';
let map=null,layer=null;if(typeof L!=='undefined'){map=L.map('map').setView([52.15,5.3],7);L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'&copy; OpenStreetMap contributors'}).addTo(map);layer=L.layerGroup().addTo(map)}else get('map').textContent='Kaartbibliotheek kon niet laden. De tabel blijft beschikbaar.';
function update(){const q=get('filter').value.trim().toLowerCase();const fs=data.features.filter(f=>(f.properties.name+' '+f.properties.code).toLowerCase().includes(q));if(layer)layer.clearLayers();get('rows').replaceChildren();const bounds=[];for(const f of fs){const p=f.properties,[x,y]=f.geometry.coordinates;const tr=document.createElement('tr');for(const v of [p.name,p.code,p.report??'—']){const td=document.createElement('td');td.textContent=v;tr.append(td)}get('rows').append(tr);if(layer){const popup=document.createElement('div');popup.textContent=p.name+' · '+p.code;L.circleMarker([y,x],{radius:6,color:'#17364e',fillColor:'#176e78',fillOpacity:.75}).bindPopup(popup).addTo(layer);bounds.push([y,x]);tr.onclick=()=>map.setView([y,x],12);tr.style.cursor='pointer'}}if(map&&bounds.length)map.fitBounds(bounds,{padding:[25,25],maxZoom:11})}
get('filter').addEventListener('input',update);get('reset').onclick=()=>{get('filter').value='';update()};update();
</script></html>"""
if __name__=="__main__":
    sample={"properties":{"uwwcode":"TEST","uwwname":"Test","uwwlongitude":5,"uwwlatitude":52}}
    a,b=clean([sample,sample,{"properties":{}}]);assert b["valid"]==1 and b["excluded"]==2
    run(Path(sys.argv[1]))

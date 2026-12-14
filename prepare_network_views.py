from pathlib import Path
import re, sys
root=Path(sys.argv[1])
out=root/'network'
out.mkdir(exist_ok=True)
def replace(s,a,b):
    assert s.count(a)==1, a[:80]
    return s.replace(a,b,1)
for src,dst in [('fertilizer_trade_visualizations.html','baseline.html'),('fertilizer_trade_visualizations_postshock.html','postshock.html')]:
    s=(root/'archive'/src).read_text(encoding='utf-8')
    if dst=='postshock.html':
        s=s.replace('<title>Global Fertilizer Trade Network — Pre-Shock Baseline</title>','<title>Global Fertilizer Trade Network — Post-Shock Scenario</title>')
    s=replace(s,'</head>','<style>body.view-geo #chord-section,body.view-geo #bubble-section,body.view-chord #geo-section,body.view-chord #bubble-section{display:none}body.view-geo,body.view-chord{padding:12px}body.view-geo .section,body.view-chord .section{margin-top:8px;padding-top:8px}</style></head>')
    s=replace(s,'<body>',"<body><script>const portfolioView=new URLSearchParams(location.search).get('view');if(['geo','chord'].includes(portfolioView))document.body.classList.add('view-'+portfolioView);</script>")
    s=replace(s,'<div class="viz-container" id="chord-chart"></div>','<p id="chord-status">Loading diagram…</p><div class="viz-container" id="chord-chart"></div>')
    s=replace(s,'<div class="viz-container" id="geo-chart"></div>','<label style="display:inline-block;font-size:13px;margin:6px 0"><input type="checkbox" id="geoArrows" checked onchange="geoUpdate()"> Direction arrows on large flows</label><p id="geo-status">Loading world map…</p><div class="viz-container" id="geo-chart"></div>')
    s,n=re.subn(r'^  return .M.*?Q.*?;$',"""  const cx=mx+nx*b, cy=my+ny*b, t0=.65;
  const ax=p1[0]+t0*(cx-p1[0]), ay=p1[1]+t0*(cy-p1[1]);
  const bx=cx+t0*(p2[0]-cx), by=cy+t0*(p2[1]-cy);
  const x=ax+t0*(bx-ax), y=ay+t0*(by-ay);
  return 'M'+p1[0]+','+p1[1]+' Q'+ax+','+ay+' '+x+','+y+' Q'+bx+','+by+' '+p2[0]+','+p2[1];""",s,flags=re.M)
    assert n==1, n
    s=replace(s,"  const arcG = svg.append('g').attr('class','arcs');","""  const marker=svg.append('defs').append('marker').attr('id','tradeArrow').attr('viewBox','0 0 10 10').attr('refX',7).attr('refY',5).attr('markerWidth',8).attr('markerHeight',8).attr('markerUnits','userSpaceOnUse').attr('orient','auto');
  marker.append('path').attr('d','M0,0 L10,5 L0,10 Z').attr('fill','#c0392b');
  const arcG = svg.append('g').attr('class','arcs');""")
    s=replace(s,"  d3.selectAll('#geo-chart .small').style('display',sS?null:'none');","""  d3.selectAll('#geo-chart .small').style('display',sS?null:'none');
  d3.selectAll('#geo-chart .large').attr('marker-mid',document.getElementById('geoArrows').checked?'url(#tradeArrow)':null);""")
    s=replace(s,"""d3.json('https://cdn.jsdelivr.net/npm/world-atlas@2/countries-110m.json').then(world => {
  geoWorld = world;
  renderChord();
  renderGeo();
  renderBubble();
});""","""renderChord();
document.getElementById('chord-status').hidden=true;
if(portfolioView!=='chord')d3.json('https://cdn.jsdelivr.net/npm/world-atlas@2/countries-110m.json').then(world=>{
  geoWorld=world;renderGeo();renderBubble();document.getElementById('geo-status').hidden=true;
}).catch(e=>{document.getElementById('geo-status').textContent='World map could not load. Please reload with internet access.';console.error(e);});""")
    (out/dst).write_text(s,encoding='utf-8')
p=root/'index.html'
s=p.read_text(encoding='utf-8')
new="""<section class="panel" id="network"><div class="eyebrow">01 / Geographic networks</div><h2>Global trade map — directional flows</h2><p>Select N, P or K and toggle flow sizes. Switch between the historical baseline and post-shock scenario.</p><div class="notice">The arcs are gravity-model estimates, not measured bilateral transactions. Arrowheads show the direction of large estimated flows.</div><div class="controls"><label>Scenario<select id="portfolioGeoScenario"><option value="baseline">Historical baseline</option><option value="postshock">Post-shock scenario</option></select></label><a id="portfolioGeoLink" href="network/baseline.html?view=geo" target="_blank" rel="noopener">Open full-size map</a></div><iframe id="portfolioGeoFrame" src="network/baseline.html?view=geo" title="Geographic trade network with directional arrows" style="height:650px"></iframe></section>
<section class="panel" id="chord"><div class="eyebrow">02 / Circular networks</div><h2>Interactive chord diagrams</h2><p>Explore estimated trade relationships by region or the top 20 countries, for nitrogen, phosphate and potash.</p><div class="controls"><label>Scenario<select id="portfolioChordScenario"><option value="baseline">Historical baseline</option><option value="postshock">Post-shock scenario</option></select></label><a id="portfolioChordLink" href="network/baseline.html?view=chord" target="_blank" rel="noopener">Open full-size chord diagram</a></div><iframe loading="lazy" id="portfolioChordFrame" src="network/baseline.html?view=chord" title="Circular trade flow chord diagram" style="height:820px"></iframe><p><a href="archive/fertilizer_trade_visualizations.html">Original baseline dashboard</a> · <a href="archive/fertilizer_trade_visualizations_postshock.html">Original post-shock dashboard</a></p></section>"""
s,n=re.subn(r'<section class="panel" id="network">.*?</section>',lambda _:new,s,flags=re.S)
assert n==1
start=s.index('<section class="panel" id="production">')
end=s.index('</section>',start)+len('</section>')
production=s[start:end]
s=s[:start]+s[end:]
i=s.index('<section class="panel" id="country">')
s=s[:i]+production+s[i:]
s=replace(s,'<a href="#production">Production maps</a><a href="#network">Trade diagrams</a>','<a href="#network">Trade map</a><a href="#chord">Chord diagrams</a><a href="#production">Production maps</a>')
s=replace(s,'</body>',"""<script>for(const [prefix,view] of [['Geo','geo'],['Chord','chord']]){const selector=document.getElementById('portfolio'+prefix+'Scenario');selector.addEventListener('change',()=>{const url='network/'+selector.value+'.html?view='+view;document.getElementById('portfolio'+prefix+'Frame').src=url;document.getElementById('portfolio'+prefix+'Link').href=url;});}</script></body>""")
p.write_text(s,encoding='utf-8')
print('Dedicated map and chord views created; original archive untouched.')

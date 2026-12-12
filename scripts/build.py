"""Gera o index.html do site a partir de site/page.html. Correr: python scripts/build.py"""
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
p=open(os.path.join(ROOT,'site','page.html'),encoding='utf-8').read()
s=p.replace("<meta name='dash-one-writer'>\n<meta name='dash-form' content='dashboard'>\n","")
a=s.index('<style>')+7; b=s.index('</style>'); css=s[a:b]
c=s.index("<div class='bo'>"); d=s.index('<script>'); body=s[c:d]
js=s[d+8:s.rindex('</script>')]
BTN="<button type='button' class='bo-round' id='bo-theme' aria-label='Mudar para o tema escuro'><svg class='bo-moon' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.5' stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'><path d='M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z'/></svg><svg class='bo-sun' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.5' stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'><circle cx='12' cy='12' r='4'/><path d='M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41'/></svg></button>\n"
assert body.count("<form class='bo-searchbox'")==1
body=body.replace("<form class='bo-searchbox'",BTN+"<form class='bo-searchbox'")
body=body.replace("</div>\n</div>\n</div>\n","<p class='bo-note' id='bo-updated' hidden></p>\n</div>\n</div>\n</div>\n",1) if body.count("</div>\n</div>\n</div>\n")==1 else body
css=css.replace("font-family:var(--font-anthropic-sans);","font-family:Geist,Inter,ui-sans-serif,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;")
extra="""html{color-scheme:light dark}
html[data-theme=light]{color-scheme:light}
html[data-theme=dark]{color-scheme:dark}
:root{--color-fg:light-dark(#18181b,#f4f4f5);--color-fg-muted:light-dark(#62626a,#a1a1aa);--color-bg:light-dark(#f4f4f5,#0e0e10);--color-panel:light-dark(#ffffff,#242428);--color-border-line:light-dark(rgba(24,24,27,0.08),rgba(255,255,255,0.1))}
.bo{--display:'Bricolage Grotesque',Geist,Inter,ui-sans-serif,system-ui,sans-serif}
.bo .bo-numtxt,.bo .bo-viewbtn,.bo .bo-title,.bo .bo-h2,.bo .bo-brand,.bo .bo-sheet-title,.bo .bo-caltitle{font-family:var(--display);font-weight:500;letter-spacing:-0.035em}
.bo .bo-num,.bo .bo-t{font-family:var(--display);letter-spacing:-0.01em}
.bo .bo-hl-n .bo-numtxt{font-weight:500}
#bo-theme{flex:none}
#bo-theme svg{width:18px;height:18px}
html[data-theme=dark] #bo-theme .bo-moon,html:not([data-theme=dark]) #bo-theme .bo-sun{display:none}
body{margin:0;background-color:var(--color-bg)}
.bo{max-width:1200px;margin:0 auto;padding:max(20px,env(safe-area-inset-top)) max(20px,env(safe-area-inset-right)) max(20px,env(safe-area-inset-bottom)) max(20px,env(safe-area-inset-left))}
.bo .dash-select{appearance:none;-webkit-appearance:none;border:0;height:38px;padding:0 16px;font-size:13px;color:var(--ink);box-shadow:var(--sh);cursor:pointer}
"""
shim="""/* Camada de dados: le os ficheiros CSV da mesma pasta (films.csv e market.csv para o ano mais recente, films-AAAA.csv e market-AAAA.csv para os anteriores, conforme years.json) e guarda os filtros no endereco. */
(function(){
var DEFAULTS={view:'',q:'',metric:'admissions',sort:'rank',all:false,scope:'period',page:'rank',film:'',fall:false,ano:'',dw:'',hm:'',hy:'',fs:'',fy:''};
var DATA={films:{status:'loading',data:[]},market:{status:'loading',data:[]},tmdb:{status:'loading',data:{}}};
var CALC={},DRAW={},ON=[],PARAMS={};
function readUrl(){var u=new URLSearchParams(location.search),o={};Object.keys(DEFAULTS).forEach(function(k){o[k]=u.has(k)?(typeof DEFAULTS[k]==='boolean'?u.get(k)==='1':u.get(k)):DEFAULTS[k];});return o;}
function writeUrl(){var u=new URLSearchParams();Object.keys(DEFAULTS).forEach(function(k){if(PARAMS[k]!==DEFAULTS[k])u.set(k,typeof DEFAULTS[k]==='boolean'?'1':PARAMS[k]);});var q=u.toString();history.replaceState(null,'',location.pathname+(q?'?'+q:''));}
function parse(text){var lines=text.replace(/^\\uFEFF/,'').trim().split(/\\r?\\n/),head=lines[0].split(';');return lines.slice(1).filter(function(l){return l.length;}).map(function(l){var c=l.split(';'),o={};head.forEach(function(h,i){o[h]=(c[i]===undefined||c[i]==='')?null:c[i];});return o;});}
function run(name){document.querySelectorAll('[data-draw]').forEach(function(e){if(e.getAttribute('data-draw')!==name||e.closest('[hidden]'))return;try{DRAW[name](e);}catch(x){console.error(name,x);}});}
function all(){ON.forEach(function(f){try{f();}catch(x){console.error(x);}});Object.keys(DRAW).forEach(run);}
function load(id,file){return fetch(file,{cache:'no-cache'}).then(function(r){if(!r.ok)throw new Error(r.status);var m=r.headers.get('last-modified');return r.text().then(function(t){DATA[id]={status:'ok',data:parse(t)};return m;});}).catch(function(){DATA[id]={status:'error',data:[]};return null;});}
var YEARS=[],LOADED=null,EXTRA={};
function files(){var y=PARAMS.ano&&YEARS.indexOf(+PARAMS.ano)>0?PARAMS.ano:'';return y?['films-'+y+'.csv','market-'+y+'.csv']:['films.csv','market.csv'];}
function loadData(){var f=files();if(LOADED===f[0]){all();return;}LOADED=f[0];DATA.films={status:'loading',data:[]};DATA.market={status:'loading',data:[]};window.dash.updated=null;all();
Promise.all([load('films',f[0]),load('market',f[1])]).then(function(m){if(LOADED!==f[0])return;var d=m[0]?new Date(m[0]):null;if(d&&!isNaN(d)&&f[0]==='films.csv')window.dash.updated=d;all();});}
PARAMS=readUrl();
window.dash={colors:['#15803d','#c2410c'],
data:function(id){if(CALC[id]){var c=CALC[id];return {status:'ok',data:c.fn.apply(null,c.inputs.map(function(i){return DATA[i]?DATA[i].data:[];}))};}return DATA[id]||{status:'missing',data:[]};},
calc:function(id,o){CALC[id]=o;},onData:function(f){ON.push(f);},
draw:function(name,f){if(f){DRAW[name]=f;return;}run(name);},
params:function(){return Object.assign({},PARAMS);},years:function(){return YEARS.slice();},
extra:function(name){if(!EXTRA[name]){EXTRA[name]={status:'loading',data:null};fetch(name+'.json',{cache:'no-cache'}).then(function(r){if(!r.ok)throw new Error(r.status);return r.json();}).then(function(o){EXTRA[name]={status:'ok',data:o};all();}).catch(function(){EXTRA[name]={status:'error',data:null};all();});}return EXTRA[name];},
setParams:function(o){Object.assign(PARAMS,o);writeUrl();loadData();},
resetParams:function(){PARAMS=Object.assign({},DEFAULTS);writeUrl();all();},setLink:function(){},refresh:function(){}};
window.addEventListener('popstate',function(){PARAMS=readUrl();loadData();});
document.addEventListener('DOMContentLoaded',function(){all();
fetch('tmdb.json',{cache:'no-cache'}).then(function(r){if(!r.ok)throw new Error(r.status);return r.json();}).then(function(o){DATA.tmdb={status:'ok',data:o||{}};all();}).catch(function(){DATA.tmdb={status:'error',data:{}};});
fetch('years.json',{cache:'no-cache'}).then(function(r){if(!r.ok)throw new Error(r.status);return r.json();}).then(function(y){if(Array.isArray(y))YEARS=y.map(Number).filter(function(v){return v>2000;});}).catch(function(){}).then(loadData);});
})();
"""
html="""<!doctype html>
<html lang="pt-PT">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#f4f4f5">
<script>(function(){var t=null;try{t=localStorage.getItem('bo-theme');}catch(e){}if(t!=='dark'&&t!=='light')t=window.matchMedia&&window.matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light';document.documentElement.setAttribute('data-theme',t);var m=document.querySelector('meta[name=theme-color]');if(m)m.setAttribute('content',t==='dark'?'#0e0e10':'#f4f4f5');})();</script>
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="icon" href="favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="manifest" href="manifest.webmanifest">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Box Office">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<title>Box office por filme: Portugal, EUA e mundo</title>
<meta name="description" content="Receita e espectadores por filme, por semana, mês e ano, em Portugal, nos EUA e no mundo.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,200..800&family=Geist:wght@300;400;500;600&display=swap">
<style>
"""+extra+css+"""</style>
<script>window.va=window.va||function(){(window.vaq=window.vaq||[]).push(arguments);};</script>
<script defer src='/_vercel/insights/script.js'></script>
</head>
<body>
"""+body+"""<script>
(function(){var b=document.getElementById('bo-theme'),root=document.documentElement,mq=window.matchMedia?window.matchMedia('(prefers-color-scheme: dark)'):null;
function apply(t){root.setAttribute('data-theme',t);var m=document.querySelector('meta[name=theme-color]');if(m)m.setAttribute('content',t==='dark'?'#0e0e10':'#f4f4f5');if(b)b.setAttribute('aria-label',t==='dark'?'Mudar para o tema claro':'Mudar para o tema escuro');}
apply(root.getAttribute('data-theme')||'light');
if(b)b.addEventListener('click',function(){var t=root.getAttribute('data-theme')==='dark'?'light':'dark';try{localStorage.setItem('bo-theme',t);}catch(e){}apply(t);});
if(mq&&mq.addEventListener)mq.addEventListener('change',function(e){var s=null;try{s=localStorage.getItem('bo-theme');}catch(x){}if(s!=='dark'&&s!=='light')apply(e.matches?'dark':'light');});})();
</script>
<script>
"""+shim+"""</script>
<script>
"""+js+"""</script>
</body>
</html>
"""
open(os.path.join(ROOT,'index.html'),'w',encoding='utf-8').write(html)
print(len(html),'bo-updated' in html)

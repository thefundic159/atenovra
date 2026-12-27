#!/usr/bin/env python3
"""Atenovra: lee los canales gratuitos de cada fuente y escribe en web/ lo que enseña la página:
  noticias.json (titular, entradilla, fecha, fuente y enlace), textos/<0-f>.json (artículos completos) y estado.json (cómo ha ido cada canal).
La web es pública, así que de cada fuente solo se guarda lo que sus condiciones dejan redistribuir sin ánimo de lucro (leídas el 23 dic 2026):
  Texto completo, con autoría y enlace: SINC y ESO (CC BY 4.0), Global Voices (CC BY 3.0), elDiario.es (CC BY-NC 4.0), NASA (sin copyright en EE. UU.; no APOD) y BCE (citándolo).
  Entradilla y enlace: las de ENTRADILLA. El resto, solo titular y enlace.
Uso: python3 recoger.py            todos los canales (una vez al día)
     python3 recoger.py --rapido   solo los que cambian durante el día
Solo usa Python y curl: no hay nada que instalar. Sale con error si falla más de la mitad, y entonces la web se queda como estaba."""
import threading,hashlib,json,os,re,html,subprocess,sys,time,datetime as D,xml.etree.ElementTree as E
from email.utils import parsedate_to_datetime
from concurrent.futures import ThreadPoolExecutor
B=os.path.dirname(os.path.abspath(__file__)); OUT=B+'/web/noticias.json'
TC='https://theconversation.com/es/%s/articles.atom'
BOE='https://www.boe.es/datosabiertos/api/boe/sumario/'      # datos abiertos oficiales: el sumario de cada día trae también las sentencias del Constitucional
F=[('3dj','https://www.3djuegos.com/index.xml',['videojuegos']),('esp','https://www.espinof.com/index.xml',['videojuegos']),
('xat','https://www.xataka.com/index.xml',None),('iee','https://spectrum.ieee.org/customfeeds/feed/all-topics/rss',['tecnologia']),
('tc',TC%'economia',['economia']),('tc',TC%'medicina',['salud']),('tc',TC%'ciencia',['ciencia']),('tc',TC%'arte-humanidades',['historia']),
('tc',TC%'sociedad',['actualidad','sociedad']),('tc',TC%'medioambiente',['ciencia']),('nasa','https://www.nasa.gov/feed/',['espacio']),
('bce','https://www.ecb.europa.eu/rss/press.html',['economia']),('efsa','https://www.efsa.europa.eu/en/press/rss',['salud']),
('inc','https://www.incibe.es/ciudadania/avisos/feed',['actualidad','economia','tecnologia']),('arx','https://rss.arxiv.org/rss/cs.RO',['tecnologia']),
('sinc','https://www.agenciasinc.es/feed/Noticias',['ciencia']),('infocop','https://www.infocop.es/feed/',['psicologia']),('aps','https://www.psychologicalscience.org/feed',['psicologia']),
('plosmh','https://journals.plos.org/mentalhealth/feed/atom',['psicologia']),('maldita','https://maldita.es/feed',['verificacion']),('timo','https://maldita.es/timo/feed',['verificacion','actualidad','economia','tecnologia']),
('cnmv','https://www.cnmv.es/portal/RSS/RSS.asmx/GetDatos?iID=1',['economia']),('eustat','https://ec.europa.eu/eurostat/en/search?p_p_id=estatsearchportlet_WAR_estatsearchportlet&p_p_lifecycle=2&p_p_state=maximized&p_p_mode=view&p_p_resource_id=atom&_estatsearchportlet_WAR_estatsearchportlet_collection=CAT_EURNEW',['economia']),
('bdecb','https://clientebancario.bde.es/pcb/es/blog/index.rss.html',['economia']),
('ce','https://ec.europa.eu/commission/presscorner/api/rss?language=es',['actualidad']),('eurn','https://es.euronews.com/rss',['actualidad']),
('eso','https://www.eso.org/public/spain/news/feed/',['espacio']),('esaes','https://www.esa.int/rssfeed/Spain',['espacio']),('iac','https://www.iac.es/es/feed_news',['espacio']),
('eld','https://www.eldiario.es/rss/',['actualidad']),('eld','https://www.eldiario.es/rss/politica',['actualidad']),('gv','https://es.globalvoices.org/feed/',['actualidad','sociedad']),
('boe',BOE,['sociedad']),('boetc',BOE+'#tc',['sociedad']),
('pj','https://www.poderjudicial.es/cgpj/es/Poder-Judicial/ch.Noticias-Judiciales.formato1/',['sociedad']),('whc','https://whc.unesco.org/en/news/rss',['historia']),
('sinc','https://www.agenciasinc.es/feed/Sociedad',['sociedad']),('eurn','https://es.euronews.com/rss?level=vertical&name=culture',['historia'])]
# JPL (NASA) rechaza la lectura desde aquí (403, 23 dic 2026): no se esquiva.
# APA rechaza los lectores automáticos: no se esquiva. Se conservan sus titulares ya recogidos.
# Qué se puede enseñar en una web pública sin ánimo de lucro. The Conversation pide su contador de visitas para republicar enteros; INCIBE e Infocop son dudosos: solo titular.
TEXTO={'sinc','eso','gv','eld','nasa','bce'}
ENTRADILLA={'efsa','arx','plosmh','ce','eustat','boe','boetc','xat','3dj','esp','maldita','timo','tc'}
DIAS={'xat':14,'3dj':14,'esp':14,'arx':14,'inc':240,'efsa':240,'apa':240,'bce':90,'sinc':30,'aps':90,'plosmh':90,'maldita':21,'timo':150,'cnmv':60,'bdecb':90,'eustat':30,'ce':21,'eurn':7,'eso':150,'esaes':120,'iac':60,'eld':5,'gv':30,'boe':10,'boetc':60,'pj':14,'whc':90}
TOPE={'arx':12,'sinc':40,'plosmh':20,'timo':25,'cnmv':25,'bdecb':15,'eld':50,'pj':40}
# elDiario.es: secciones informativas; el resto (opinión, tienda, patrocinado, lotería, pódcast) no entra
ELD={'politica':['actualidad'],'internacional':['actualidad'],'economia':['economia'],'sociedad':['sociedad','actualidad'],'tecnologia':['tecnologia'],'cultura':['historia']}
ELD.update({x:['actualidad'] for x in 'catalunya andalucia aragon madrid castilla-y-leon murcia illes-balears comunitat-valenciana cantabria euskadi asturias sevilla castilla-la-mancha extremadura galicia navarra canariasahora rioja'.split()})
AGENCIA=re.compile(r'\b(EFE|ACN|Europa Press|Guardian|AFP|Reuters|AP)\b|^Econom[ií]a$|^$',re.I)
XAT={'espacio':['espacio','tecnologia'],'ecologia-y-naturaleza':['ciencia'],'medicina-y-salud':['salud','ciencia'],'magnet':['actualidad'],'videojuegos':['videojuegos','tecnologia'],'empresas-y-economia':['economia','tecnologia'],'investigacion':['ciencia'],'cine-y-tv':['videojuegos'],'energia':['tecnologia']}
R=lambda s:re.compile(s,re.I)
PLAT=[('PlayStation',R(r'\bPS ?[1-6]\b|playstation|\bsony\b')),('Xbox',R(r'xbox|game pass')),('Nintendo',R(r'nintendo|switch|zelda|pok[eé]mon|\bmario\b')),('PC',R(r'\bPC\b|steam|epic games|\bRTX\b|gr[aá]ficas'))]
MULTI=R(r'\bGTA\b|grand-theft|witcher|call of duty|path of exile|star wars|007|silksong')
G={'videojuegos':[('Anime',R(r'anime|manga|naruto|one piece|dragon ball|chainsaw|shonen')),('Cine y series',R(r'pel[ií]cula|\bserie\b|temporada|netflix|\bHBO\b|cine\b|tr[aá]iler|marvel|vengadores|estreno|director|\bactor|actriz')),('Juegos de mesa',R(r'dungeons|juego de mesa|warhammer'))],
'tecnologia':[('Inteligencia artificial',R(r'\bIA\b|\bAI\b|inteligencia artificial|chatgpt|openai|anthropic|\bclaude\b|gemini|\bLLM')),('Robots',R(r'robot|humanoid|drone?s?\b')),('Chips',R(r'chip|nvidia|intel\b|semicond|\bTSMC')),('Móviles',R(r'm[oó]vil|iphone|android|smartphone|samsung|xiaomi|pixel')),('Energía',R(r'energ|nuclear|reactor|bater[ií]a|batter|solar|e[oó]lic|\bpower\b')),('Coches',R(r'coche|\bEV\b|tesla|\bBYD\b|vehicle')),('Internet',R(r'internet|\bred(es)?\b|web\b|whatsapp|google|privacy|privacidad'))],
'espacio':[('Luna',R(r'\bluna\b|\bmoon\b|artemis|lunar')),('Marte',R(r'\bmart(e|ian)\b|\bmars\b|curiosity|perseverance')),('Cohetes',R(r'spacex|starship|cohete|rocket|launch')),('Estación Espacial',R(r'space station|expedition|astronaut|estaci[oó]n espacial')),('Estrellas y galaxias',R(r'star|galax|estrella|webb|hubble|\bSNR\b|nebula|agujero negro'))],
'economia':[('Tipos de interés',R(r'monetary|interest rate|tipos de inter|governing council|yield')),('Bancos',R(r'\bbank|banco|macroprud|supervis')),('Empleo',R(r'emple|trabaj|salari|wage|labou?r|\bOIT\b')),('Vivienda',R(r'vivienda|alquiler|hipoteca')),('Euro',R(r'\beuros?\b')),('Inversión',R(r'invers|bolsa|startup|invest|cripto'))],
'salud':[('Alimentación',R(r'aliment|comer|comemos|comida|dieta|nutri|bebida|food|toxin|pesticid|az[uú]car|pescad|feed\b')),('Infecciones',R(r'virus|infecc|bacteri|vacuna|dengue|gripe|flu\b|fever|variante|par[aá]sit')),('Medicamentos',R(r'medicament|f[aá]rmac|drug')),('Cerebro',R(r'cerebr|alzheimer|neuro|memoria')),('Cáncer',R(r'c[aá]ncer|tumor')),('Ejercicio y sueño',R(r'ejercicio|dormir|sue[nñ]o|deporte'))],
'ciencia':[('Inteligencia artificial',R(r'\bIA\b|inteligencia artificial')),('Matemáticas',R(r'matem|n[uú]mero|multiplicaci')),('Clima',R(r'clim[aá]|calentamiento|emisiones|sequ[ií]a')),('Mar',R(r'\bmar\b|marin|oc[eé]an|mediterr|pesc')),('Naturaleza',R(r'natural|animal|especie|bosque|[aá]rbol|biodiv|aves|lobos|hongo|planta|agricul|insect')),('Física',R(r'f[ií]sic|cu[aá]ntic|LED\b|luz')),('Química',R(r'qu[ií]mic|agua|pl[aá]stic'))],
'historia':[('Arte',R(r'\barte\b|pint|museo|rupestre|m[uú]sica')),('Cine',R(r'cine|pel[ií]cula|hollywood')),('Lengua',R(r'lengua|palabra|espa[nñ]ol\b|idioma|language|count like')),('Libros',R(r'libro|novela|escritor|literat|poe[st]|orgullo')),('Antigüedad',R(r'antigu|ancient|roman|griego|egipt|prehist')),('Siglo XX',R(r'nazi|franqu|guerra|siglo XX'))],
'actualidad':[('Política',R(r'elecci|elector|congreso|gobierno|partido|pol[ií]tic|ultraderecha|trump')),('España',R(r'espa[nñ]|madrid|catalu|andaluc|m[aá]laga|granada')),('Europa',R(r'\bUE\b|europ|ucrania|rusia')),('América',R(r'cuba|washington|estados unidos|venezuela|m[eé]xico|argentina|\bEE ?UU')),('Migración',R(r'migra')),('Vida digital',R(r'digital|redes sociales|pantallas'))],
'sociedad':[('Justicia',R(r'justicia|judicial|delito|juez|juzg|\bley\b|legal|derecho|procesal|tribunal')),('Educación',R(r'escuela|educa|universi|alumn')),('Igualdad',R(r'mujer|igualdad|g[eé]nero|violencia'))],
'psicologia':[('Bienestar',R(r'bienestar|estr[eé]s|ansiedad|emocion|soledad|felic')),('Vida digital',R(r'digital|m[oó]vil|pantalla|chatbot')),('Relaciones',R(r'v[ií]nculo|pareja|amistad|familia|crianza'))]}
# ---- Conocimiento: estudios, documentos de referencia y contenido educativo. Lo demás es actualidad ----
EXPLICA=R(r'¿|c[oó]mo |por qu[eé]|qu[eé] sabemos|claves|la historia de|la ciencia|consejos|\bhow\b|\bwhy\b|\bscience\b')
NOTICIA=R(r'\bCOP\d|elector|elecci|releva|reelige|premio|gana |retiran|presentan|publica un|obliga a|llega al poder|negociaciones|navidad|nochebuena|que toque el gordo|variante')
def conocimiento(o):
    s,t,u=o['s'],o['t'],o['u']
    if s in('arx','plosmh','boe','boetc','bdecb'): return True
    if s=='tc': return not NOTICIA.search(t) and ('actualidad' not in o['k'] or bool(EXPLICA.search(t)))
    if s=='maldita': return '/malditateexplica/' in u or '/prebunking/' in u or ('/malditaciencia/' in u and not NOTICIA.search(t))
    if s=='timo': return bool(re.match(r'C[oó]mo evitar|Qu[eé] (puedes )?hacer',t))
    if s=='aps': return '/observer/' in u and not re.search(r'Spotlight|Notebook|It Takes More',t)
    if s=='nasa': return t.startswith('APOD')
    if s=='inc': return t.startswith('Recomendaciones')
    if s=='efsa': return '/podcast/' in u
    return False
# Lo de consulta dura más, con un tope por fuente. La app avisa cuando ya puede estar desactualizado
DIAS_CON=400; TOPE_CON=120
# ---- Lo más importante: importancia propia de cada noticia. La app suma cuántos medios distintos la cuentan y elige ----
PESO={'eld':.55,'eurn':.6,'xat':.35,'3dj':.3,'esp':.3,'iee':.5,'gv':.45,'sinc':.8,'infocop':.5,'aps':.4,'maldita':.6,'timo':.55,'nasa':.75,'bce':.9,'efsa':.85,'inc':.7,'cnmv':.7,'eustat':.75,'ce':.55,'eso':.8,'esaes':.75,'iac':.6,'pj':.7,'whc':.45,'apa':.5,'tc':.6}
GRAVE=[R(x) for x in (r'\bmuer(e|en|tos?|tas?)\b|fallec|v[ií]ctimas|atentado|terremoto|tsunami|inundaci|emergencia|accidente|estrella(rse|do)\b',
 r'\bguerra|\bataque|ucrania|rusia|israel|\bir[aá]n\b|gaza|derriba|\botan\b|tregua|alto el fuego|acuerdo de paz',
 r'elecciones|investidura|presidenta? del (congreso|gobierno)|gobierno de españa|consejo de ministros|congreso|real decreto|nueva ley|aprueba|constitucional|tribunal supremo|\bUE\b|comisi[oó]n europea|la comisi[oó]n',
 r'inflaci[oó]n|\bpib\b|\bGDP\b|tipos de inter[eé]s|monetary policy decision|interest rate|desempleo|\bparo\b|vivienda|electricity|econom[ií]a europea',
 r'vacun|brote|epidemia|pandemia|c[aá]ncer|alzheimer|virus|alerta sanitaria|resistance|salmonella|avian influenza|antimicrobi',
 r'descubr|hallan|por primera vez|hist[oó]ric|r[eé]cord|resuelto|artemis|spacewalk|misi[oó]n|exoplaneta|avance cient',
 r'ciberataque|vulnerabilidad|fallo de seguridad|estafa|fraude|entidades no registradas|robar tus datos')]
LEVE=R(r'estos \d|siempre lo|cinco personajes|seguimiento que|reivindica|protegerte al m|^[uú]ltimas noticias|en ratones|informes de la comisi|asesores|corbata|an[aá]lisis:|\breview\b|estos son|as[ií] (es|sí|será)|navid|nochebuena|mascota|hor[oó]scopo|viajar|loter[ií]a|decoraci|gracias a|celebr|exhibit|podcast|episode|\bblog\b|to cover|coverage|top \d|favorit|spoiler|curios|hucha|toy story|fireworks|spice|regalo|calendario|hija predilecta|felices fiestas|cosmoviaje|read-out|opinions on|philip r|grand voyager|temporada \d|como afrontar|cómo afrontar|cómo viajar|\d+ (cosas|razones|trucos)|\?$')
def importancia(o):
    x=o['t']; g=sum(bool(r.search(x)) for r in GRAVE)
    n=PESO.get(o['s'],.4)+min(g,2)*.45-(.9 if LEVE.search(x) else 0)-(.3 if o.get('en') else 0)
    if o['s']=='eld' and o['u'].split('/')[3] not in('politica','internacional','economia','sociedad','tecnologia','cultura'): n-=.45      # edición local
    if o['s']=='pj' and not re.search(r'Supremo|Audiencia Nacional',x): n-=.5
    if re.match(r'["“«\'‘]|[^:]{3,40}: ?["“]',x): n-=.35      # titular que es una cita
    return round(n,2)
RARO=set('para como pero este esta esto sobre entre desde hasta cuando donde porque solo tras ante bajo contra segun durante hace hacer nuevo nueva nuevos nuevas primer primera anos dias mejor mejores mundo espana espanol europa gobierno tiene tienen seran sera puede pueden estos estas todos todas with from that this 2026 2027 navidad sabemos video congreso diputado diputados diputada presidente presidenta partido politica maria jose juan ministro millones muerte muere mueren muertos dice noticias pelicula historia grande grandes gran segundo ultimo ultima personas datos sistema trabajo estudio'.split())
def suceso(L):
    """Une las noticias que cuentan el mismo acontecimiento: comparten nombres poco frecuentes en titulares próximos en el tiempo."""
    import unicodedata,math
    from collections import Counter
    pl=lambda t:unicodedata.normalize('NFD',t).encode('ascii','ignore').decode().lower()
    W=[{w[:7] for w in re.findall(r'[a-z0-9]{4,}',pl(o['t'])) if w not in RARO} for o in L]; df=Counter(w for x in W for w in x); n=len(L)
    peso=lambda w:math.log((n+1)/df[w]); R1=[sum(map(peso,x)) or 1 for x in W]; pa=list(range(n))
    def raiz(i):
        while pa[i]!=i: i=pa[i]
        return i
    for i in range(n):
        for j in range(i):
            c=W[i]&W[j]
            if len(c)<2 or abs((fecha(L[i])-fecha(L[j])).total_seconds())>172800: continue
            v=sum(map(peso,c))
            if v/min(R1[i],R1[j])>=.42 or (len(c)>=3 and v/min(R1[i],R1[j])>=.34): pa[raiz(i)]=raiz(j)
    g={}
    for i,o in enumerate(L): g.setdefault(raiz(i),[]).append(o)
    return [x for x in g.values() if len(x)>1]
fecha=lambda o:D.datetime.fromisoformat((o['d'] if len(o['d'])>10 else o['d']+'T00:00Z').replace('Z','+00:00'))
AMPLIA=[('espacio',('eurn','eld','tc'),R(r'spacex|starship|\bcohete|\bnasa\b|\bESA\b|\bla luna\b|\bmarte\b|v[ií]a l[aá]ctea|astr[oó]nom|exoplaneta|asteroide|galaxia')),
 ('salud',('eurn','eld'),R(r'alzheimer|c[aá]ncer|vacuna|\bvirus\b|hospital|sanidad|medicament|salud mental|sanitari')),
 ('tecnologia',('eurn','eld'),R(r'inteligencia artificial|\bIA\b|ciberataque|\bchips?\b|redes sociales|\bgoogle\b|\bapple\b|openai')),
 ('economia',('eurn','eld'),R(r'inflaci|\bbolsas?\b|hipoteca|vivienda|\bBCE\b|desempleo|aranceles|salario|pensiones|presupuestos')),
 ('videojuegos',('tc','eurn','eld'),R(r'videojuego|hollywood|pel[ií]cula|\bcine\b|eastwood|subt[ií]tulos|grand theft'))]
def portada(vivo,hoy):
    for o in vivo:
        for k,q,x in AMPLIA:
            if o['s'] in q and k not in o['k'] and x.search(o['t']):
                o['k'].append(k); o['g']=(o['g']+[n for n,y in G.get(k,[]) if n not in o['g'] and y.search(o['t'])])[:4]
        for q in('im','ev','kn'): o.pop(q,None)
        if conocimiento(o): o['kn']=1
    L=[o for o in vivo if 'kn' not in o and (hoy-fecha(o)).total_seconds()<4*86400 and o['s'] not in('arx','boe','boetc')]
    for o in L: o['im']=importancia(o)
    for x in suceso(L):
        for o in x: o['ev']=x[0]['i']
G['verificacion']=[('Política',R(r'\bPP\b|PSOE|\bVox\b|Podemos|Sumar|gobierno|ministr|s[aá]nchez|feij|abascal|trump|elecci|asesor|diputad|presupuest')),('Salud',R(r'salud|virus|vacun|c[aá]ncer|medic|aliment|enferm')),('Imágenes falsas',R(r'v[ií]deo|imagen|foto|inteligencia artificial|\bIA\b')),('Migración',R(r'migra|marroqu|extranjer|musulm')),('Clima',R(r'clim[aá]|\bDANA\b|incendio|lluvia|meteorol'))]
FRAUDE=R(r'\btimo|\bestafa|fraud|phishing|suplant|ciberdelin|enga[nñ]|entidades no registradas|robar tus datos')
PSI=R(r'psicol|ansiedad|estr[eé]s|depresi|emocion|soledad|salud mental|bienestar|mente\b|h[aá]bito|v[ií]nculos|dependencia|autoestima|terapia|adolescen')
G_ESP=R(r'planeta|galaxi|estrella|asteroide|cometa|\bluna\b|\bmarte\b|\bNASA\b|\bESA\b|c[uú]mulo|voyager|sonda|cosmo')
OFERTA=R(r'\boferta|rebaja|chollo|descuento|mediamarkt|black friday|a precio|\bpcgdu|compras?-')
EN=re.compile(r"\b(the|of|and|how|why|with|to|is|are|what|for|in)\b",re.I); ES=re.compile(r"\b(el|la|los|las|de|que|en|y|por|para|una?|del|con)\b",re.I)
ident=lambda u:hashlib.sha1(u.encode()).hexdigest()[:10]
from html.parser import HTMLParser
class Arbol(HTMLParser):
    """HTML -> árbol [etiqueta,[hijos],enlace?] con pocas etiquetas permitidas. La app lo pinta sin interpretar HTML."""
    OK={'p':'p','h1':'h3','h2':'h3','h3':'h3','h4':'h4','ul':'ul','ol':'ol','li':'li','strong':'strong','b':'strong','em':'em','i':'em','a':'a','blockquote':'blockquote','table':'table','tr':'tr','td':'td','th':'th'}
    NO={'script','style','figure','figcaption','svg','nav','button','iframe','section','time','video','audio','form','noscript','picture'}
    VACIO={'img','br','hr','input','source','meta','link','path','circle','rect','wbr','use'}
    def __init__(s,base): super().__init__(convert_charrefs=True); s.r=['raiz',[]]; s.pila=[('raiz',s.r)]; s.no=0; s.base=base
    def handle_starttag(s,t,at):
        at=dict(at)
        if t in s.NO: s.no+=1; return
        if s.no: return
        if t=='br': s.pila[-1][1][1].append(' ')
        if t in s.VACIO: return
        if t=='div' and 'field__label' in (at.get('class') or ''): t2='h3'
        else: t2=s.OK.get(t)
        n=s.pila[-1][1]
        if t2:
            n=[t2,[]]; h=(at.get('href') or '').strip()
            if t2=='a':
                if h.startswith('/'): h=s.base+h
                n.append(h if h.startswith('https://') else '')
            s.pila[-1][1][1].append(n)
        s.pila.append((t,n))
    def handle_endtag(s,t):
        if t in s.NO: s.no=max(0,s.no-1); return
        if s.no or t in s.VACIO: return
        for i in range(len(s.pila)-1,0,-1):
            if s.pila[i][0]==t: del s.pila[i:]; break
    def handle_data(s,d):
        if not s.no: s.pila[-1][1][1].append(re.sub(r'\s+',' ',d))
def txt(n): return n if isinstance(n,str) else ''.join(map(txt,n[1]))
BLO={'p','h3','h4','ul','ol','blockquote','table'}
def arbol(h,base):
    a=Arbol(base); a.feed(h); a.close(); out=[]
    def limpia(n):
        n[1]=[c if isinstance(c,str) or (limpia(c) or txt(c).strip()) else ' '*bool(txt(c)) for c in n[1]]
    limpia(a.r)
    for c in a.r[1]:
        if isinstance(c,str) or c[0] not in BLO:
            if not txt(c).strip() and not(out and out[-1][0]=='suelto'): continue
            if out and out[-1][0]=='suelto': out[-1][1].append(c)
            else: out.append(['suelto',[c]])
        else: out.append(c)
    for n in out:
        if n[0]=='suelto': n[0]='p'
    return [n for n in out if txt(n).strip()]
def corto(t,m=320):
    t=re.sub(r'\s+',' ',html.unescape(t)).strip()
    return t if len(t)<=m else t[:m].rsplit(' ',1)[0].rstrip(' ,;:.')+'…'
def resumen(s,v):
    if s=='tc': return corto(v.get('summary',''),600)
    d=v.get('description') or v.get('summary' if s=='eustat' else '') or ''
    if s=='arx': return corto(d.split('Abstract:',1)[-1],3000)
    if s in('xat','3dj','esp'):
        return corto(next((txt(n) for n in arbol(d,'') if n[0]=='p' and len(txt(n).strip())>80),''))
    if s in('inc','boe','whc') or 'APOD' in d[:200]: return ''
    if s in('maldita','timo'): return corto(next((txt(n) for n in arbol(d,'') if n[0]=='p' and len(txt(n).strip())>80 and not re.match(r'\s*(@|/\*|📲|En Twitter)|.*canal de WhatsApp',txt(n))),''))
    if s=='plosmh': return re.sub(r'\s+',' ',' '.join(txt(n) for n in arbol(v.get('content',''),'') if not txt(n).startswith('by '))).strip()
    if s=='boetc': return re.sub(r'\s+',' ',v['title']).strip()
    if s=='eld': d=' '.join(re.findall(r'(?s)<p class="subtitle">(.*?)</p>',d)[:2]) or next(iter(re.findall(r'(?s)<p class="article-text">(.*?)</p>',d)),'')
    if s=='infocop': d=re.sub(r'(?s)\(\W*\)\W*(?=</p>)|<p>La entrada .*','',d.replace('&#8230;','…'))
    if s=='ce': d=re.sub(r'^\s*European Commission .{0,80}?\d{1,2} \w{3} \d{4}\s*','',re.sub(r'\s+',' ',d))
    return corto(re.sub(r'\s*\[…\]|\s*\[&#8230;\]','…',re.sub('<[^>]+>',' ',d)),700)
def completo(s,v,l):
    if s=='nasa':
        return [] if 'apod' in l or not v.get('encoded') else arbol(v['encoded'],'/'.join(l.split('/')[:3]))
    if s=='eld':
        d=v.get('description','')
        return [] if 'The Guardian' in d else arbol(re.sub(r'(?s)<div class="subtitles">.*?</div>','',d),'https://www.eldiario.es')
    if s=='gv':
        h=v.get('encoded','')
        if re.search(r'acuerdo (de asociaci|para compartir|de colaboraci)|publicad[oa] originalmente (en|por) (?!<a[^>]*globalvoices)',h): return []   # medios asociados
        h=re.sub(r"(?s)<div[^>]*wp-caption.*?</p>\s*</div>|<p class='originally-published'>.*?</p>|<div class=.text-credits.*|<strong><div.*",'',h)
        return arbol(h,'https://es.globalvoices.org')
    if s=='sinc':
        h=v.get('encoded','')
        b=[m[0] for m in re.finditer(r'(?s)<(p|h[1-4]|ul|ol|blockquote)\b[^>]*>.*?</\1>',h) if 'texto_destacado' not in m[0][:80]]
        n=arbol(''.join(b),'https://www.agenciasinc.es'); r=[]; antes=''
        for x in n:      # los destacados repiten frases del texto
            t=re.sub(r'\W+',' ',txt(x)).strip()
            if len(t)>40 and t in antes: continue
            antes+=' '+t; r.append(x)
        return r
    return []
def pagina_bce(u):
    p=subprocess.run(['curl','-sSfL','-m','30','-A','lector-rss-atenovra/1.0',u],capture_output=True)
    m=re.search(r'(?s)<main.*?</h1>\s*(?:</div>)?(.*?)</main>',p.stdout.decode(errors='replace'))
    if p.returncode or not m: return []
    return arbol(re.split(r'<div class="address-box|<!-- converted',m[1])[0],'https://www.ecb.europa.eu')
def pagina_eso(u):
    p=subprocess.run(['curl','-sSfL','-m','30','-A','lector-rss-atenovra/1.0',u],capture_output=True)
    m=re.search(r'(?s)(<p class="text_intro.*?)(?:<h3[^>]*>\s*(?:Informaci[oó]n adicional|Enlaces|Contactos|M[aá]s informaci)|<div class="pr_)',p.stdout.decode(errors='replace'))
    return [] if p.returncode or not m else arbol(m[1],'https://www.eso.org')
def baja(u):
    p=subprocess.run(['curl','-sSfL','-m','30','--retry','1','-A','lector-rss-atenovra/1.0',u],capture_output=True)
    if p.returncode: raise RuntimeError(p.stderr.decode()[:120])
    if b'<!DOCTYPE' in p.stdout[:2000].upper().replace(b'<!DOCTYPE HTML',b'<!DOCTYPE') : raise RuntimeError('pagina web')
    if b'<html' in p.stdout[:2000].lower(): raise RuntimeError('pagina web')
    x=re.sub(rb'[\x00-\x08\x0b\x0c\x0e-\x1f]|&#(?:x0?[0-8bcef]|x1[0-9a-f]|[0-8]|1[124-9]|2\d|3[01]);',b'',p.stdout,flags=re.I)      # caracteres que el XML no admite
    x=re.sub(rb'&(?!#\d+;|#x[0-9a-f]+;|\w+;)',b'&amp;',x,flags=re.I)
    return E.fromstring(x)
CERROJO=threading.Lock(); SUMARIOS={}
def sumarios():
    """Lee por la API oficial los sumarios del BOE que falten de los últimos 9 días, uno por petición. La conexión con boe.es se corta a ratos:
    se prueba como mucho 4 veces, con 45 s de espera, y lo que quede se recoge al día siguiente. Si la web lo rechaza (403, 429), no se insiste."""
    from zoneinfo import ZoneInfo
    with CERROJO:
        if SUMARIOS: return SUMARIOS
        FI=B+'/datos/boe-dias.json'; leidos=json.load(open(FI)); ya=D.datetime.now(ZoneInfo('Europe/Madrid')); L=[]; mal=0; error=None
        dias=[ya.date()-D.timedelta(i) for i in range(0 if ya.hour>=8 else 1,10)]      # el del día sale hacia las 7:30
        for d in [x for x in dias if x.weekday()!=6 and str(x) not in leidos]:
            hecho=False
            while mal<4 and not hecho:
                p=subprocess.run(['curl','-sSf','-m','30','-H','Accept: application/xml','-A','lector-rss-atenovra/1.0',BOE+d.strftime('%Y%m%d')],capture_output=True); e=p.stderr.decode()[:120]
                if not p.returncode:
                    try: L.append((d,E.fromstring(p.stdout))); hecho=True
                    except E.ParseError as x: mal=9; error=x
                elif 'error: 404' in e:
                    if d==ya.date(): break      # todavía no ha salido
                    hecho=True      # ese día no hubo BOE
                else:
                    error=e; mal=9 if 'error: 4' in e else mal+1
                    if mal<4: time.sleep(45)
            if hecho: leidos.append(str(d)); time.sleep(2)
            if mal>=4: break
        SUMARIOS.update(L=L,error=None if L else error,leidos=sorted(leidos)[-30:]); return SUMARIOS
def lee_boe(s,k):
    q=sumarios(); r=[]
    if q['error']: raise RuntimeError(str(q['error']))
    from zoneinfo import ZoneInfo
    for d,x in q['L']:
        for sec in x.iter('seccion'):
            tc=sec.get('codigo')=='T' or 'Tribunal Constitucional' in sec.get('nombre','')
            if not(tc if s=='boetc' else sec.get('codigo')=='1'): continue
            for i in sec.iter('item'):
                t=re.sub(r'\s+',' ',i.findtext('titulo') or '').strip(); l=(i.findtext('url_html') or '').strip()
                if not t or not l.startswith('https://www.boe.es/'): continue
                o=clasifica(s,k,corto(t,230),l,D.datetime(d.year,d.month,d.day,tzinfo=ZoneInfo('Europe/Madrid')),''); o['i']=ident(l); o['r']=t if s=='boetc' else ''; r.append(o)
    return r      # puede venir vacío: no todos los días hay sentencias
def lee(f):
    s,u,k=f; r=[]
    if s in('boe','boetc'): return lee_boe(s,k)
    for x in baja(u).iter():
        if x.tag.split('}')[-1] not in('item','entry'): continue
        v={}
        for c in x:
            n=c.tag.split('}')[-1]
            if n=='Title': n='title'      # la CNMV lo escribe en mayúscula
            if n=='link' and c.get('href'):
                if c.get('rel','alternate')=='alternate': v['link']=c.get('href')
            elif n not in v: v[n]=''.join(c.itertext())
        t=re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>','',v.get('title','')))).strip(); l=v.get('link','').strip()
        if s=='pj': l=l.replace('http://','https://').replace(' ','%20')
        if s in('boe','boetc'):
            if t=='Sumario': continue
            v['title']=t; t=corto(t,230)
        if s=='eld':
            sec=l.split('/')[3]; k=ELD.get(sec)
            if not k or '_1_' not in l or AGENCIA.search(v.get('creator','').strip()): continue
        if not t or not l.startswith('https://') or v.get('announce_type','new')!='new' or OFERTA.search(t) or '/seleccion/' in l or 'Retracted' in t: continue
        if s=='ce' and re.match(r'Daily News|Noticias diarias|Factsheet|Ficha|Agenda',t): continue
        if s=='cnmv': l+='#'+v.get('guid','').strip()      # todas sus notas comparten dirección
        d=v.get('pubDate') or v.get('published'); d=D.datetime.fromisoformat(d.strip().replace('Z','+00:00')) if re.match(r'\d{4}-',d.strip()) else parsedate_to_datetime(d)
        if d.tzinfo is None: d=d.replace(hour=d.hour or 12,tzinfo=D.timezone.utc)
        if s=='sinc':
            if not re.match(r'SINC$|[A-ZÁÉÍÓÚ][a-záéíóúñ]+ .*[a-záéíóúñ]',v.get('author','')) or re.search(r'Europa Press|Science Media|The Conversation',v.get('author','')): continue   # otras agencias: no son CC BY
            arq=re.search(r'arqueol|yacimiento|fortificaci|romano|prehist|neandert|medieval|siglo [XVI]+|historia de',t+' '+(v.get('description') or ''),re.I)
            k={'Salud':['salud','ciencia'],'Tecnología':['tecnologia','ciencia'],'Sociedad':['sociedad','ciencia']}.get(v.get('category'),['ciencia'])+(['historia'] if arq else [])
        o=clasifica(s,k,t,l,d,re.sub('<[^>]+>',' ',v.get('description') or '')); o['i']=ident(l); o['r']=resumen(s,v)
        au=[re.sub(r'\s+',' ',''.join(next((e.itertext() for e in c if e.tag.split('}')[-1]=='name'),c.itertext()))).strip() for c in x if c.tag.split('}')[-1] in('author','creator')]
        if s=='gv': au=re.findall(r'>([^<]+)</a>',next(iter(re.findall(r"(?s)>Escrito[^<]*</span>(.*?)</div>",v.get('encoded',''))),'')) or ['Global Voices']
        if s in('pj','whc','eustat'): au=[]
        o['_a']='; '.join(html.unescape(a) for a in au if a and not a.startswith('http'))[:600]
        if s in TEXTO: o['_c']=completo(s,v,l)
        r.append(o)
    if not r: raise RuntimeError('canal vacío')
    if s=='eld': r.sort(key=lambda o:o['d'],reverse=True)      # su canal no viene ordenado
    return r[:TOPE.get(s,99)]
def clasifica(s,k,t,l,d,texto):
    sec=l.split('/')[3] if l.count('/')>3 else ''; k=list(k or XAT.get(sec,['tecnologia'])); x=t+' '+sec.replace('-',' ')
    if s in('inc','timo'): g=['Estafas']
    elif s=='arx': g=['Robots']
    else:
        if s=='tc' and PSI.search(t): k.append('psicologia')
        if s=='sinc' and PSI.search(t): k.append('psicologia')
        if s=='sinc' and G_ESP.search(t): k.append('espacio')
        if s in('maldita','bdecb','cnmv') and FRAUDE.search(t):
            k+=[q for q in('actualidad','economia','tecnologia') if q not in k and (s=='maldita' or q!='tecnologia')]
        if s=='xat' and re.search(r'espa[nñ]a|terremoto',t,re.I) and 'actualidad' not in k: k.append('actualidad')
        if s=='tc' and k[:2]==['actualidad','sociedad'] and G['sociedad'][0][1].search(t): k.remove('actualidad')
        g=[]
        if 'videojuegos' in k and s in('3dj','xat'):
            g=[n for n,r in PLAT if r.search(x)]
            if not g and MULTI.search(t+l): g=['PlayStation','Xbox']
            if not g and '/juegos/' in l: g=[n for n,r in PLAT if len(r.findall(texto))>1]
        for q in k: g+=[n for n,r in G.get(q,[]) if n not in g and r.search(x)]
        if s in('maldita','bdecb','cnmv') and FRAUDE.search(t): g.insert(0,'Estafas')
        if s=='esp' and not g: g=['Cine y series']
    o=dict(k=k,g=g[:4],s=s,d=d.astimezone(D.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'),t=t,u=l)
    if s in('iee','arx','nasa','bce','efsa','apa','aps','plosmh','eustat','whc') or len(EN.findall(t))>len(ES.findall(t)): o['en']=1
    if s=='arx': o['pre']=1
    return o
def motivo(e):
    """El error, dicho en claro para el panel de fuentes."""
    e=str(e); m=re.search(r'error: (\d{3})',e)
    if m: return {'403':'La web rechaza la lectura automática (error 403)','404':'El canal ya no está en esa dirección (error 404)','429':'La web pide que se consulte menos (error 429)'}.get(m[1],f'La web ha respondido con un error ({m[1]})')
    if 'timed out' in e.lower() or 'timeout' in e.lower(): return 'La web ha tardado demasiado en responder'
    if 'resolve' in e.lower() or 'connect' in e.lower(): return 'No se ha podido conectar con la web'
    if 'pagina web' in e: return 'La web ha devuelto otra página en lugar del canal: puede ser un bloqueo temporal'
    if 'vacío' in e: return 'El canal responde, pero no trae ninguna noticia'
    return 'El canal ha llegado con un formato que no se puede leer'
# Recogida rápida: solo los canales que cambian durante el día. INCIBE (bloquea si se lee a menudo), el BOE y las fuentes de pocas novedades se quedan para la de cada mañana.
RAPIDAS=('xat','3dj','esp','eld','eurn','ce','gv','sinc','maldita','timo','nasa','bce','iee')
def main(solo=None):
    ant=json.load(open(OUT,encoding='utf8'))['noticias']; todo={o['u']:o for o in ant}; mal=[]
    with ThreadPoolExecutor(8) as ex: fut=[(f,ex.submit(lee,f)) for f in F if not solo or f[0] in solo]
    TX=B+'/web/textos'; os.makedirs(TX,exist_ok=True); previos={}
    for f in os.listdir(TX): previos.update(json.load(open(f'{TX}/{f}',encoding='utf8')))
    nuevas=0; EST=B+'/web/estado.json'; est=json.load(open(EST,encoding='utf8')) if os.path.exists(EST) else {'canales':{}}; ahora=D.datetime.now(D.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'); canales=dict(est['canales']) if solo else {}; vistos=set(); textos={}
    for f,q in fut:
        try: r=q.result()
        except Exception as e:
            mal.append(f'{f[1]}: {e}'); a=est['canales'].get(f[1],{}); canales[f[1]]={**a,'s':f[0],'ok':0,'error':motivo(e),'desde':a.get('desde') if a.get('ok')==0 else ahora}; continue
        canales[f[1]]={'s':f[0],'ok':1,'bien':ahora,'n':len(r),'ult':max([o['d'] for o in r] or [o['d'] for o in ant if o['s']==f[0]] or [ahora])}
        for o in r:
            v=todo.get(o['u'])
            if v is None: todo[o['u']]=o; nuevas+=1
            elif o['u'] in vistos: v['k']+=[k for k in o['k'] if k not in v['k']]; v['g']=(v['g']+[g for g in o['g'] if g not in v['g']])[:4]
            else: v['t']=o['t']; v['d']=o['d']   # conserva la clasificación anterior
            v=todo[o['u']]; v['i']=o['i']; v['r']=o['r']; c=o.pop('_c',None); a=o.pop('_a','')
            if a: v['a']=a
            if c: textos[o['i']]=c
            vistos.add(o['u'])
    for m in mal: print('FALLO',m)
    json.dump({'fecha':est.get('fecha',ahora) if solo else ahora,'canales':canales},open(EST,'w',encoding='utf8'),ensure_ascii=False,indent=0)
    if len(mal)>len(fut)//2: sys.exit('Demasiados canales han fallado: no se actualiza.')
    hoy=D.datetime.now(D.timezone.utc)
    vivo=[o for o in todo.values() if (hoy-D.datetime.fromisoformat((o['d'] if len(o['d'])>10 else o['d']+'T00:00Z').replace('Z','+00:00'))).days<=(DIAS_CON if conocimiento(o) else DIAS.get(o['s'],45))]
    vivo.sort(key=lambda o:o['d'],reverse=True); cuenta={}; q=[]
    for o in vivo:
        if conocimiento(o):
            cuenta[o['s']]=cuenta.get(o['s'],0)+1
            if cuenta[o['s']]>TOPE_CON: continue
        q.append(o)
    vivo=q; portada(vivo,hoy)
    for o in vivo:
        o.setdefault('i',ident(o['u'])); i=o['i']
        if i in textos: continue
        if i in previos: textos[i]=previos[i]
        elif o['s']=='bce' and '/press/pr/' in o['u'] and o['u'].endswith('.html'):
            c=pagina_bce(o['u']); time.sleep(.5)
            if c: textos[i]=c
        elif o['s']=='eso':
            c=pagina_eso(o['u']); time.sleep(.5)
            if c: textos[i]=c
    for o in vivo:
        o.pop('c',None); o.pop('x',None); o['s']=='inc' and o.pop('a',None)
        if o['s'] not in TEXTO: textos.pop(o['i'],None)
        if o['s'] not in TEXTO|ENTRADILLA: o.pop('r',None)      # solo titular y enlace
        if o['i'] in textos: o['c']=1
    ids={o['i'] for o in vivo}; textos={i:c for i,c in textos.items() if i in ids}
    for h in '0123456789abcdef': json.dump({i:c for i,c in sorted(textos.items()) if i[0]==h},open(f'{TX}/{h}.json','w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
    print(sum(1 for o in vivo if o.get('c')),'completas,',sum(1 for o in vivo if o.get('r') and not o.get('c')),'con resumen,',sum(1 for o in vivo if not o.get('r') and not o.get('c')),'solo titular;',sum(os.path.getsize(f'{TX}/{f}') for f in os.listdir(TX))//1024,'KB')
    json.dump({'fecha':hoy.strftime('%Y-%m-%dT%H:%MZ'),'noticias':vivo},open(OUT,'w',encoding='utf8'),ensure_ascii=False,indent=0)
    if SUMARIOS: json.dump(SUMARIOS['leidos'],open(B+'/datos/boe-dias.json','w'))      # solo cuando ya está guardado
    from collections import Counter
    print(len(vivo),'noticias,',nuevas,'nuevas,',len(mal),'canales con fallo'); print(dict(Counter(k for o in vivo for k in o['k'])))
if __name__=='__main__': main(RAPIDAS if '--rapido' in sys.argv else None)

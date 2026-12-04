from pathlib import Path
import json,threading,http.server,urllib.parse,urllib.request,urllib.error,fnmatch
from html.parser import HTMLParser
import argparse
parser=argparse.ArgumentParser(description='Loopback-only restored production HTTP rehearsal')
parser.add_argument('restored_root');args=parser.parse_args()
root=(Path(args.restored_root)/'app').resolve();config=json.loads((root/'staticwebapp.config.json').read_text())
class Handler(http.server.SimpleHTTPRequestHandler):
 def __init__(self,*a,**kw):super().__init__(*a,directory=str(root),**kw)
 def do_GET(self):
  path=urllib.parse.urlsplit(self.path).path
  for rule in config['routes']:
   if 'redirect' in rule and fnmatch.fnmatchcase(path,rule['route']):
    self.send_response(rule['statusCode']);self.send_header('Location',rule['redirect']);self.end_headers();return
  super().do_GET()
 def end_headers(self):
  for k,v in config['globalHeaders'].items():self.send_header(k,v)
  super().end_headers()
 def log_message(self,*a):pass
class Parser(HTMLParser):
 def __init__(self):super().__init__();self.ids=set();self.links=[];self.assets=[]
 def handle_starttag(self,t,attrs):
  a=dict(attrs)
  if 'id' in a:self.ids.add(a['id'])
  if t=='a' and 'href' in a:self.links.append(a['href'])
  if t in ['img','script','source'] and 'src' in a:self.assets.append(a['src'])
  if t=='link' and a.get('rel') in ['stylesheet','icon','preload','modulepreload'] and 'href' in a:self.assets.append(a['href'])
docs={};targets=set();assets=set();anchors=0
for p in root.rglob('*.html'):
 q=Parser();q.feed(p.read_text());docs[p]=q
for p,q in docs.items():
 route='/'+p.relative_to(root).as_posix().removesuffix('index.html')
 for href in q.links:
  u=urllib.parse.urlsplit(urllib.parse.urljoin('https://lockwooditsolutions.com'+route,href))
  if u.scheme not in ['http','https'] or u.hostname not in ['lockwooditsolutions.com','www.lockwooditsolutions.com']:continue
  targets.add(u.path);target=root/u.path.lstrip('/')
  if target.is_dir():target=target/'index.html'
  assert target.is_file(),href
  if u.fragment:assert urllib.parse.unquote(u.fragment) in docs[target].ids;anchors+=1
 for href in q.assets:
  u=urllib.parse.urlsplit(urllib.parse.urljoin('https://lockwooditsolutions.com'+route,href))
  if u.hostname=='lockwooditsolutions.com':assets.add(u.path)
urllib.request.install_opener(urllib.request.build_opener(urllib.request.ProxyHandler({})))
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();base=f'http://127.0.0.1:{server.server_port}'
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a,**kw):return None
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect)
redirects=0
try:
 for path in targets|assets:
  with urllib.request.urlopen(base+path,timeout=10) as r:assert r.status==200; r.read()
 for rule in config['routes']:
  if 'redirect' not in rule:continue
  path=rule['route'].replace('*','restore-check')
  try:opener.open(base+path,timeout=10);raise AssertionError('Expected redirect')
  except urllib.error.HTTPError as e:assert e.code==rule['statusCode'] and e.headers['Location']==rule['redirect']
  with urllib.request.urlopen(base+path,timeout=10) as r:assert r.status==200; r.read()
  redirects+=1
 with urllib.request.urlopen(base+'/',timeout=10) as r:
  for k,v in config['globalHeaders'].items():assert r.headers[k]==v
  r.read()
 try:urllib.request.urlopen(base+'/nonexistent-restore-check',timeout=10);raise AssertionError('Expected 404')
 except urllib.error.HTTPError as e:assert e.code==404; e.read()
 print(json.dumps({'restoredPages':len(docs),'httpPageTargets':len(targets),'httpAssetTargets':len(assets),'anchorReferences':anchors,'redirectRulesRehearsed':redirects,'headers':'matched restored config in local harness','missingRoute':404,'allPassed':True},indent=2))
finally:server.shutdown();server.server_close();thread.join()

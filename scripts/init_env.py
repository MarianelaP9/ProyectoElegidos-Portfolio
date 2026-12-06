"""Generate independent local credentials; never overwrite an existing environment."""
from pathlib import Path
import argparse,secrets,re
root=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser()
p.add_argument('--name',default='elegidos-portfolio')
p.add_argument('--frontend-port',type=int,default=5190)
p.add_argument('--backend-port',type=int,default=8090)
p.add_argument('--mailpit-port',type=int,default=8028)
p.add_argument('--student-domain',default='campus.example.test')
args=p.parse_args()
if not re.fullmatch(r'elegidos-[a-z0-9-]{1,42}',args.name):p.error('Use an independent elegidos-* project name.')
if not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?',args.student_domain) or '.' not in args.student_domain:p.error('Invalid academic domain.')
if len({args.frontend_port,args.backend_port,args.mailpit_port})!=3 or not all(1024<=n<=65535 for n in (args.frontend_port,args.backend_port,args.mailpit_port)):p.error('Choose distinct unprivileged ports.')
path=root/'.env'
if path.exists():print('Existing .env preserved; no credentials changed.');raise SystemExit(0)
values=dict(line.split('=',1) for line in (root/'.env.example').read_text(encoding='utf8').splitlines() if line and not line.startswith('#') and '=' in line)
values.update(COMPOSE_PROJECT_NAME=args.name,POSTGRES_DB=args.name.replace('-','_'),FRONTEND_PORT=str(args.frontend_port),BACKEND_PORT=str(args.backend_port),MAILPIT_PORT=str(args.mailpit_port),STUDENT_EMAIL_DOMAIN=args.student_domain,DEMO_STUDENT_EMAIL='estudiante@'+args.student_domain,URL_PLATAFORMA='http://localhost:'+str(args.frontend_port),DJANGO_SESSION_COOKIE_NAME=args.name.replace('-','_')+'_session',DJANGO_CSRF_COOKIE_NAME=args.name.replace('-','_')+'_csrf',DJANGO_CSRF_TRUSTED_ORIGINS=','.join('http://'+host+':'+str(port) for host in ('localhost','127.0.0.1') for port in (args.frontend_port,args.backend_port)))
for name in ('DJANGO_SECRET_KEY','POSTGRES_PASSWORD','DEMO_ADMIN_PASSWORD','DEMO_STUDENT_PASSWORD','DEMO_CLIENT_PASSWORD','DEMO_ENTREPRENEUR_PASSWORD'):values[name]=secrets.token_urlsafe(48 if name=='DJANGO_SECRET_KEY' else 24)
with path.open('x',encoding='utf8',newline='\n') as stream:stream.write('\n'.join(k+'='+v for k,v in values.items())+'\n')
try:path.chmod(0o600)
except OSError:pass
print('Created ignored local .env; credentials were not printed.')

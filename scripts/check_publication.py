"""Fail on runtime files or exact local secrets in a reviewed export; never print values."""
from pathlib import Path
import argparse
p=argparse.ArgumentParser()
p.add_argument('--tree',type=Path,required=True)
p.add_argument('--env-file',type=Path,required=True)
a=p.parse_args()
keys={'DJANGO_SECRET_KEY','POSTGRES_PASSWORD','DEMO_ADMIN_PASSWORD','DEMO_STUDENT_PASSWORD','DEMO_CLIENT_PASSWORD','DEMO_ENTREPRENEUR_PASSWORD'}
values=[]
for line in a.env_file.read_text(encoding='utf-8-sig').splitlines():
    if '=' in line:
        key,value=line.split('=',1)
        if key in keys and len(value)>=20 and value!='GENERATE_WITH_INIT_ENV': values.append(value.encode())
if len(values)!=len(keys): raise SystemExit('Expected six independently generated local secrets.')
failures=[]; count=0
for path in a.tree.rglob('*'):
    if not path.is_file(): continue
    relative=path.relative_to(a.tree)
    forbidden=path.name=='.env' or (path.name.startswith('.env.') and path.name not in {'.env.example','.env.prod.example'}) or bool(set(relative.parts)&{'.git','node_modules','__pycache__','backups','test-results','playwright-report'}) or path.suffix.lower() in {'.key','.pem','.p12','.pfx','.dump','.sql','.sqlite3','.log'}
    if forbidden: failures.append(str(relative)+' (runtime/private file)')
    if any(value in path.read_bytes() for value in values): failures.append(str(relative)+' (local secret)')
    count+=1
if failures: raise SystemExit('Publication gate failed: '+', '.join(failures))
print(f'Publication gate passed: {count} files; no runtime files or exact local secrets.')

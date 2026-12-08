"""Static call inventory: syntax, not proof that a child runs or is attested."""
import ast
from pathlib import Path
spawn = {'Popen', 'run', 'check_output', 'check_call', 'call', 'Process', 'create_subprocess_exec', 'create_subprocess_shell'}
readers = {'readline', 'communicate', 'wait', 'join', 'read'}
for p in sorted(Path('tests').rglob('*.py')):
    tree = ast.parse(p.read_text())
    rows=[]
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f=n.func
            name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ''
            if name in spawn and (name == 'Process' or (isinstance(f,ast.Attribute) and ast.unparse(f.value) in ('subprocess','asyncio','multiprocessing','mp'))):
                rows.append((n.lineno,'SPAWN',ast.unparse(n)[:220]))
            elif name in readers and isinstance(f,ast.Attribute):
                rows.append((n.lineno,'READER',ast.unparse(n)[:220]))
    if any(kind == 'SPAWN' for _,kind,_ in rows):
        print('\n'+str(p))
        for line,kind,call in sorted(rows): print(f'{line}: {kind}: {call}')

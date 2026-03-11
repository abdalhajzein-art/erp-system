import os
import re

imports = set()

pattern = re.compile(r'^\s*(?:from|import)\s+([a-zA-Z0-9_\.]+)')

for root, dirs, files in os.walk('.'):
    for file in files:
        if file.endswith('.py'):
            path = os.path.join(root, file)
            with open(path, 'r', errors='ignore') as f:
                for line in f:
                    match = pattern.match(line)
                    if match:
                        module = match.group(1).split('.')[0]
                        imports.add(module)

print("المكتبات المستخدمة في المشروع:")
for m in sorted(imports):
    print(m)

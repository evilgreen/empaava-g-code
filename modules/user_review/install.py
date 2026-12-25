import json,hashlib,shutil
from pathlib import Path
from datetime import datetime
root=Path.cwd().resolve();package=Path(__file__).resolve().parent
if not (root/"scripts/avatar.sh").is_file():raise SystemExit("Run from EmpaAva_System root")
def digest(b):return hashlib.sha256(b).hexdigest()
planned=[]
for item in json.loads((package/"manifest.json").read_text()):
    target=root/item["path"];source=package/"payload"/item["path"]
    if not target.resolve().is_relative_to(root):raise SystemExit("Invalid destination")
    data=source.read_bytes()
    if digest(data)!=item["sha256"]:raise SystemExit("Damaged payload")
    if target.exists():
        old=target.read_bytes()
        if old==data:continue
        if digest(old.replace(b"\r\n",b"\n").rstrip(b"\n")) not in item["allowed"]:raise SystemExit("Newer/unknown edits; nothing changed: "+str(target))
    else:old=None
    if target.suffix==".py":compile(data.decode(),str(target),"exec")
    planned.append((target,data,old))
backup=root/"runtime/backups/booth_two_sites"/datetime.now().strftime("%Y%m%d_%H%M%S_%f")
backup.mkdir(parents=True)
for target,data,old in planned:
    if old is not None:
        saved=backup/target.relative_to(root);saved.parent.mkdir(parents=True,exist_ok=True);saved.write_bytes(old)
try:
    for target,data,old in planned:
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
except Exception:
    for target,data,old in planned:
        if old is None:target.unlink(missing_ok=True)
        else:target.write_bytes(old)
    raise
print("Installed two independent analysis websites. Backup:",backup)
print("A: bash scripts/start_booth_original_analysis.sh -> http://localhost:7862")
print("B: bash scripts/start_booth_corrected_analysis.sh -> http://localhost:7863")

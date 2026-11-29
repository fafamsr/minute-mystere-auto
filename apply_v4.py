#!/usr/bin/env python3
from pathlib import Path
import re
g=Path("generate_script.py")
w=Path(".github/workflows/generate-video.yml")
if not g.exists() or not w.exists():
    raise SystemExit("Placez apply_v4.py à la racine du dépôt.")
s=g.read_text(encoding="utf-8")
old='final_script=script+"\\n\\nUne minute pour découvrir l’incroyable.\\nBienvenue dans Minute Mystère."'
lines = [
'    sentences = re.split(r"(?<=[.!?…])\\s+", script.strip())',
'    if len(sentences) < 2:',
'        raise ValueError("Script trop court pour séparer accroche et narration")',
'    hook = sentences[0].strip()',
'    body = " ".join(sentences[1:]).strip()',
'    final_script = hook + "\\n\\nUne minute pour découvrir l’incroyable.\\n\\n" + body + "\\n\\nBienvenue dans Minute Mystère."'
]
if old not in s:
    raise SystemExit("Structure générateur inattendue : aucun changement appliqué.")
s=s.replace(old, "\\n".join(lines), 1)
s=s.replace('"generator_version":"2.1"', '"generator_version":"4.0"')
s=s.replace('"editorial_note":"Génération assistée par modèle; les sources doivent être relues avant publication."',
'"editorial_note":"Génération assistée par modèle; vérification humaine nécessaire.", "brand_layout":"hook_signature_story_welcome", "fact_check_status":"human_review_required"')
g.write_text(s,encoding="utf-8")
y=w.read_text(encoding="utf-8")
y2,n=re.subn(r'cron:\s*"0 8 \* \* \*"', 'cron: "0 8,17 * * *"', y, count=1)
if n!=1:
    raise SystemExit("Cron attendu introuvable; vérifiez le workflow.")
w.write_text(y2,encoding="utf-8")
print("V4 appliquée.")

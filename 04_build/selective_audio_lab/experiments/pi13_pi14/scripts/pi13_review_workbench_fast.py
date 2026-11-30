#!/usr/bin/env python3
"""Local, offline human-listening workbench for HESYCHIA's archived corpus.

Requires explicit human choices; never auto-approves audio. Non-network audio
is served only from an allowlisted corpus PCM directory, after SHA-256 check.
Different reviewer IDs use separate, blind review files.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import html
import json
import os
import re
import tempfile
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

DECISIONS = ('eligible', 'restricted', 'reject')
PURITY = ('isolated', 'minor_contamination', 'mixed', 'undetermined')
YESNO = ('yes', 'no', 'unsure')
DRAFT_CHOICES = {'main_event_audible': YESNO, 'purity_judgement': PURITY,
                 'speech_present': YESNO, 'alarm_present': YESNO}
FIELDS = ('asset_id', 'reviewer_id', 'review_date_utc', 'review_decision',
          'purity_judgement', 'main_event_audible', 'secondary_events',
          'speech_present', 'alarm_present', 'review_notes', 'pcm_sha256')

def digest(path: Path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def load_manifest(path: Path):
    with path.open(newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        needed = {'asset_id', 'pcm_sha256', 'acoustic_class', 'split'}
        if not reader.fieldnames or not needed.issubset(reader.fieldnames):
            raise ValueError('Manifest missing required columns: '+repr(needed))
        rows = list(reader)
    if len({r['asset_id'] for r in rows}) != len(rows):
        raise ValueError('Duplicated asset_id in manifest')
    for r in rows:
        if not re.fullmatch(r'[A-Za-z0-9_.-]+', r['asset_id']):
            raise ValueError('Unsafe asset_id: '+r['asset_id'])
        if not re.fullmatch('[0-9a-fA-F]{64}', r['pcm_sha256']):
            raise ValueError('Invalid PCM SHA for: '+r['asset_id'])
    return rows

def load_reviews(path: Path, reviewer: str, assets: set):
    if not path.exists():
        return {}
    with path.open(newline='', encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    result={}
    for r in rows:
        aid=r.get('asset_id','')
        if aid not in assets or aid in result or r.get('reviewer_id') != reviewer:
            raise ValueError('Invalid or duplicate review record: '+aid)
        result[aid]=r
    return result

def validate_choice(row: dict):
    for field, choices in [('review_decision', DECISIONS),('purity_judgement',PURITY),
         ('main_event_audible',YESNO),('speech_present',YESNO),('alarm_present',YESNO)]:
        if row.get(field) not in choices:
            raise ValueError('Selecciona una respuesta válida en todas las preguntas.')
    if row['review_decision']=='eligible' and (row['purity_judgement']!='isolated' or row['main_event_audible']!='yes'):
        raise ValueError('Para elegir Usar, el sonido esperado debe escucharse y estar limpio.')
    if len(row.get('review_notes','')) > 1500 or len(row.get('secondary_events','')) > 500:
        raise ValueError('El comentario o la lista de otros sonidos es demasiado largo.')

def atomic_reviews_write(path: Path, rows: dict):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.review-',suffix='.csv',dir=path.parent)
    try:
        with os.fdopen(fd,'w',newline='',encoding='utf-8') as f:
            w=csv.DictWriter(f,fieldnames=FIELDS,extrasaction='ignore');w.writeheader()
            for aid in sorted(rows): w.writerow(rows[aid])
            f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def atomic_drafts_write(path: Path, events: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.draft-',suffix='.jsonl',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            for event in events.values():
                f.write(json.dumps(event,ensure_ascii=False)+'\n')
            f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def merge_primary_manifest(manifest: Path, review_path: Path, reviewer: str, output: Path):
    rows=load_manifest(manifest)
    reviews=load_reviews(review_path, reviewer, {r['asset_id'] for r in rows})
    if output.resolve()==manifest.resolve() or output.resolve()==review_path.resolve():
        raise ValueError('Refusing to overwrite source files')
    updated=[]
    for r in rows:
        r=r.copy();v=reviews.get(r['asset_id'])
        if v:
            if r['pcm_sha256'].lower()!=v['pcm_sha256'].lower():
                raise ValueError('PCM SHA changed since review: '+r['asset_id'])
            r.update({k:v[k] for k in FIELDS if k not in ('asset_id','pcm_sha256')})
        updated.append(r)
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(updated[0]),extrasaction='ignore')
        w.writeheader();w.writerows(updated)
    return len(reviews),len(rows)

def combine_double_reviews(paths: list[Path], out: Path):
    if len(paths)!=2: raise ValueError('Exactly two reviewers required')
    all_rows=[];sets=[];reviewers=[]
    for path in paths:
        with path.open(newline='',encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
        reviewers.append({r['reviewer_id'] for r in rows})
        sets.append({r['asset_id'] for r in rows})
        all_rows.append({r['asset_id']:r for r in rows})
    if len(reviewers[0])!=1 or len(reviewers[1])!=1 or reviewers[0]==reviewers[1]:
        raise ValueError('Require two distinct reviewer IDs')
    both=sorted(sets[0] & sets[1])
    if not both: raise ValueError('No shared reviewed assets')
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=('asset_id','reviewer_id','review_decision'))
        w.writeheader()
        for aid in both:
            for data in all_rows:w.writerow({k:data[aid][k] for k in w.fieldnames})
    return {'paired_assets':len(both),'reviewers':[next(iter(x)) for x in reviewers],
            'assets_only_first':len(sets[0]-sets[1]),'assets_only_second':len(sets[1]-sets[0])}

class Workbench:
    def __init__(self,manifest:Path,audio_root:Path,output_dir:Path,reviewer:str, sample_manifest:Path|None=None):
        if not re.fullmatch(r'[A-Za-z0-9_-]{2,60}',reviewer):raise ValueError('Invalid reviewer ID')
        self.manifest=manifest
        self.rows=load_manifest(manifest)
        if sample_manifest is not None:
            sample=load_manifest(sample_manifest)
            original={r['asset_id']:r for r in self.rows}
            for entry in sample:
                aid=entry['asset_id']
                if aid not in original or original[aid]['pcm_sha256'] != entry['pcm_sha256']:
                    raise ValueError('Double-review sample does not match pinned manifest: '+aid)
            ids={r['asset_id'] for r in sample}
            self.rows=[r for r in self.rows if r['asset_id'] in ids]
        self.index={r['asset_id']:r for r in self.rows}
        self.audio_root=audio_root.resolve()
        self.reviewer=reviewer
        self.output=output_dir/f'{reviewer}.csv'
        self.reviews=load_reviews(self.output,reviewer,set(self.index))
        self.manifest_sha256=digest(manifest)
        self._write_lock=threading.RLock()
        self.draft_output=output_dir/f'{reviewer}.drafts.jsonl'
        self.draft_events={}
        self.drafts={}
        if self.draft_output.exists():
            for line in self.draft_output.read_text(encoding='utf-8').splitlines():
                event=json.loads(line)
                self.validate_draft_event(event)
                aid=event['asset_id']
                if (event.get('reviewer_id')!=reviewer or
                    event.get('manifest_sha256')!=self.manifest_sha256 or
                    event.get('pcm_sha256')!=self.index[aid]['pcm_sha256'] or
                    event['event_id'] in self.draft_events):
                    raise ValueError('Invalid partial-review record')
                self.draft_events[event['event_id']]=event
                self.drafts.setdefault(aid,{})[event['field']]=event['value']

    def validate_draft_event(self,event):
        if not isinstance(event,dict):raise ValueError('Respuesta parcial inválida.')
        if not isinstance(event.get('event_id'),str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,100}',event['event_id']):
            raise ValueError('Identificador de respuesta inválido.')
        if not isinstance(event.get('asset_id'),str) or event['asset_id'] not in self.index:
            raise ValueError('El audio seleccionado no está disponible.')
        field=event.get('field');value=event.get('value')
        if not isinstance(field,str) or not isinstance(value,str):
            raise ValueError('Respuesta parcial inválida.')
        if field in DRAFT_CHOICES:
            if value not in DRAFT_CHOICES[field]:raise ValueError('Respuesta parcial inválida.')
        elif field in ('secondary_events','review_notes'):
            if len(value)>(500 if field=='secondary_events' else 1500):
                raise ValueError('El comentario es demasiado largo.')
        else:raise ValueError('Pregunta desconocida.')

    def save_drafts(self,data):
        if not isinstance(data,dict) or data.get('manifest_sha256')!=self.manifest_sha256:
            raise ValueError('La lista de audios cambió. Recarga la página.')
        incoming=data.get('events')
        if not isinstance(incoming,list) or not 1<=len(incoming)<=20:
            raise ValueError('Respuestas parciales inválidas.')
        with self._write_lock:
            events=dict(self.draft_events)
            drafts={aid:dict(row) for aid,row in self.drafts.items()}
            verified=set()
            for item in incoming:
                self.validate_draft_event(item)
                event={k:item[k] for k in ('event_id','asset_id','field','value')}
                previous=events.get(event['event_id'])
                if previous:
                    if any(previous[k]!=event[k] for k in event):
                        raise ValueError('Identificador de respuesta repetido.')
                    continue
                aid=event['asset_id']
                if aid not in verified:self.audio_for(aid);verified.add(aid)
                event.update(reviewer_id=self.reviewer,manifest_sha256=self.manifest_sha256,
                             pcm_sha256=self.index[aid]['pcm_sha256'],
                             received_at_utc=datetime.now(timezone.utc).isoformat())
                events[event['event_id']]=event
                drafts.setdefault(aid,{})[event['field']]=event['value']
            if len(events)!=len(self.draft_events):
                atomic_drafts_write(self.draft_output,events)
                self.draft_events=events;self.drafts=drafts
        return [event['event_id'] for event in incoming]

    def audio_for(self,aid):
        if aid not in self.index: raise KeyError('Unknown asset')
        path=(self.audio_root / (aid+'.wav')).resolve()
        if not path.is_relative_to(self.audio_root) or not path.is_file():
            raise FileNotFoundError('No se encontró el archivo de audio.')
        if digest(path).lower() != self.index[aid]['pcm_sha256'].lower():
            raise ValueError('El archivo de audio cambió y no se puede verificar.')
        return path

    def save(self,data):
        aid=data.get('asset_id','')
        if aid not in self.index:raise ValueError('El audio seleccionado no está disponible.')
        if data.get('manifest_sha256')!=self.manifest_sha256:raise ValueError('La lista de audios cambió. Recarga la página antes de guardar.')
        row={k:str(data.get(k,'')).strip() for k in FIELDS}
        row['asset_id']=aid
        row['reviewer_id']=self.reviewer
        row['pcm_sha256']=self.index[aid]['pcm_sha256']
        row['review_date_utc']=datetime.now(timezone.utc).isoformat()
        validate_choice(row)
        self.audio_for(aid)  # Recorded only if actual PCM is available and matches pinned hash.
        with self._write_lock:
            updated=dict(self.reviews);updated[aid]=row
            atomic_reviews_write(self.output,updated)
            self.reviews=updated
        return row

def page(wb:Workbench,i:int):
    i=max(0,min(len(wb.rows)-1,i));asset=wb.rows[i]
    aid=asset['asset_id'];old=wb.reviews.get(aid,wb.drafts.get(aid,{}))
    def esc(value):return html.escape(str(value),quote=True)
    labels={
        'yes':'Sí','no':'No','unsure':'No estoy seguro',
        'isolated':'Limpio','minor_contamination':'Con un poco de ruido',
        'mixed':'Muy mezclado','undetermined':'No estoy seguro',
    }
    classes={
        'clock_alarm':'alarma','siren':'sirena','rain':'lluvia',
        'wind':'viento','vacuum_cleaner':'aspiradora',
        'chainsaw':'motosierra','speech':'voz',
    }
    questions=[
        ('main_event_audible','¿Se escucha el sonido esperado?','El sonido que buscas aparece indicado arriba.',YESNO),
        ('purity_judgement','¿Qué tan limpio se escucha?','Piensa en cuánto se mezclan otros sonidos.',PURITY),
        ('speech_present','¿Se escucha una voz?','Cuenta cualquier voz, aunque se escuche de fondo.',YESNO),
        ('alarm_present','¿Se escucha una alarma o sirena?','Márcala aunque sea el sonido que esperabas.',YESNO),
    ]
    fields=''.join(f'<input type="hidden" name="{name}" value="{esc(old.get(name,""))}">' for name in [q[0] for q in questions]+['review_decision'])
    panels=[]
    for step,(name,title,help_text,values) in enumerate(questions):
        choices=''.join(
            f'<button type="button" class="answer" data-name="{name}" data-answer="{value}" aria-pressed="{str(old.get(name)==value).lower()}">{esc(labels[value])}</button>'
            for value in values
        )
        grid='answers four' if len(values)==4 else 'answers'
        panels.append(f'<section class="step" id="step-{step}" aria-labelledby="heading-{step}"'+(' hidden' if step else '')+f'><h2 id="heading-{step}" tabindex="-1">{esc(title)}</h2><p class="help">{esc(help_text)}</p><div class="{grid}" role="group" aria-labelledby="heading-{step}">{choices}</div></section>')
    summary_titles=['Sonido esperado','Limpieza','Voz','Alarma o sirena']
    summary=''.join(f'<button type="button" data-step="{step}" aria-label="Cambiar respuesta: {title}"><span>{title}</span><b id="summary-{step}">Sin responder</b></button>' for step,title in enumerate(summary_titles))
    total=len(wb.rows);n=len(wb.reviews)
    remaining=[j for j in list(range(i+1,total))+list(range(i)) if wb.rows[j]['asset_id'] not in wb.reviews]
    config=json.dumps({'nextUrl':('/?i='+str(remaining[0])) if remaining else None,'total':total,'draftKey':f'hesychia-drafts-v1:{wb.reviewer}:{wb.manifest_sha256}'})
    parts={
        'percent':str(round(n/total*100) if total else 0),
        'reviewed':str(n),'total':str(total),'position':str(i+1),
        'class':esc(classes.get(asset['acoustic_class'],'sonido sin descripción')),
        'asset':esc(aid),'manifest':esc(wb.manifest_sha256),
        'fields':fields,'questions':''.join(panels),'summary':summary,
        'dots':''.join(f'<button type="button" class="step-dot" data-step="{j}" aria-label="'+(f'Ir a la pregunta {j+1}' if j<4 else 'Ver el resultado')+f'">{j+1 if j<4 else "✓"}</button>' for j in range(5)),
        'secondary':esc(old.get('secondary_events','')),'notes':esc(old.get('review_notes','')),
        'details_open':'open' if old.get('secondary_events') or old.get('review_notes') else '',
        'previous':str(max(0,i-1)),'next':str(min(total-1,i+1)),
        'previous_hidden':'hidden' if i==0 else '',
        'next_hidden':'hidden' if i==total-1 else '',
        'config':config,
    }
    template=r"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Revisión de audio</title>
<style>
:root{--bg:#eef2f7;--ink:#172333;--muted:#536477;--line:#d5dde7;--brand:#143f6b;--blue:#eaf2fc;--green:#12633f;--red:#913333}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,sans-serif}
main{max-width:740px;margin:22px auto;padding:24px;background:#fff;border-radius:18px;box-shadow:0 8px 32px #182c4610}
header,.audio-meta,.question-nav,nav{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
h1{font-size:22px;line-height:1.3;margin:0}.pill{font-size:14px;font-weight:700;background:var(--blue);padding:7px 11px;border-radius:8px}
.progress{height:6px;background:#e6ebf2;border-radius:9px;overflow:hidden;margin:14px 0 18px}.progress>div{height:100%;width:@@percent@@%;background:var(--brand)}
.audio-meta{font-size:15px}.expected{color:var(--muted)}.expected b{color:var(--brand)}
.intro{color:var(--muted);margin:5px 0 12px;font-size:14px}audio{width:100%;height:48px;display:block}
button,textarea{font:inherit}button{cursor:pointer;touch-action:manipulation}button:disabled{cursor:default;opacity:.5}
button:focus-visible,a:focus-visible,summary:focus-visible,textarea:focus-visible{outline:3px solid #5288c5;outline-offset:3px}
.question-nav{border-top:1px solid #e7ecf2;margin-top:20px;padding-top:16px;color:var(--muted);font-size:14px}
.steps{display:flex;gap:7px}.step-dot{border:1px solid var(--line);border-radius:50%;background:#fff;color:var(--muted);width:34px;height:34px;font-size:14px;font-weight:700}
.step-dot[aria-current="step"]{background:var(--brand);color:white;border-color:var(--brand)}.step-dot.done:not([aria-current]){background:#e6f4ed;color:var(--green);border-color:#bcdacb}
.step{padding:13px 0 4px;min-height:170px;animation:appear .14s ease-out}.step[hidden],[hidden]{display:none!important}
h2{font-size:22px;line-height:1.35;margin:0 0 6px}.help{color:var(--muted);font-size:14px;margin:0 0 15px}
.answers{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}.answers.four{grid-template-columns:repeat(2,minmax(0,1fr))}
.answer{display:flex;align-items:center;justify-content:center;gap:8px;min-height:58px;padding:12px 10px;border:1px solid var(--line);border-radius:10px;background:#fff;color:var(--ink);font-weight:650;line-height:1.3}
.answer:hover{border-color:var(--brand);background:#f3f7fc}.answer[aria-pressed="true"]{background:var(--brand);color:#fff;border-color:var(--brand)}.answer[aria-pressed="true"]:before{content:'✓';font-weight:800}
.back{border:0;background:none;color:var(--brand);padding:10px 0;font-size:14px}.back:disabled{display:none}
.summary{display:grid;grid-template-columns:1fr 1fr;gap:0 16px;margin:10px 0 16px}.summary button{display:flex;justify-content:space-between;align-items:center;gap:8px;text-align:left;border:0;border-bottom:1px solid #e7ecf2;background:transparent;padding:9px 0;color:var(--muted);font-size:14px}.summary b{color:var(--ink);font-size:14px;font-weight:600}.summary button:hover b{text-decoration:underline}
details{border-top:1px solid #e7ecf2;padding:12px 0;margin-top:4px}summary{cursor:pointer;color:var(--brand);font-size:14px;font-weight:600}label{display:block;font-size:14px;font-weight:600;margin:12px 0 5px}textarea{width:100%;border:1px solid var(--line);border-radius:8px;padding:10px;min-height:60px;resize:vertical;color:var(--ink)}
.decisions{display:grid;gap:9px;margin-top:10px}.decision{display:flex;justify-content:space-between;align-items:center;gap:12px;text-align:left;border:1px solid var(--line);background:#fff;border-radius:10px;padding:12px 14px;color:var(--ink)}.decision b{display:block;font-size:16px}.decision small{display:block;font-size:13px;font-weight:400}.decision .arrow{font-size:21px}.decision.use{background:var(--green);border-color:var(--green);color:white}.decision.review{background:#f5f8fd;border-color:#bfcee0;color:var(--brand)}.decision.reject{color:var(--red)}.decision:not(:disabled):hover{filter:brightness(.96)}
#status:empty{display:none}#status{margin:6px 0;font-size:14px;color:var(--red);min-height:21px}#audiofail{color:var(--red);margin:5px 0;font-size:14px}#audiofail:empty{display:none}nav{border-top:1px solid #e7ecf2;margin-top:10px;padding-top:12px;font-size:14px}nav a{padding:5px 0;color:var(--brand);text-decoration:none}nav a:hover{text-decoration:underline}nav a:last-child{margin-left:auto}
.complete{padding:22px 0}.complete h2{color:var(--green)}.complete button{padding:10px 14px;background:var(--brand);border:0;border-radius:8px;color:#fff}
@keyframes appear{from{opacity:.4;transform:translateY(3px)}to{opacity:1;transform:none}}
@media(prefers-reduced-motion:reduce){.step{animation:none}}
@media(max-width:600px){main{margin:10px;padding:18px;border-radius:13px}h1{font-size:20px}.pill{font-size:13px}h2{font-size:20px}.answers{gap:7px}.answer{padding:12px 7px;font-size:15px}.summary{grid-template-columns:1fr}.step{min-height:170px}}
@media(max-width:370px){.answers{grid-template-columns:1fr}.answer{min-height:46px}.answers.four{grid-template-columns:1fr 1fr}}
</style>
</head>
<body>
<main>
<header><h1>Revisión de audio</h1><span class="pill" id="overall">Progreso: @@reviewed@@ de @@total@@</span></header>
<div class="progress" role="progressbar" aria-label="Audios revisados" aria-valuemin="0" aria-valuemax="@@total@@" aria-valuenow="@@reviewed@@"><div id="progress-fill"></div></div>
<div class="audio-meta"><strong>Audio @@position@@ de @@total@@</strong><span class="expected">Tipo esperado: <b>@@class@@</b></span></div>
<p class="intro">Escucha el audio. Después, responde con un toque.</p>
<audio id="player" controls preload="auto" src="/audio/@@asset@@"></audio><p id="audiofail" role="alert"></p>
<form id="review" novalidate>
<input type="hidden" name="asset_id" value="@@asset@@">
<input type="hidden" name="manifest_sha256" value="@@manifest@@">
@@fields@@
<div class="question-nav"><span id="step-counter" aria-live="polite">Pregunta 1 de 4</span><div class="steps" aria-label="Pasos de la revisión">@@dots@@</div></div>
@@questions@@
<section class="step" id="step-4" aria-labelledby="heading-4" hidden>
<h2 id="heading-4" tabindex="-1">¿Qué hacemos con este audio?</h2>
<p class="help">Elige una opción para guardar y continuar.</p>
<div class="summary" aria-label="Tus respuestas">@@summary@@</div>
<details @@details_open@@><summary>Añadir un comentario (opcional)</summary>
<label for="secondary_events">Otros sonidos que se escuchan</label><textarea id="secondary_events" name="secondary_events" maxlength="500" placeholder="Escribe aquí si escuchas otros sonidos">@@secondary@@</textarea>
<label for="review_notes">Comentario</label><textarea id="review_notes" name="review_notes" maxlength="1500" placeholder="Opcional">@@notes@@</textarea></details>
<div class="decisions">
<button type="button" class="decision use" data-decision="eligible" id="use"><span><b>Usar y continuar</b><small>Se escucha el sonido esperado y está limpio.</small></span><span class="arrow" aria-hidden="true">→</span></button>
<button type="button" class="decision review" data-decision="restricted"><span><b>Dejar para revisar</b><small>Tengo dudas o se mezclan otros sonidos.</small></span><span class="arrow" aria-hidden="true">→</span></button>
<button type="button" class="decision reject" data-decision="reject"><span><b>Descartar y continuar</b><small>Este audio no sirve para la revisión.</small></span><span class="arrow" aria-hidden="true">→</span></button>
</div>
</section>
<button type="button" class="back" id="back" disabled>← Cambiar respuesta anterior</button>
</form>
<div id="complete" class="complete" hidden><h2 tabindex="-1">¡Terminaste la revisión!</h2><p>Se guardaron tus respuestas para los @@total@@ audios. Gracias por tu ayuda.</p><button type="button" id="edit-again">Revisar este audio</button></div>
<p id="draft-status" class="intro" role="status" aria-live="polite">Tus respuestas se guardan al responder.</p>
<p id="status" role="status" aria-live="polite"></p>
<nav aria-label="Cambiar de audio"><a href="/?i=@@previous@@" @@previous_hidden@@>← Audio anterior</a><a href="/?i=@@next@@" @@next_hidden@@>Omitir por ahora →</a></nav>
<noscript>Activa JavaScript en tu navegador para responder con los botones.</noscript>
</main>
<script>
const config=@@config@@;
const frm=document.querySelector('#review');
const player=document.querySelector('#player');
const status=document.querySelector('#status');
const fields=Object.fromEntries([...frm.querySelectorAll('[name]')].map(el=>[el.name,el]));
const names=['main_event_audible','purity_judgement','speech_present','alarm_present'];
const labels={yes:'Sí',no:'No',unsure:'No estoy seguro',isolated:'Limpio',minor_contamination:'Con un poco de ruido',mixed:'Muy mezclado',undetermined:'No estoy seguro'};
let step=0,saving=false,audioFailed=false,dirty=false;
const draftNote=document.querySelector('#draft-status');
let draftQueue=[],draftSending=false,draftRetry=null;
try{draftQueue=JSON.parse(localStorage.getItem(config.draftKey)||'[]');if(!Array.isArray(draftQueue))draftQueue=[]}catch(error){draftQueue=[]}
function storeDraftQueue(){try{localStorage.setItem(config.draftKey,JSON.stringify(draftQueue))}catch(error){}}
function queueDraft(field,value){
  const event_id=globalThis.crypto?.randomUUID?.()||('answer-'+Date.now()+'-'+Math.random().toString(36).slice(2));
  draftQueue.push({event_id,asset_id:fields.asset_id.value,field,value});
  storeDraftQueue();draftNote.textContent='Guardando respuesta…';flushDrafts();
}
async function flushDrafts(){
  if(draftSending||!draftQueue.length)return;
  draftSending=true;clearTimeout(draftRetry);
  try{
    while(draftQueue.length){
      const batch=draftQueue.slice(0,20);
      const response=await fetch('/draft',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({manifest_sha256:fields.manifest_sha256.value,events:batch}),keepalive:true});
      if(!response.ok)throw new Error('No se pudo guardar');
      const answer=await response.json();
      const acknowledged=new Set(answer.saved_event_ids||[]);
      if(!batch.every(event=>acknowledged.has(event.event_id)))throw new Error('No se pudo guardar');
      draftQueue=draftQueue.filter(event=>!acknowledged.has(event.event_id));storeDraftQueue();
    }
    draftNote.textContent='Respuestas guardadas.';
  }catch(error){draftNote.textContent='Hay respuestas pendientes de guardar. Se reintentará al tener conexión.';draftRetry=setTimeout(flushDrafts,2500)}
  finally{draftSending=false}
}
function sendPendingDrafts(){
  if(!draftQueue.length)return;
  storeDraftQueue();
  try{navigator.sendBeacon('/draft',new Blob([JSON.stringify({manifest_sha256:fields.manifest_sha256.value,events:draftQueue.slice(0,20)})],{type:'application/json'}))}catch(error){}
}
window.addEventListener('online',flushDrafts);
window.addEventListener('pagehide',sendPendingDrafts);
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='hidden')sendPendingDrafts()});
for(const event of draftQueue){if(event.asset_id===fields.asset_id.value&&fields[event.field])fields[event.field].value=event.value}
flushDrafts();
function allAnswered(){return names.every(name=>fields[name].value)}
function updateAnswers(){
  document.querySelectorAll('[data-answer]').forEach(button=>button.setAttribute('aria-pressed',String(fields[button.dataset.name].value===button.dataset.answer)));
  names.forEach((name,i)=>{document.querySelector('#summary-'+i).textContent=labels[fields[name].value]||'Sin responder'});
  document.querySelectorAll('.step-dot').forEach((dot,i)=>{
    const done=i<4?Boolean(fields[names[i]].value):false;
    dot.classList.toggle('done',done);
    dot.disabled=saving || (i<4?i>0&&!names.slice(0,i).every(name=>fields[name].value):!allAnswered());
  });
  document.querySelectorAll('[data-decision]').forEach(button=>{button.disabled=saving||audioFailed||!allAnswered()||(button.dataset.decision==='eligible'&&(fields.main_event_audible.value!=='yes'||fields.purity_judgement.value!=='isolated'))});
}
function showStep(index,focus=true){
  step=Math.max(0,Math.min(4,index));
  document.querySelectorAll('.step').forEach((section,i)=>section.hidden=i!==step);
  document.querySelectorAll('.step-dot').forEach((dot,i)=>{if(i===step)dot.setAttribute('aria-current','step');else dot.removeAttribute('aria-current')});
  document.querySelector('#step-counter').textContent=step<4?'Pregunta '+(step+1)+' de 4':'Listo para guardar';
  document.querySelector('#back').disabled=step===0||saving;
  updateAnswers();
  if(focus)document.querySelector('#heading-'+step).focus();
}
document.querySelectorAll('[data-answer]').forEach(button=>button.addEventListener('click',()=>{
  if(saving)return;
  fields[button.dataset.name].value=button.dataset.answer;
  fields.review_decision.value='';
  dirty=true;status.textContent='';
  queueDraft(button.dataset.name,button.dataset.answer);
  const nextMissing=names.findIndex(name=>!fields[name].value);
  showStep(nextMissing===-1?4:nextMissing);
}));
document.querySelectorAll('[data-step]').forEach(button=>button.addEventListener('click',()=>{if(!saving)showStep(Number(button.dataset.step))}));
document.querySelector('#back').addEventListener('click',()=>showStep(step-1));
frm.addEventListener('input',event=>{dirty=true;if(['secondary_events','review_notes'].includes(event.target.name))queueDraft(event.target.name,event.target.value)});
frm.addEventListener('submit',event=>event.preventDefault());
async function saveDecision(decision){
  if(saving||audioFailed)return;
  if(!allAnswered()){showStep(names.findIndex(name=>!fields[name].value));return}
  if(decision==='eligible'&&(fields.main_event_audible.value!=='yes'||fields.purity_judgement.value!=='isolated'))return;
  fields.review_decision.value=decision;
  saving=true;updateAnswers();
  document.querySelector('#back').disabled=true;
  status.textContent='Guardando…';
  try{
    const res=await fetch('/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.fromEntries(new FormData(frm)))});
    const ans=await res.json();
    if(!res.ok)throw new Error(ans.error||'No se pudo guardar. Vuelve a intentarlo.');
    dirty=false;
    if(config.nextUrl){location.href=config.nextUrl;return}
    status.textContent='Respuesta guardada.';
    frm.hidden=true;
    document.querySelector('#complete').hidden=false;
    document.querySelector('#overall').textContent='Progreso: '+config.total+' de '+config.total;
    document.querySelector('.progress').setAttribute('aria-valuenow',String(config.total));
    document.querySelector('#progress-fill').style.width='100%';
    document.querySelector('#complete h2').focus();
  }catch(error){status.textContent=error.message||'No se pudo guardar. Vuelve a intentarlo.';saving=false;showStep(4,false)}
}
document.querySelectorAll('[data-decision]').forEach(button=>button.addEventListener('click',()=>saveDecision(button.dataset.decision)));
document.querySelector('#edit-again').addEventListener('click',()=>{saving=false;frm.hidden=false;document.querySelector('#complete').hidden=true;status.textContent='';showStep(4)});
player.addEventListener('error',()=>{audioFailed=true;document.querySelector('#audiofail').textContent='No se pudo cargar o verificar el audio. Recarga la página antes de guardar.';updateAnswers()});
window.addEventListener('beforeunload',event=>{if(dirty&&!saving&&draftQueue.length){sendPendingDrafts();event.preventDefault();event.returnValue=''}});
const initialMissing=names.findIndex(name=>!fields[name].value);
showStep(initialMissing===-1?4:initialMissing,false);
</script>
</body>
</html>
"""
    return re.sub(r'@@(\w+)@@',lambda match:parts[match.group(1)],template)

def serve(wb:Workbench,port:int):
    class Handler(BaseHTTPRequestHandler):
        def json(self,obj,code=200):
            raw=json.dumps(obj,ensure_ascii=False).encode();self.send_response(code);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
        def do_GET(self):
            p=urlparse(self.path)
            if p.path=='/':
                try:i=int(parse_qs(p.query).get('i',['0'])[0])
                except ValueError:i=0
                body=page(wb,i).encode();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
            elif p.path.startswith('/audio/'):
                aid=p.path[len('/audio/'):]
                try:
                    path=wb.audio_for(aid)
                    data=path.read_bytes()
                    self.send_response(200);self.send_header('Content-Type','audio/wav');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
                except (KeyError,FileNotFoundError,ValueError) as e:self.json({'error':str(e)},404)
            else:self.json({'error':'not found'},404)
        def do_POST(self):
            if self.path not in ('/save','/draft'):return self.json({'error':'not found'},404)
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<(60000 if self.path=='/draft' else 20000):raise ValueError('No se pudo leer la respuesta enviada.')
                data=json.loads(self.rfile.read(n))
                if self.path=='/draft':
                    self.json({'status':'draft_saved','saved_event_ids':wb.save_drafts(data)})
                else:self.json({'status':'saved','asset_id':wb.save(data)['asset_id']})
            except (ValueError,KeyError,TypeError,FileNotFoundError) as e:self.json({'error':str(e)},400)
    http=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    print(f'Revisor {wb.reviewer} · {len(wb.rows)} items · http://127.0.0.1:{port} · salida {wb.output}',flush=True)
    try:http.serve_forever()
    finally:http.server_close()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='mode',required=True)
    s=sub.add_parser('serve');s.add_argument('--manifest',type=Path,required=True);s.add_argument('--audio-root',type=Path,required=True);s.add_argument('--out-dir',type=Path,required=True);s.add_argument('--reviewer',required=True);s.add_argument('--sample-manifest',type=Path);s.add_argument('--port',type=int,default=8765)
    e=sub.add_parser('export-primary');e.add_argument('--manifest',type=Path,required=True);e.add_argument('--review-csv',type=Path,required=True);e.add_argument('--reviewer',required=True);e.add_argument('--out',type=Path,required=True)
    d=sub.add_parser('export-double');d.add_argument('--first',type=Path,required=True);d.add_argument('--second',type=Path,required=True);d.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    if a.mode=='serve': serve(Workbench(a.manifest,a.audio_root,a.out_dir,a.reviewer,a.sample_manifest),a.port)
    if a.mode=='export-primary':
        n,total=merge_primary_manifest(a.manifest,a.review_csv,a.reviewer,a.out)
        print(json.dumps({'reviewed':n,'total':total,'output':str(a.out)}))
    if a.mode=='export-double':print(json.dumps(combine_double_reviews([a.first,a.second],a.out)))
if __name__=='__main__':main()

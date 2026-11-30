# Auditoría de fuentes: cierre de recolección del 29/11/2026

La participación de los dos oyentes terminó. El tesista decidió conservar lo recibido sin solicitar nuevas revisiones. Se archivan **93 revisiones de A y 62 de B: 155 registros, 62 audios compartidos y 31 con revisión solo de A**. No hay respuestas parciales históricas recuperadas ni respuestas B fabricadas.

## Qué contienen los archivos

- `reviewer_A.csv`, `reviewer_B.csv`: copias exactas del cierre; no se modifican las respuestas ni las fechas UTC.
- `audit_93_review_manifest.csv`: identidad de los archivos efectivamente reproducidos para los oyentes.
- `historical_audit_93.csv`: muestra histórica, conservada con sus hashes originales.
- `audit_93_review_provenance.json`: procedencia y método de restauración de las fuentes oficiales.
- `audit_summary.json`: cobertura, concordancia por pregunta, identidad y límites del análisis.
- `kappa_shared62.json`: κ de la decisión final en los 62 audios comunes; es `null`, no cero ni uno.
- `field_disagreements.csv`: 36 discrepancias de campo en 34 audios comunes.
- `annotation_flags.csv`: 44 alertas de coherencia en 44 revisiones correspondientes a 41 audios. Son observaciones automáticas; no son una adjudicación humana.
- `review_audio_identity.csv`: comparación de los hashes históricos y los realmente escuchados.
- `exports/`: Excel, CSV consolidado y comparación legible, archivados como se entregaron al tesista.

## Resultados descriptivos

| Pregunta / campo | Acuerdos sobre 62 | κ de Cohen |
|---|---:|---:|
| Decisión final | 62 | No estimable |
| Limpieza | 62 | No estimable |
| Sonido principal audible | 62 | No estimable |
| Presencia de voz | 33 | 0,0000 |
| Presencia de alarma o sirena | 55 | 0,5651 |

En los tres primeros campos ambos oyentes utilizaron una sola categoría: `eligible`, `isolated` y `yes`, respectivamente. Por tanto, el acuerdo observado y el esperado por las marginales son ambos 1; el denominador de κ es cero. El acuerdo observado del 100 % **no** acredita concordancia perfecta en las demás preguntas ni permite sustituir κ por 1.

La inconsistencia más frecuente es marcar el sonido esperado como audible para la clase `speech` y, a la vez, marcar que no se escucha voz: 32 registros de A y uno de B. También existen respuestas sobre alarmas incompatibles con la clase esperada y fuentes marcadas como aisladas que contienen voz o alarma según el mismo oyente. No se corrigen automáticamente usando la etiqueta del dataset.

Por las casillas `purity_judgement` y `review_decision`, cada oyente declaró cero registros no aislados. El informe conserva ese dato y sus intervalos Wilson nominales, pero **no lo interpreta como contaminación real cero**, debido a las inconsistencias, la cobertura incompleta de B y el diseño estratificado/por fuente. No se ha generado `final_review_93.csv` ni un consenso de 93 parejas.

## Identidad: fuentes oficiales y PCM histórico son objetos distintos

Los 93 `asset_id` y sus URL de origen coinciden con la muestra histórica. Sin embargo, **los 93 hashes de audio cambian**:

- Canonical histórico `asset_id|pcm_sha256`: `e35b8cdd91c015e335dbb6ee6fd652476efefa277f5df164f972910fd93898da`.
- Canonical de los audios escuchados: `394515273a13e6e0fd0c6f13f77bfb13a1c04a5233f001eb6f038aff9ace083f`.

El procedimiento usó WAV originales de ESC-50 sin transformar y FLAC de LibriSpeech decodificado sin pérdida a WAV PCM16 a frecuencia nativa. Esto permite informar una **auditoría de las fuentes**, pero no afirmar que se escucharon los PCM históricos procesados byte por byte. No se transfieren retrospectivamente las anotaciones a otra identidad ni se reemplazan los hashes históricos para hacer pasar un gate.

## Reproducción

Desde la raíz del repositorio:

```bash
python 04_build/selective_audio_lab/experiments/pi13_pi14/scripts/pi13_review_snapshot.py \
  --source-dir 05_evidence/oe1_review_2026-11-29 \
  --out-dir /tmp/hesychia-review-report

python -m unittest discover \
  -s 04_build/selective_audio_lab/experiments/pi13_pi14/tests \
  -p 'test_review_snapshot.py' -v
```

La herramienta es descriptiva, conserva las entradas y no autoriza abrir el test. La independencia personal de los oyentes no puede verificarse solo a partir de dos identificadores de software.

Referencia de la definición de κ: documentación oficial de [scikit-learn, `cohen_kappa_score`](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.cohen_kappa_score.html).

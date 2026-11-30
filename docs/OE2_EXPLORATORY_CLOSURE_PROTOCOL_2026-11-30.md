# OE2 — Protocolo de cierre exploratorio reproducible

**Fecha de congelamiento:** 30 de noviembre de 2026  
**Estado:** congelado antes del reanálisis de cierre.  
**Alcance:** cierre académico exploratorio/reproducible de OE2; no es una nueva prueba confirmatoria ni un nuevo test ciego.

## 1. Declaración metodológica

OE2 se cerrará mediante un análisis retrospectivo y reproducible de la evaluación M4 ya expuesta y preservada en `05_evidence/m4_sci_real_2026-10-27/test_replication/`. No se entrenará ningún modelo, no se repetirán selecciones de arquitectura o semilla, no se modificarán umbrales y no se elegirán escenas en función de los resultados.

La reproducción histórica declara `original_test_already_exposed=true`, `fresh_heldout_test=false`, `training_or_tuning_performed=false` y `model_selection_repeated=false`. Por tanto, las estimaciones e intervalos de este cierre se interpretan como análisis exploratorio/descriptivo de evidencia histórica reproducida, no como inferencia confirmatoria independiente.

## 2. Métodos congelados

- **CNN:** `cnn_temporal_composite_class`, semilla 61, seleccionada previamente por validación.
- **DSP:** `causal_minimum_statistics`.
- **Oracle:** `oracle_IRM_privileged`, referencia con información privilegiada; no forma parte de la hipótesis comparativa CNN vs DSP.
- **Checkpoint CNN esperado:** SHA-256 `c0b34027fe1d4165b062f4145ca7173b3d547cedc39846e17298295e99fb1966`.

## 3. Población principal

Se utilizarán únicamente escenas que cumplan simultáneamente:

1. `target_present=True`;
2. `speech_present=True`;
3. `alert_present=False`;
4. exista una fila para DSP, CNN seed61 y Oracle;
5. las tres filas tengan el mismo `scene_id` y `mixture_pcm_sha256`.

La población esperada, según la evidencia histórica publicada, es de **48 escenas elegibles**.

## 4. Variables congeladas

Variables principales existentes:
- `A_target_db`;
- `A_protected_db`;
- cumplimiento `A_target >= 6 dB`;
- cumplimiento `A_protected <= 1 dB`;
- cumplimiento conjunto de ambos criterios.

Variables suplementarias preservadas:
- `SI_SDRi_protected_db`;
- `STOI_input`;
- `STOI_output`;
- `STOI_delta`.

**SNR y PESQ no están presentes en el artefacto histórico por escena.** No se imputarán ni se derivarán de campos distintos. Solo podrán incorporarse en un reanálisis posterior si se reconstruyen de forma reproducible desde stems/outputs congelados, claramente etiquetado como reanálisis suplementario y sin alterar las conclusiones del presente cierre.

## 5. Estadística exploratoria

- Resumen por método: n, mediana, media, Q1, Q3, mínimos/máximos y cumplimiento conjunto.
- CNN vs DSP: diferencias pareadas por las mismas escenas.
- Incertidumbre exploratoria: bootstrap agrupado de 10 000 réplicas con semilla fija `20261130`.
- Para `A_target`, agrupación primaria por `target_group`.
- Para `A_protected` y `STOI_delta`, agrupación por `speaker_group`.
- Se reportará IC95 % percentil. Estos intervalos no se presentarán como prueba confirmatoria preespecificada.
- El Oracle se usará como referencia descriptiva de distancia, no para aceptar/rechazar H1.

## 6. Integridad y fail-closed

El script de cierre deberá abortar si:
- el SHA-256 de `per_scene.csv` no coincide con `replication_receipt.json`;
- el SHA-256 del checkpoint seleccionado no coincide con `selection.json`;
- la semilla seleccionada no es 61;
- no hay exactamente 48 escenas elegibles;
- falta alguno de los tres métodos en una escena;
- los hashes de mezcla difieren entre métodos;
- existen duplicados inesperados `scene_id + method`.

## 7. Interpretación permitida

Se permite concluir capacidad parcial, superioridad descriptiva frente al DSP, incumplimiento de umbrales, distancia al Oracle y limitaciones. No se permite declarar eficacia clínica, ANC físico, validación confirmatoria independiente, generalización a personas con TEA ni cumplimiento end-to-end por este análisis.

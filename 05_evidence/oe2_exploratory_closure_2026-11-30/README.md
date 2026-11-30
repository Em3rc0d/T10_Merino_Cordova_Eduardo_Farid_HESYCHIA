# OE2 — cierre exploratorio reproducible

Estado: **CLOSED_EXPLORATORY_REPRODUCIBLE**.

Este expediente reanaliza evidencia histórica ya expuesta; no abre un nuevo test ni repite entrenamiento o selección.

## Resultado principal

| Método | Mediana A_target (dB) | Mediana A_protected (dB) | Cumplimiento conjunto |
|---|---:|---:|---:|
| DSP | 0.972 | 0.351 | 0/48 |
| CNN seed61 | 2.529 | 1.127 | 1/48 |
| Oracle IRM | 9.748 | 1.167 | 18/48 |

La CNN muestra mayor atenuación del objetivo que el DSP en esta evaluación histórica, pero no satisface conjuntamente los criterios predefinidos. El Oracle se conserva como referencia privilegiada y evidencia margen de mejora del estimador aprendido.

SNR y PESQ no estaban preservados a nivel fila en el artefacto histórico y no se fabricaron ni sustituyeron por otras métricas.

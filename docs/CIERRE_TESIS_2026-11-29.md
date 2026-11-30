# Cierre de tesis: evidencia y pendientes al 30/11/2026

Este corte actualiza lo que existe. No declara alcanzada H1, no abre un test nuevo y no cambia el título institucional.

## Qué cambió

| Frente | Evidencia actual | Interpretación |
|---|---|---|
| Recolección perceptual | A: 93 audios; B: 62; 155 revisiones conservadas | Participación terminada. No se pedirán nuevas revisiones a los apoyos. |
| Auditoría OE1 | Fuentes oficiales con identidad fijada; 62 parejas, 31 solo A | La auditoría ya tiene ejecución real; no es un consenso completo de 93 parejas ni una certificación del PCM histórico procesado. |
| Concordancia de la decisión | 62/62 acuerdos, etiquetas constantes, κ no estimable | Se reporta el resultado matemático real, sin asignar κ=1 ni tratarlo como un requisito explícito del profesor. |
| Coherencia de anotación | 29 desacuerdos de voz, 7 de alarma; 44 alertas en 41 audios | Deben discutirse. Las alertas no reemplazan la escucha ni permiten inventar adjudicaciones. |
| OE3 | 1 300 bloques Acer; p95 11,4765 ms; RTF 0,04202054 | Medición real de forward+gain offline. No es E2E físico. |
| OE2 | Cierre exploratorio reproducible sobre 48 escenas históricas: DSP, CNN seed61 y Oracle en las mismas mezclas | Cerrado como evaluación exploratoria, no confirmatoria. CNN: A_target mediana 2,529 dB, A_protected 1,127 dB, 1/48 cumple ambos criterios. |

Fuentes y reproducción: [auditoría cerrada](../05_evidence/oe1_review_2026-11-29/README.md), [cierre OE2 exploratorio](../05_evidence/oe2_exploratory_closure_2026-11-30/README.md) y [benchmark Acer](../05_evidence/oe3_acer_2026-11-29/README.md).

## Qué pidió el profesor y qué añadió el protocolo

En los extractos de revisión aportados por el tesista, el profesor señala que la auditoría de 93 registros está pendiente/no se ejecutó. Esos extractos **no contienen una petición explícita de Cohen κ**. La matriz final conservada por el tesista también distingue auditoría OE1, contraste CNN/DSP OE2 y benchmark Acer OE3.

Los dos evaluadores para 93 registros, el cálculo de κ y el umbral 0,60 sí están en la metodología y en los protocolos internos anteriores. Es necesario distinguir ambas fuentes. No se atribuye ese umbral al profesor ni se elimina del historial después de observar las respuestas.

## Desviaciones que deben aparecer en la tesis

1. **Cobertura:** se planificó doble evaluación 93/93; se recibieron 93/62 y se cerró la participación. La comparación se limita a la intersección de 62; los 31 faltantes de B no se consideran negativos ni acuerdos. No se asume ausencia aleatoria.
2. **κ:** se intentó el cálculo previsto. En decisión, pureza y audibilidad principal no es estimable por marginales constantes. El resultado se informa como no estimable, con el acuerdo observado y las tablas de frecuencias. No se busca otro estadístico después de ver los datos para simular que se superó el umbral.
3. **Identidad:** se escucharon las mismas 93 fuentes oficiales, pero los hashes de sus contenedores de reproducción difieren de los 93 PCM históricos procesados. El informe es de fuentes, con trazabilidad separada; no se valida retrospectivamente otro artefacto.
4. **Calidad:** persisten contradicciones entre respuestas y desacuerdos de voz/alarma. Los datos pueden utilizarse como evidencia exploratoria con esta limitación. No se los presenta como gold standard ni adjudicación completa.

La decisión del tesista de cerrar la recolección queda aplicada al archivo descriptivo. Esto no implica que el protocolo confirmatorio original haya superado sus gates. Los scripts de freeze/readiness conservan su rechazo de evidencia insuficiente. La aceptación académica del alcance final debe quedar coherente con los objetivos y con lo que se entrega al asesor.

## Qué falta para cerrar la tesis

### 1. Integración de OE1 en el documento

Actualizar metodología, resultados, discusión, matriz de observaciones y anexos con este corte. Sustituir la frase obsoleta «la auditoría no se ejecutó» por una descripción de la ejecución **con cobertura parcial y limitaciones**. No escribir «93 registros con doble revisión» ni «κ satisfactorio». Elegir y justificar documentalmente el uso exploratorio de estas anotaciones y su relación con el corpus procesado; conservar los registros originales.

### 2. Contraste OE2 cerrado y alcance congelado

OE2 queda cerrado como **evaluación exploratoria reproducible** del test histórico ya expuesto. No se abre una nueva cohorte ni se presenta el resultado como confirmatorio independiente. El protocolo de cierre se congeló antes del reanálisis y conserva CNN seed61, DSP causal y Oracle IRM sobre exactamente las mismas 48 escenas elegibles.

Resultados principales:
- DSP: mediana A_target = 0,972 dB; A_protected = 0,351 dB; 0/48 cumplen ambos criterios.
- CNN seed61: mediana A_target = 2,529 dB; A_protected = 1,127 dB; 1/48 cumple ambos criterios.
- Oracle IRM: mediana A_target = 9,748 dB; A_protected = 1,167 dB; 18/48 cumplen ambos criterios.
- CNN frente a DSP: diferencia agrupada exploratoria de A_target = +1,201 dB, IC95 % percentil [0,520; 1,911]; diferencia de A_protected = +0,903 dB, IC95 % [0,603; 1,260].

La CNN atenúa más el objetivo que el DSP, pero también incrementa la pérdida de la señal protegida y no satisface conjuntamente los umbrales predefinidos. Oracle se usa solo como referencia privilegiada de margen de mejora. SNR y PESQ no estaban preservados por escena en la evidencia histórica y no se fabricaron ni sustituyeron por otras métricas.

El protocolo confirmatorio histórico permanece archivado como diseño no ejecutado bajo sus gates completos; no se reetiqueta el test expuesto como confirmatorio.

### 3. Unificar resultados y entregables

Integrar el benchmark Acer ya ejecutado, sin mezclarlo con latencia E2E. Mantener M2 SVM Macro-F1=0,7257 frente a RNF-03=0,85 como **NO CUMPLE**, y conservar los resultados acústicos negativos históricos. No iniciar un entrenamiento nuevo solo para maquillar el cierre.

Actualizar de forma consistente Word, PDF, PI14/PI15 que corresponda, PPT, video y banco de preguntas. La copia documental del 29/11 anterior a la escucha aún señalaba OE1 sin ejecutar: ya no representa este corte.

### 4. Entrega y versión final

Verificar la firma de la declaración de IA; la copia disponible estaba preparada para firma. Revisar enlaces y que Word/PPT/video citen el mismo commit. Revisar y consolidar los PR que se acepten antes de crear un tag final; no llamar `v1.0-tesis` a una evidencia todavía descrita como confirmatoria pendiente.

## Decisión práctica

La parte experimental queda cerrada en el alcance actual: OE1 con limitaciones explícitas, OE2 como evaluación exploratoria reproducible y OE3 como benchmark computacional M4 forward+gain offline. El pendiente principal pasa a ser **integrar esta evidencia real en la tesis y sincronizar Word, PDF, PI15, PPT, video, anexos y declaración de IA** antes del merge/tag final.

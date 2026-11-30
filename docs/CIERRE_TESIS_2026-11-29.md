# Cierre de tesis: evidencia y pendientes al 29/11/2026

Este corte actualiza lo que existe. No declara alcanzada H1, no abre un test nuevo y no cambia el título institucional.

## Qué cambió

| Frente | Evidencia actual | Interpretación |
|---|---|---|
| Recolección perceptual | A: 93 audios; B: 62; 155 revisiones conservadas | Participación terminada. No se pedirán nuevas revisiones a los apoyos. |
| Auditoría OE1 | Fuentes oficiales con identidad fijada; 62 parejas, 31 solo A | La auditoría ya tiene ejecución real; no es un consenso completo de 93 parejas ni una certificación del PCM histórico procesado. |
| Concordancia de la decisión | 62/62 acuerdos, etiquetas constantes, κ no estimable | Se reporta el resultado matemático real, sin asignar κ=1 ni tratarlo como un requisito explícito del profesor. |
| Coherencia de anotación | 29 desacuerdos de voz, 7 de alarma; 44 alertas en 41 audios | Deben discutirse. Las alertas no reemplazan la escucha ni permiten inventar adjudicaciones. |
| OE3 | 1 300 bloques Acer; p95 11,4765 ms; RTF 0,04202054 | Medición real de forward+gain offline. No es E2E físico. |
| OE2 | Sin campaña confirmatoria CNN/DSP/Oracle documentada en este corte | Pendiente; la infraestructura y los resultados históricos no equivalen a ese contraste. |

Fuentes y reproducción: [auditoría cerrada](../05_evidence/oe1_review_2026-11-29/README.md) y [benchmark Acer](../05_evidence/oe3_acer_2026-11-29/README.md).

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

### 2. Resolver el contraste OE2 y su alcance

Falta el contraste acústico CNN frente a DSP en las mismas mezclas, acompañado por Oracle como referencia privilegiada, con los controles y métricas prometidos en el protocolo que finalmente se adopte. Conservar los resultados negativos previos y distinguir desarrollo, prueba histórica expuesta y confirmación independiente.

- Si se mantiene la afirmación **confirmatoria**, siguen pendientes la cohorte independiente apropiada, el tratamiento de sus fuentes, la congelación previa y la ejecución única con los controles CP02/CP10 e inferencia pareada. El corte humano actual no autoriza automáticamente esa apertura. No se ejecutó aquí.
- Si el cierre se limita a **evaluación exploratoria**, hay que ajustar la promesa metodológica y las conclusiones de manera explícita y académicamente aceptada. No se puede renombrar un test ya expuesto como confirmatorio ni omitir una exigencia explícita de contraste del asesor.

No es necesario que la CNN gane para terminar una investigación. Sí es necesario realizar y describir honestamente la comparación correspondiente al objetivo que se mantiene. «No alcanza el umbral» es un resultado válido.

### 3. Unificar resultados y entregables

Integrar el benchmark Acer ya ejecutado, sin mezclarlo con latencia E2E. Mantener M2 SVM Macro-F1=0,7257 frente a RNF-03=0,85 como **NO CUMPLE**, y conservar los resultados acústicos negativos históricos. No iniciar un entrenamiento nuevo solo para maquillar el cierre.

Actualizar de forma consistente Word, PDF, PI14/PI15 que corresponda, PPT, video y banco de preguntas. La copia documental del 29/11 anterior a la escucha aún señalaba OE1 sin ejecutar: ya no representa este corte.

### 4. Entrega y versión final

Verificar la firma de la declaración de IA; la copia disponible estaba preparada para firma. Revisar enlaces y que Word/PPT/video citen el mismo commit. Revisar y consolidar los PR que se acepten antes de crear un tag final; no llamar `v1.0-tesis` a una evidencia todavía descrita como confirmatoria pendiente.

## Decisión práctica

El pendiente principal ya no es «conseguir más apoyos» ni «forzar un κ numérico». Es **cerrar el alcance metodológico de OE2, documentar las limitaciones de OE1 e integrar la evidencia real en la entrega**. La participación de los oyentes permanece terminada.

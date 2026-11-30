# Evaluación externa automatizada de HESYCHIA

Estado de ejecución: **COMPLETA**. Resultado de hipótesis: **ventaja conjunta no demostrada**.

La campaña del 30 de noviembre de 2026 procesó 288 escenas nuevas, 24 grupos
ambientales y seis hablantes, con 864 registros principales. No hubo entrenamiento,
ajuste del candidato ni selección por resultado. Se conserva la auditoría humana
recibida, sin nuevos oyentes ni respuestas generadas.

| Método | Mediana objetivo dB | Mediana pérdida de voz dB | Ambos 6/1 dB |
|---|---:|---:|---:|
| CNN | 0.877 | 0.443 | 0/288 |
| DSP | 5.238 | 5.836 | 0/288 |
| ORACLE | 10.665 | 1.145 | 101/288 |

La diferencia media CNN–DSP fue -4.396 dB de atenuación objetivo y -5.055 dB de
pérdida de voz. La CNN atenúa menos el componente objetivo y también pierde menos
voz. La DSP por plantillas reduce ambos componentes. No se interpreta la mejor
preservación relativa como selectividad suficiente. Oracle cumple el indicador
descriptivo en 101/288 escenas (35.07 %).

## Procedimiento y alcance

Se usó el checkpoint seleccionado semilla 61, sin modificación. DSP recibe la misma
clase y mezcla que la CNN; las plantillas se estimaron solo con 24+24 fuentes de
entrenamiento verificadas. Oracle recibe referencias y no forma parte de la prueba
CNN–DSP. La primera preparación fue detenida antes de inferencia por un pico
1.0934453 en una mezcla a -26 dBFS de voz. Se conserva el registro; se fijó -28 dBFS
para todas las voces y -31/-25 dBFS para los objetivos, sin descartar escenas.

La preparación, enmienda y código se versionaron antes de la apertura (commits
40400c1 y 569cb7a). El freeze conserva su identidad y rutas originales; los CSV
archivados son copias byte por byte. El recibo OPENED precede a la primera
inferencia. Los resultados se escribieron a disco durante la ejecución.

Se excluyeron antes del test una grabación con voz declarada y tres con procedencia
compartida con el desarrollo. Los 24 objetivos retenidos tienen etiquetas de
colección FSD50K, sin nueva verificación humana de pureza. Son pseudo-stems;
la energía del componente designado puede contener eventos distintos de la clase.
Los controles de ID, uploader y huellas no certifican ausencia de duplicados
perceptuales. Las seis voces proceden del archivo oficial OpenSLR test-clean,
verificado mediante MD5.

Esta campaña es una **evaluación externa de sistema bajo enmienda previa**. No se
etiqueta como cumplimiento íntegro del protocolo confirmatorio original: la
validación humana 93/62 y sus discrepancias se conservan como estaban. El umbral
kappa original no fue pasado ni eliminado del historial.

## Análisis

10 000 réplicas por grupo ambiental con semilla 20261117; BCa y percentil,
sensibilidad por hablante y bootstrap cruzado de fuentes/hablantes. Regla principal:
objetivo con límite inferior unilateral BCa95 >0; voz con límite superior bilateral
BCa95 <=1 dB. El helper histórico unilateral de voz se conserva aparte. El
resultado conjunto es negativo tanto en el análisis principal como en el cruzado.
CP02 correcta/permutada: media +0.165 dB, IC95 % BCa [-0.518; 0.898]; criterio no
alcanzado. CP10: 288 mezclas únicas e idénticas por método.

Se registraron SI-SDRi, SNR por componente y STOI de salida completa y de voz
transformada por separado. PESQ no estaba instalado antes del freeze y se omitió.
Los índices de calidad no sustituyen la medición energética ni prueban beneficio
clínico. La factibilidad temporal se apoya en el benchmark Acer anterior: esta
campaña no mide latencia física ni streaming.

## Evidencia conservada

- `system_by_scene.csv`: 864 resultados de tres métodos.
- `analysis.json`: resultados y sensibilidad, con decisión y alcance explícitos.
- `cp02_by_scene.csv`, `cp02_report.json`: control de condicionamiento.
- `cp10_report.json`: identidad de mezclas.
- `SYSTEM_FREEZE.json`, `SYSTEM_FREEZE.OPENED.json`: congelamiento y apertura.
- `target_candidate_disposition.csv`: incluye los 28 candidatos y sus exclusiones.
- `target_manifest.csv`, `speech_manifest.csv`: referencias utilizadas.
- `dsp_templates.npz`, `dsp_build_report.json`: comparador congelado.
- `development_tests.log`: nueve pruebas, con fixture sintético completo de 18 escenas.
- `independent_verification.json`: siete comprobaciones posteriores sin repetir inferencia.
- `run_manifest.json`: hashes de salidas originales.
- `examples/`: primera escena de cada clase por orden de manifiesto, nunca elegida por calidad.

La prueba está hecha aunque sus umbrales no se satisfagan. La interpretación y la
aceptación académica no se confunden con el estado de ejecución.

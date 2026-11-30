# Evaluación externa automatizada del sistema HESYCHIA

## Decisión previa a la apertura

El 30 de noviembre de 2026 el tesista autorizó ejecutar una evaluación técnica
automatizada sin convocar nuevos evaluadores. Se conserva sin modificar la
auditoría humana recibida: 93 fuentes, 155 respuestas y 62 pares. No se crean
respuestas ni se declara satisfecho el protocolo humano original.

Esta enmienda crea una campaña externa de sistema con referencias de componente
conocidas por construcción. No modifica ni desbloquea el freeze confirmatorio
original. Sus etiquetas ambientales proceden de las anotaciones de colección de
FSD50K: son referencias débiles y pseudo-stems, sin nueva certificación de pureza.
La prueba aporta generalización a grabaciones no usadas por el candidato; no
equivale al cumplimiento íntegro del protocolo confirmatorio anterior.

## Datos y admisibilidad

- Usar el reserve pool de 28 objetivos preseleccionados el 17 de noviembre.
- Excluir antes de inferencia etiquetas declaradas de voz/habla, alarma o sirena;
  duración inferior a cuatro segundos; señal no finita o RMS inferior a 1e-5;
  fracción de muestras saturadas superior a 1 %. No excluir por resultados.
- Conservar registro de todos los candidatos, exclusiones y fallos de descarga.
- Convertir determinísticamente a mono 16 kHz. Seleccionar la ventana de cuatro
  segundos de mayor RMS con avance de medio segundo y desempate por inicio menor.
- Exigir al menos 20 grupos de uploader y presencia de ambas clases. Verificar
  IDs Freesound, uploaders cuando se puedan resolver en ESC-50 y hashes de audio
  normalizado frente a los registros históricos V1/V2. La ausencia de coincidencia
  exacta no certifica ausencia de duplicados perceptuales.
- Usar los seis hablantes preseleccionados de LibriSpeech test-clean, con mínimo
  cuatro disponibles y sin intersección de identidad con V1/V2. Verificar el MD5
  oficial del archivo OpenSLR. Seleccionar por hablante el archivo más largo de
  al menos cuatro segundos, desempate lexicográfico, y su ventana de mayor RMS.
- Restaurar las fuentes ESC-50 de entrenamiento del registro histórico, verificar
  su hash original y su huella normalizada, y estimar las plantillas DSP solamente
  sobre esas fuentes de entrenamiento. No atribuirles nueva aprobación humana.

## Métodos, escenas y congelamiento

CNN: candidato semilla 61 ya seleccionado por validación, SHA-256
`c0b34027fe1d4165b062f4145ca7173b3d547cedc39846e17298295e99fb1966`.
No entrenar, seleccionar ni ajustar modelos. DSP: plantillas por clase conforme
al contrato v2, con el mismo frontend y piso de ganancia de 12 dB. Ambos reciben
solo mezcla y clase. Oracle IRM usa referencias y se informa aparte.

Cruzar cada objetivo admisible con todos los hablantes disponibles y dos niveles
relativos del objetivo, -3/+3 dB, con voz a -28 dBFS RMS. Todas las mezclas duran
cuatro segundos. Si cualquier pico supera 0,98, detener la preparación antes de
inferir: no descartar escenas ni normalizar después de observar resultados.
Conservar los hashes reales de mezcla por método. Antes de inferencia congelar
manifiestos, escenas, WAV, modelo, plantillas, código, esta enmienda y entorno.
Ensayar la infraestructura únicamente con señales de desarrollo/sintéticas.

Revisión previa a apertura: el primer control de amplitud a -26 dBFS detectó una
mezcla de 288 con pico 1,0934453, superior a 0,98. No se creó freeze ni se ejecutó
inferencia externa. Se conserva `PREFLIGHT_ATTEMPT_01.json`. Se fijó un descenso
global de 2 dB, a -28 dBFS para todas las voces y -31/-25 dBFS para todos los
objetivos. No se excluyeron escenas ni se usaron resultados de modelos para esta
decisión. El cambio también modifica el nivel absoluto de entrada de la CNN y
debe mantenerse explícito al interpretar y comparar con el experimento histórico.

## Métricas y regla previa

Principales: A_target, A_protected y diferencias pareadas CNN menos DSP.
Calcular 10 000 réplicas bootstrap por grupo objetivo con semilla 20261117,
intervalos percentil y BCa, y sensibilidad por hablante. Como las escenas cruzan
fuentes y hablantes, informar también un bootstrap cruzado independiente de ambos
factores; no tratar las mezclas como observaciones independientes.

La regla principal conserva mayor atenuación (límite inferior unilateral BCa del
95 % >0) y margen de pérdida adicional de 1 dB. Para este último se usa el límite
superior del intervalo bilateral BCa del 95 %, conforme a la hipótesis escrita en
la tesis; informar también el unilateral del script histórico, sin intercambiar
reglas después del resultado. Una conclusión robusta requiere además que el
análisis cruzado mantenga el signo y el margen. El cumplimiento 6/1 dB es
descriptivo secundario, no condición para que el experimento se considere hecho.

Complementarias: SI-SDRi sobre la salida completa respecto del habla, SNR por
componentes y STOI de la salida completa. Conservar además STOI del componente de
voz transformado, identificado por separado; no confundir ambos estimandos.
PESQ no forma parte de esta campaña si no está instalado antes del freeze.
CP02 compara etiqueta correcta/permutada. CP10 verifica igualdad de mezclas.
La protección explícita se prueba con fixtures de desarrollo: bypass exacto y
predictor no invocado. No se interpreta como detección autónoma de alertas.

## Integridad e interpretación

Crear un recibo de apertura antes de la primera inferencia externa. No repetir
para mejorar resultados ni elegir subconjuntos después de verlos. Si hay un fallo
técnico, conservar recibo y parciales; documentar cualquier recuperación sin
ocultar el intento. Conservar resultados negativos. El benchmark Acer existente
permanece como evidencia de inferencia offline; esta campaña no mide latencia
física ni eficacia clínica. Actualizar la tesis distinguiendo evidencia histórica,
esta evaluación externa y condiciones del protocolo original no satisfechas.

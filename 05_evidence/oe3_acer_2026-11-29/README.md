# Benchmark M4 en Acer Nitro 5: 29/11/2026

Se conservan el reporte original y sus 1 300 filas de medición. Los percentiles se recalcularon a partir de `m4_forward_samples.csv` y coinciden con el reporte:

| Indicador | Resultado |
|---|---:|
| Muestras temporizadas | 1 300 |
| p50 | 5,7649 ms |
| p95 | 11,4765 ms |
| p99 | 16,689345 ms |
| RTF del modelo | 0,04202054 |

Checkpoint: `c0b34027fe1d4165b062f4145ca7173b3d547cedc39846e17298295e99fb1966`.

El dispositivo observado es Acer Nitro AN515-54, Intel Core i5-9300H. `hardware_observation.json` registra una comprobación posterior del equipo y su memoria, con fecha propia; **no rellena retrospectivamente** los campos de memoria/RSS que quedaron `null` en el reporte del benchmark.

Alcance: forward+gain M4 en bloques offline con contexto histórico, sobre características precalculadas de una señal determinista sintética y pesos reales. El cronómetro excluye STFT, extracción de características e iSTFT. Los chunks abarcan 16 hops y hay dependencia entre repeticiones. Estos números no demuestran captura/salida física, streaming ni latencia E2E menor de 20 ms.

La advertencia genérica del runner sobre mediciones de CI se conserva intacta en el JSON original. La procedencia local se documenta junto al reporte, sin reescribirlo. Este resultado acredita la medición de cómputo en el dispositivo; no prueba el rendimiento acústico de OE2.

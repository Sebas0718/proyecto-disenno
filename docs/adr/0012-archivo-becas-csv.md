# ADR-0012 · Archivo para Becas en CSV, detrás de un puerto

- **Estado:** aceptada (el formato exacto hay que confirmarlo con Becas)

## Contexto
"Generando el archivo que Becas acepta". El enunciado no especifica el formato.

## Decisión
- Puerto `ExportadorPlanilla` con `exportar(cierre) -> str`, `contenido(cierre) -> str`, `nombre_de_archivo(cierre) -> str` y `tipo_contenido() -> str`. Tanto la exportación al cerrar como la descarga HTTP pasan por este puerto.
- Adaptador `ExportadorCsvBecas`. Formato:
  - UTF-8, separador coma, punto decimal;
  - una fila por asistente;
  - columnas `anio, mes, asistente_id, nombre, categoria, horas_base, horas_con_recargo, horas_no_pagadas, monto_colones`.
- Al cerrar, el adaptador escribe el archivo en la carpeta `COMPULAB_ARCHIVOS`: es la copia de lo que se entregó a Planilla. Si no se puede escribir, el cierre se revierte (CU-19, extensión 7a).
- La **descarga** no depende de esa copia: el CSV se **regenera** desde el cierre guardado. Como el cierre es inmutable, el archivo siempre es idéntico, y cualquier réplica lo puede servir sin compartir disco.
- Las horas se muestran con dos decimales; el monto se calcula con los **minutos** exactos, así que `horas × tarifa` puede diferir en céntimos del monto (por ejemplo, 20 minutos se muestran como 0,33 h).

## Alternativas consideradas
| Alternativa | Por qué no |
|-------------|------------|
| Excel (.xlsx) | Agrega una biblioteca. El CSV se abre igual en cualquier hoja de cálculo. |
| JSON | Es menos amigable para una oficina. |
| Servir la descarga desde el archivo en disco | Obliga a compartir almacenamiento entre réplicas (AC-02). |

## Consecuencias
Si Becas pide otro formato, se escribe otro adaptador y se cambia **una línea** en
`compulab/api/composicion.py`.

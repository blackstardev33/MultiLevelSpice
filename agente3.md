Objetivo general:
Extender la app `spice_runner` para convertirla en un editor/controlador SPICE web limpio dentro de Django, capaz de:

1. cargar o recibir netlists SPICE;
2. parametrizar y controlar simulaciones desde formularios web;
3. generar o actualizar el bloque de análisis SPICE (`.op`, `.dc`, `.ac`, `.tran`, `.options`);
4. ejecutar ngspice;
5. mostrar estado, archivos generados, netlist final y resultados básicos interpretados.

Estado actual asumido:
Ya existe una app `spice_runner` funcional con:

* listado de simulaciones;
* creación de simulaciones desde textarea o archivo;
* ejecución de ngspice en batch mode;
* generación de carpeta por corrida;
* persistencia de `input.cir`, `output.log`, `output.raw`;
* detalle de simulación con log, archivos y parser de inspección;
* integración comprobada con `ngspice_con.exe` o ejecutable configurable.

Meta de esta nueva etapa:
Pasar de “Django ejecuta netlists SPICE” a “Django controla simulaciones SPICE mediante un editor limpio y formularios estructurados”.

No implementar todavía:

* integración Eagle → SPICE;
* componentes abstractos avanzados;
* XSPICE;
* Verilog-A;
* parseo profundo de `.raw`;
* gráficos complejos de formas de onda;
* editor esquemático visual;
* motor SVG de circuito;
* comparación avanzada de corridas.

Principios de diseño:

* mantener la app limpia y modular;
* separar claramente:

  * netlist base;
  * parámetros editables;
  * configuración de simulación;
  * ejecución;
  * interpretación visual;
* no depender de edición libre del netlist como único método;
* permitir preview antes de simular.

Arquitectura objetivo:

1. El usuario puede usar:

   * netlist libre como hoy;
   * o plantilla SPICE parametrizada.
2. El usuario configura:

   * parámetros del circuito;
   * tipo de simulación;
   * opciones numéricas del solver.
3. Django genera:

   * netlist resuelto;
   * bloque `.options`;
   * bloque de análisis.
4. El usuario puede:

   * actualizar preview del netlist;
   * o ejecutar simulación.
5. La vista detalle muestra:

   * configuración usada;
   * netlist final;
   * log;
   * interpretación del netlist;
   * interpretación del log;
   * estado de la corrida.

======================================================================
FASE 1 — SOPORTE A PLANTILLAS SPICE PARAMETRIZADAS
==================================================

Objetivo:
Permitir trabajar con plantillas de netlist parametrizadas en vez de depender siempre de texto fijo.

Implementar:

1. Modelo `SpiceTemplate`
   Campos sugeridos:

* `name`
* `description`
* `netlist_template`
* `created_at`

2. Modelo `SpiceTemplateParameter`
   Campos sugeridos:

* `template`
* `name`
* `label`
* `default_value`
* `value_type` (`string`, `float`, `int`, `spice_value`)
* `required`
* `help_text`
* `sort_order`

3. Extender `SpiceSimulation`
   Agregar campos:

* `template` nullable
* `resolved_netlist_text`
* `parameter_snapshot_json`

4. Soporte a placeholders
   Usar placeholders tipo:

* `{{VIN_DC}}`
* `{{R1_VALUE}}`
* `{{L1_VALUE}}`
* `{{C1_VALUE}}`
* `{{TRAN_STEP}}`
* `{{TRAN_STOP}}`

5. Servicio `template_renderer.py`
   Función sugerida:
   `render_spice_template(template_text: str, parameters: dict) -> str`

Responsabilidades:

* reemplazar placeholders;
* validar faltantes;
* detectar placeholders no resueltos;
* devolver netlist final.

6. Formulario dinámico para parámetros
   Si una simulación usa plantilla:

* mostrar inputs generados desde `SpiceTemplateParameter`;
* usar defaults;
* validar obligatorios.

7. Snapshot de parámetros
   Guardar en cada corrida:

* los parámetros usados;
* sus valores efectivos;
* preferiblemente en JSON.

8. Plantilla inicial de ejemplo
   Crear una plantilla de prueba para filtro RLC pasa-bajo.

Ejemplo:

```spice id="4pj82v"
* RLC low-pass test
V1 in 0 DC {{VIN_DC}} AC 1
R1 in n1 {{R1_VALUE}}
L1 n1 out {{L1_VALUE}}
C1 out 0 {{C1_VALUE}}

.op
.ac dec 10 1 100k
.tran {{TRAN_STEP}} {{TRAN_STOP}}
.end
```

Parámetros de ejemplo:

* `VIN_DC`
* `R1_VALUE`
* `L1_VALUE`
* `C1_VALUE`
* `TRAN_STEP`
* `TRAN_STOP`

Resultado esperado de esta fase:

* el usuario puede elegir una plantilla;
* editar parámetros;
* generar un netlist resuelto;
* guardar el netlist final y los parámetros usados.

======================================================================
FASE 2 — PANEL DE CONTROL DE SIMULACIÓN ESTILO EAGLE
====================================================

Objetivo:
Implementar una interfaz web inspirada en el panel SPICE de Eagle, con controles limpios para configurar el análisis y opciones del solver.

La interfaz debe emular la lógica del ejemplo visual:

* panel izquierdo: tipo de simulación y parámetros principales;
* panel derecho superior: opciones DC;
* panel derecho inferior: opciones transitorias;
* botones inferiores: `Update Netlist` y `Simulate`.

No buscar copia visual exacta.
Sí reproducir:

* estructura funcional;
* agrupación por secciones;
* radios;
* inputs compactos;
* selects;
* botones de reset por bloque.

Implementar:

1. Modelo `SpiceSimulationConfig`
   Puede ser OneToOne con `SpiceSimulation`.

Campos sugeridos:

* `simulation_type` (`op`, `dc`, `ac`, `tran`)
* `dc_source`
* `dc_start_value`
* `dc_end_value`
* `ac_sweep_type`
* `ac_start_freq`
* `ac_end_freq`
* `tran_start_time`
* `tran_stop_time`
* `tran_tmax`
* `num_points`
* `max_num_points`
* `temperature_c`
* `abstol`
* `gmin`
* `pivrel`
* `itl1`
* `itl2`
* `pivtol`
* `reltol`
* `vntol`
* `rshunt`
* `chgtol`
* `itl4`
* `method`
* `srcsteps`
* `trtol`

2. Formulario `SpiceSimulationControlForm`
   Debe renderizar:

* radio `Operating Point`
* radio `DC Sweep`
* radio `AC Sweep`
* radio `Transient`

Subcampos:

A. Operating Point

* sin parámetros extra visibles

B. DC Sweep

* `source`
* `start_value`
* `end_value`

C. AC Sweep

* `sweep_type` (`Dec`, `Oct`, `Lin`)
* `start_freq`
* `end_freq`

D. Transient

* `start_time`
* `stop_time`
* `tmax`

Campos globales inferiores:

* `num_points`
* `max_num_points`
* `temperature_c`

Caja “DC Sim Options”:

* `abstol`
* `gmin`
* `pivrel`
* `itl1`
* `itl2`
* `pivtol`
* `reltol`
* `vntol`
* `rshunt`

Caja “Transient Sim Options”:

* `chgtol`
* `itl4`
* `method`
* `srcsteps`
* `trtol`

Botones locales:

* Reset por bloque

Botones principales:

* `Update Netlist`
* `Simulate`

3. Defaults iniciales
   Cargar por defecto:

* `abstol = 1e-12`
* `gmin = 1e-12`
* `pivrel = 1e-3`
* `itl1 = 100`
* `itl2 = 50`
* `pivtol = 1e-13`
* `reltol = 1e-3`
* `vntol = 1e-6`
* `rshunt = OFF`
* `chgtol = 1e-15`
* `itl4 = 10`
* `method = TRAP`
* `srcsteps = 0`
* `trtol = 7`
* `num_points = 500`
* `max_num_points = 2000`
* `temperature_c = 25.0`
* `ac_sweep_type = Dec`
* `ac_start_freq = 1`
* `ac_end_freq = 10K`

4. Validaciones

* `simulation_type = op`: no exigir extras
* `simulation_type = dc`: exigir `source`, `start`, `end`
* `simulation_type = ac`: exigir `type`, `start_freq`, `end_freq`
* `simulation_type = tran`: exigir `stop_time`; `start_time` y `tmax` opcionales
* `temperature_c` numérico
* aceptar formato SPICE:

  * `1e-12`
  * `10k`
  * `1Meg`
  * `0.1ms`
* `stop_time > start_time` cuando ambos existan

5. Vista de control
   Crear una vista tipo:

* `/spice/<id>/control/`
  o integrarla elegantemente al detalle actual.

Debe mostrar:

* panel estilo Eagle;
* preview del bloque SPICE generado;
* preview del netlist final resuelto;
* botones:

  * `Update Netlist`
  * `Simulate`

6. Estilo visual
   Usar:

* fieldsets o cards
* layout de dos columnas
* panel izquierdo ancho
* panel derecho en dos cajas
* inputs compactos
* HTML/CSS simple
* JavaScript mínimo opcional solo para mostrar/ocultar secciones y reset parcial

======================================================================
FASE 3 — GENERACIÓN DEL BLOQUE DE CONTROL SPICE
===============================================

Objetivo:
Generar de forma estructurada las sentencias SPICE de análisis y las opciones del solver según el formulario web.

Implementar:

1. Servicio `control_block_builder.py`
   Función sugerida:
   `build_simulation_commands(config) -> dict`

Debe generar:

* lista de líneas `.options`
* línea de análisis (`.op`, `.dc`, `.ac`, `.tran`)
* texto final del bloque SPICE

2. Reglas de generación

A. Operating Point

```spice id="dh6ewl"
.op
```

B. DC Sweep

```spice id="4z7nln"
.dc V1 0 5 0.01
```

Nota importante:
`.dc` necesita step real.
Como la UI de referencia no lo muestra claramente:

* derivar el `step` a partir de `# Points`
  o
* agregar campo oculto/derivado internamente.

Recomendación:
Calcular automáticamente:
`step = (end - start) / num_points`
si ambos son numéricos y compatibles.

C. AC Sweep

```spice id="n8z1hq"
.ac dec 500 1 10k
```

Mapear `num_points` al parámetro de puntos.

D. Transient

```spice id="a1d5l8"
.tran 0.1ms 50ms 0 1ms
```

Mapeo sugerido:

* paso = derivado de `stop_time / num_points` o configurable
* `start_time`
* `stop_time`
* `tmax`

Definir claramente una estrategia consistente si el usuario no entrega paso explícito.

3. Generación de `.options`
   Ejemplo:

```spice id="84spnj"
.options abstol=1e-12 gmin=1e-12 pivrel=1e-3 itl1=100 itl2=50 pivtol=1e-13 reltol=1e-3 vntol=1e-6
.options chgtol=1e-15 itl4=10 method=trap srcsteps=0 trtol=7
```

4. Preview del bloque
   `Update Netlist` debe:

* validar formulario;
* generar bloque `.options` + análisis;
* mostrarlo en pantalla;
* no ejecutar ngspice.

======================================================================
FASE 4 — CONSTRUCCIÓN DEL NETLIST FINAL
=======================================

Objetivo:
Integrar plantilla, parámetros de circuito y configuración de simulación en un netlist final realmente ejecutable.

Implementar:

1. Estrategia de ensamblaje
   El netlist final debe construirse desde:

* circuito base o plantilla resuelta;
* bloque `.options`;
* bloque de análisis;
* `.end`

2. Regla importante
   Mantener el circuito base intacto y reemplazar o regenerar solo el bloque de simulación.

3. Servicio sugerido
   Archivo:

* `netlist_builder.py`

Función:
`build_final_netlist(base_netlist: str, rendered_template: str, control_block: str) -> str`

Responsabilidades:

* evitar múltiples `.end`
* evitar análisis duplicados
* concatenar limpiamente
* devolver netlist final

4. Persistencia
   Guardar en `SpiceSimulation`:

* `resolved_netlist_text`
* comando ejecutado
* snapshot de parámetros
* snapshot de configuración de simulación si hace falta

5. Preview del netlist final
   La vista debe mostrar:

* bloque generado
* netlist final efectivo

======================================================================
FASE 5 — EJECUCIÓN Y FLUJO DE BOTONES
=====================================

Objetivo:
Conectar el editor con el runner actual de ngspice.

Implementar:

1. Acción `Update Netlist`

* no ejecuta ngspice
* actualiza preview del bloque SPICE
* actualiza preview del netlist final
* guarda temporalmente si hace falta
* mantiene al usuario en la misma pantalla

2. Acción `Simulate`

* valida parámetros y configuración
* genera netlist final
* guarda netlist final
* ejecuta ngspice con el runner actual
* redirige al detalle o actualiza la vista con resultado

3. Runner actual
   Reutilizar el servicio existente de ejecución batch con:

* working dir por simulación
* `input.cir`
* `output.log`
* `output.raw`
* captura de stdout/stderr/return code

4. Integración con detalle existente
   El detalle de simulación debe seguir mostrando:

* estado;
* archivos generados;
* lectura lógica del netlist;
* tabla de fuentes;
* análisis solicitados;
* componentes;
* resumen de log;
* bloques de datos;
* tabla `Node / Voltage`;
* netlist original;
* stdout/stderr;
* output.log crudo.

Además agregar:

* plantilla usada;
* parámetros usados;
* configuración de simulación usada;
* bloque SPICE generado;
* netlist final usado.

======================================================================
FASE 6 — COMPARACIÓN BÁSICA ENTRE CORRIDAS
==========================================

Objetivo:
Preparar la iteración futura permitiendo comparar simulaciones sin implementar todavía diff avanzado.

Implementar:

1. Comparación simple entre dos corridas
   Mostrar:

* plantilla usada
* parámetros usados
* configuración de simulación
* estado
* return code
* tiempos si están disponibles

2. Tabla de diferencias
   Comparar:

* parámetros de plantilla
* tipo de simulación
* opciones de solver
* temperatura
* rangos o tiempos

No implementar todavía:

* diff gráfico
* comparación de `.raw`
* overlays de curvas

======================================================================
FASE 7 — TESTS Y CRITERIOS DE CALIDAD
=====================================

Agregar tests para:

1. Plantillas

* render correcto de placeholders
* detección de faltantes
* detección de placeholders no resueltos

2. Formulario de control

* render con defaults
* validación por tipo de simulación

3. Generación de bloque SPICE

* `.op`
* `.dc`
* `.ac`
* `.tran`
* `.options`

4. Construcción de netlist final

* sin duplicar `.end`
* sin duplicar análisis
* inserción correcta del bloque

5. Ejecución

* `Update Netlist` no ejecuta ngspice
* `Simulate` sí ejecuta ngspice
* persistencia de `resolved_netlist_text`
* persistencia de snapshot de parámetros
* persistencia de config

6. Integración de vistas

* vista de control renderiza correctamente
* detalle muestra parámetros/config usados

Criterios de aceptación finales:

1. el usuario puede elegir entre netlist libre o plantilla parametrizada;
2. el usuario puede editar parámetros del circuito;
3. el usuario puede controlar el tipo de simulación desde un panel estilo Eagle;
4. `Update Netlist` muestra preview del bloque SPICE y del netlist final;
5. `Simulate` ejecuta ngspice con ese netlist final;
6. el detalle muestra claramente:

   * plantilla,
   * parámetros,
   * configuración,
   * netlist final,
   * log,
   * estado,
   * archivos generados.

Notas importantes:

* usar la imagen de Eagle solo como referencia estructural, no como plantilla rígida;
* no meter todavía integración con Eagle import;
* no meter todavía representación esquemática;
* mantener el código limpio y extensible para:

  * integración Eagle → SPICE,
  * componentes abstractos,
  * exportación hacia análisis térmico,
  * comparación avanzada,
  * futuras capas del proyecto.

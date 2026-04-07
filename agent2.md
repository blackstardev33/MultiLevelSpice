Objetivo:
Integrar Django con ngspice para una prueba funcional mínima donde la aplicación web pueda:

1. cargar un netlist SPICE desde el navegador,
2. ejecutar ngspice desde Django,
3. capturar log, estado de ejecución y archivos de salida,
4. mostrar resultados básicos en una página web.

Decisión técnica de esta etapa:

* Usar `ngspice` como ejecutable externo en batch mode.
* No usar shared library todavía.
* No integrar aún la importación Eagle con la generación SPICE.
* No parsear formas de onda complejas todavía.
* Priorizar prueba de conexión entre Django y ngspice.

Fundamento técnico:

* ngspice soporta batch mode con comandos como `ngspice -b -r salida.raw -o salida.log circuito.cir`.
* Python permite ejecutar procesos externos y capturar su salida con `subprocess`.
* Django soporta formularios y subida de archivos para operar desde navegador.

Alcance del MVP:

* Subir o pegar un netlist SPICE.
* Guardar el netlist en disco.
* Ejecutar ngspice con ese netlist.
* Guardar `.log` y `.raw`.
* Mostrar en web:

  * netlist original
  * comando ejecutado
  * código de retorno
  * contenido del log
  * rutas de archivos generados
  * estado: success / error

Tecnologías:

* Django
* Python estándar
* `subprocess`
* SQLite
* HTML simple
* CSS mínimo

No usar todavía:

* Celery
* WebSockets
* Parseo de `.raw`
* XSPICE
* Verilog-A
* ngspice shared library
* Frontend complejo

Arquitectura:

1. Usuario entra a una página web.
2. Puede elegir entre:

   * pegar netlist en un textarea
   * subir archivo `.cir`, `.sp`, `.net`
3. Django guarda una corrida de simulación.
4. Django escribe el netlist en un archivo temporal o en carpeta de trabajo.
5. Django ejecuta ngspice en batch mode.
6. Django guarda:

   * stdout
   * stderr
   * return code
   * archivo `.log`
   * archivo `.raw`
7. Django muestra todo en una vista de resultados.

Estructura sugerida:

* Proyecto Django existente o nuevo
* App nueva: `spice_runner`

Modelos Django sugeridos:

1. `SpiceSimulation`
   Campos:

* `name`
* `created_at`
* `status` (pending, running, success, error)
* `source_type` (text, upload)
* `netlist_text`
* `uploaded_netlist`
* `working_dir`
* `netlist_path`
* `log_path`
* `raw_path`
* `stdout_text`
* `stderr_text`
* `return_code`
* `command_line`
* `error_message`

Formularios:

1. `SpiceSimulationForm`
   Campos:

* `name`
* `netlist_text`
* `uploaded_netlist`

Reglas:

* permitir uno de los dos:

  * texto pegado
  * archivo subido
* si ambos existen, preferir archivo o definir regla explícita
* validar extensión si es archivo
* validar que el netlist no esté vacío

Vistas:

1. `simulation_create`

* GET: mostrar formulario
* POST:

  * validar entrada
  * crear registro `SpiceSimulation`
  * guardar netlist en disco
  * ejecutar ngspice
  * redirigir a detalle

2. `simulation_detail`

* mostrar:

  * nombre
  * fecha
  * estado
  * netlist
  * comando
  * return code
  * stdout
  * stderr
  * log
  * enlaces/rutas de archivos generados

3. `simulation_list`

* listado simple de corridas

Servicio principal:
Crear un servicio por ejemplo `services/ngspice_runner.py` con función:

`run_ngspice(simulation: SpiceSimulation) -> SpiceSimulation`

Responsabilidades:

* crear carpeta de trabajo para la simulación
* escribir netlist a archivo, por ejemplo `input.cir`
* definir rutas:

  * `output.log`
  * `output.raw`
* construir comando:

  * `ngspice -b -r output.raw -o output.log input.cir`
* ejecutar con `subprocess.run(...)`
* capturar:

  * `stdout`
  * `stderr`
  * `returncode`
* actualizar el modelo
* marcar estado final

Recomendaciones de implementación:

* usar `subprocess.run([...], capture_output=True, text=True, cwd=working_dir)`
* no usar `shell=True`
* manejar timeout razonable
* si ngspice no está instalado o no existe en PATH, registrar error claro
* si el proceso falla, guardar stderr y return code
* si la corrida termina pero no existe `.raw` o `.log`, registrar advertencia

Carpeta de trabajo:
Cada corrida debe tener una carpeta propia, por ejemplo:
`media/spice_runs/<simulation_id>/`

Archivos esperados:

* `input.cir`
* `output.log`
* `output.raw`

Plantillas HTML:

1. `simulation_form.html`

* formulario con:

  * nombre
  * textarea netlist
  * file input
  * botón ejecutar

2. `simulation_detail.html`
   Mostrar:

* datos generales
* netlist dentro de bloque `<pre>`
* log dentro de bloque `<pre>`
* stdout dentro de bloque `<pre>`
* stderr dentro de bloque `<pre>`
* estado final destacado
* tabla de metadatos

3. `simulation_list.html`

* tabla con:

  * id
  * nombre
  * fecha
  * estado
  * return code
  * enlace a detalle

Primer netlist de prueba:
Usar un circuito extremadamente simple para validar integración, por ejemplo un RLC pasa-bajo con fuente.

Ejemplo de netlist:

```spice
* RLC low-pass test
V1 in 0 DC 5 AC 1
R1 in n1 100
L1 n1 out 1m
C1 out 0 10u

.op
.ac dec 10 1 100k
.tran 0.1ms 50ms
.end
```

Resultado esperado del MVP:

* el usuario abre Django en navegador
* pega o sube un netlist
* presiona ejecutar
* Django corre ngspice
* la web muestra si funcionó
* la web muestra el log y archivos generados

Manejo de errores obligatorio:

* netlist vacío
* ngspice no instalado
* fallo de ejecución
* timeout
* archivo inválido
* error de permisos de escritura

Extensión preparada para fase siguiente:
Dejar el código organizado para luego agregar:

* parámetros web que modifiquen el netlist antes de ejecutar
* plantillas de simulación
* parseo del `.raw`
* gráficos en navegador
* integración con importación Eagle
* conversión a modelos SPICE

Criterios de aceptación:

1. desde la web se puede ejecutar al menos un netlist válido;
2. se guardan `.cir`, `.log` y `.raw`;
3. el usuario ve el log y estado en navegador;
4. los errores quedan visibles y trazables;
5. la estructura queda lista para una futura capa de generación automática de netlists.

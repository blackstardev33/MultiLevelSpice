Objetivo:
Construir una app Django de inspección de exports Eagle v9.x para esquemáticos, enfocada en cargar archivos exportados, parsearlos, relacionarlos con la librería `.lbr`, y visualizarlos en el navegador en páginas separadas.

Alcance de esta primera etapa:
No implementar simulación SPICE aún.
No convertir DXF a visualización todavía.
No generar esquemático visual todavía.
Solo cargar, parsear, relacionar y mostrar datos estructurados en web.

Archivos de entrada a soportar en esta etapa:

* `partlist` (texto plano)
* `pinlist` (texto plano)
* `netlist` (texto plano)
* `bom` (texto plano)
* `untitled.lbr` (XML Eagle library)
* opcional: `netscript.scr`
* opcional: `untitled_ReplaceLibParts.scr`

Archivos que deben ignorarse por ahora:

* `Spicenetlist`
* `untitled.dxf`

Tecnologías:

* Django
* Python estándar
* SQLite para pruebas
* plantillas HTML simples
* sin frontend complejo
* CSS mínimo, enfoque funcional

Requerimiento principal:
La app debe permitir abrir archivos exportados por Eagle y mostrarlos en páginas web separadas, además de construir un match entre las partes del circuito y los elementos de la librería.

Modelo conceptual:

1. Un proyecto contiene un conjunto de archivos Eagle exportados.
2. Los archivos son parseados y transformados a tablas internas.
3. La librería `.lbr` se parsea por XML.
4. Cada parte del esquemático debe intentar hacer match con un deviceset/device/package de la librería.
5. El usuario debe poder navegar por componentes, nets, pines y resultados del match.

Tareas:

1. Crear proyecto Django y app principal

* Crear proyecto Django
* Crear app llamada por ejemplo `eagle_import`
* Configurar SQLite
* Crear vista inicial con listado de proyectos importados

2. Implementar carga de archivos

* Crear formulario web para subir múltiples archivos
* Permitir asociar los archivos a un “import job” o “project”
* Guardar archivos originales en disco o media folder
* Detectar archivo por nombre y/o contenido
* Clasificar tipos: partlist, pinlist, netlist, bom, lbr, script

3. Implementar parser de `partlist`

* Saltar encabezados hasta la tabla real
* Parsear columnas:

  * Part
  * Value
  * Device
  * Package
  * Library
  * Sheet
* Guardar registros normalizados en base de datos

4. Implementar parser de `pinlist`

* Saltar encabezados
* Parsear columnas:

  * Part
  * Pad
  * Pin
  * Dir
  * Net
* Guardar registros normalizados

5. Implementar parser de `netlist`

* Saltar encabezados
* Detectar bloques por nombre de net
* Asociar líneas indentadas al net actual
* Parsear columnas:

  * Net
  * Part
  * Pad
  * Pin
  * Sheet
* Guardar registros normalizados

6. Implementar parser de `bom`

* Parsear tabla tabulada o por columnas
* Extraer:

  * Part
  * Value
  * Device
  * Package
  * Description
  * PROD_ID
  * VALUE
* Guardar como metadatos complementarios de parte

7. Implementar parser XML de `.lbr`

* Usar `xml.etree.ElementTree`
* Parsear:

  * packages
  * symbols
  * devicesets
* Para cada deviceset, parsear:

  * nombre
  * prefix
  * uservalue
* Para cada device dentro de deviceset, parsear:

  * name
  * package
* Para cada connect:

  * gate
  * pin
  * pad
* Para cada technology attribute:

  * name
  * value

8. Implementar motor de match entre esquemático y librería

* Para cada parte del esquemático:

  * usar `Device`, `Package` y `Library` desde partlist
  * buscar candidate devicesets de la librería
  * buscar device compatible por package
  * si hay coincidencia, guardar match
* Agregar nivel de confianza:

  * exacto
  * probable
  * ambiguo
  * no encontrado
* Guardar notas del match

9. Crear vistas web separadas

* Página “Partes”
* Página “Pines”
* Página “Nets”
* Página “BOM”
* Página “Librería”
* Página “Matches”
* Página detalle de una parte, mostrando:

  * datos del partlist
  * datos de pinlist
  * nets asociadas
  * BOM asociado
  * deviceset/device/package encontrado en librería
  * tabla pin ↔ pad

10. Crear representación útil para inspección

* Mostrar tablas HTML simples
* Agregar filtros básicos por texto
* Permitir exportar JSON por sección
* Agregar botones:

  * “Ver partes”
  * “Ver nets”
  * “Ver pines”
  * “Ver librería”
  * “Ver match”

11. Crear formato interno normalizado
    Crear modelos de Django para:

* ImportProject
* UploadedArtifact
* SchematicPart
* SchematicPin
* SchematicNetConnection
* BomEntry
* LibraryDeviceset
* LibraryDevice
* LibraryConnect
* LibraryAttribute
* PartLibraryMatch

12. Implementar comando de gestión o servicio de importación

* Crear una función o servicio central `import_eagle_exports(project_id)`
* Esta función debe:

  * localizar archivos
  * parsearlos en orden
  * poblar base de datos
  * correr el proceso de match
  * registrar errores o advertencias

13. Manejo de errores

* Si falta `partlist`, seguir con advertencia
* Si falta `pinlist`, seguir con advertencia
* Si falta `netlist`, seguir con advertencia
* Si falta `.lbr`, omitir match y mostrar advertencia
* Si un archivo no parsea, registrar detalle en pantalla

14. Resultado esperado de esta etapa
    Al abrir el navegador, el usuario puede:

* subir exports Eagle
* ver tablas parseadas
* inspeccionar partes, pines y nets
* ver librería importada
* comprobar qué componentes del esquema hacen match con la librería
* revisar pin-to-pad mapping

Restricciones:

* No inventar simulación todavía
* No procesar DXF todavía
* No usar JavaScript pesado
* No usar OCR
* Mantener el código limpio, modular y fácil de extender para una fase posterior de simulación

Criterios de calidad:

* Parseadores separados por tipo de archivo
* Código legible
* Manejo claro de errores
* Modelos simples pero extensibles
* Vistas funcionales en navegador
* Base lista para una futura fase de conversión a formato interno para simulación

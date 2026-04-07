# Eagle Inspector

App Django para inspeccionar exports de Eagle v9.x en una primera etapa funcional:

- Carga múltiple de `partlist`, `pinlist`, `netlist`, `bom` y `.lbr`.
- Ignora `Spicenetlist` y DXF por ahora.
- Parseo normalizado a SQLite.
- Match de partes contra `deviceset/device/package` de la librería Eagle.
- Páginas separadas para partes, pines, nets, BOM, librería, matches y detalle de parte.
- Filtro textual y exportación JSON por sección con `?format=json`.
- MVP SPICE separado en `/spice/`: pega o sube un netlist, ejecuta `ngspice` en batch mode y muestra log/stdout/stderr.

## Uso

```powershell
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Luego abrir `http://127.0.0.1:8000/` y subir los exports de Eagle.

Para probar SPICE, abrir `http://127.0.0.1:8000/spice/`. Por defecto usa `spice_source/ngSpice64/bin/ngspice_con.exe`; se puede sobrescribir con la variable de entorno `NGSPICE_EXECUTABLE`.

El flujo avanzado permite crear una corrida desde una plantilla parametrizada y luego abrir `Control SPICE` para:

- editar parámetros de la plantilla;
- elegir `.op`, `.dc`, `.ac` o `.tran`;
- generar `.options` y el bloque de análisis;
- usar `Update Netlist` para previsualizar sin ejecutar;
- usar `Simulate` para ejecutar ngspice con el netlist final;
- comparar dos corridas desde `/spice/compare/`.

También se puede reimportar un proyecto existente:

```powershell
python manage.py import_eagle_exports <project_id>
```

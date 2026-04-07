import re


COMPONENT_KINDS = {
    "R": "Resistencia",
    "C": "Capacitor",
    "L": "Inductor",
    "V": "Fuente de voltaje",
    "I": "Fuente de corriente",
    "D": "Diodo",
    "Q": "BJT",
    "M": "MOSFET",
    "X": "Subcircuito",
}


def inspect_spice_run(netlist_text, log_text):
    return {
        "netlist": inspect_netlist(netlist_text),
        "log": inspect_ngspice_log(log_text),
    }


def inspect_netlist(netlist_text):
    lines = [line.strip() for line in (netlist_text or "").splitlines()]
    non_empty = [line for line in lines if line]
    title = non_empty[0] if non_empty else ""
    body_lines = non_empty[1:] if non_empty else []

    sources = []
    components = []
    analyses = []
    directives = []

    for line in body_lines:
        if line.startswith("*"):
            continue
        if line.startswith("."):
            analysis = _parse_analysis(line)
            if analysis:
                analyses.append(analysis)
            elif line.lower() != ".end":
                directives.append({"raw": line, "description": "Directiva SPICE no clasificada"})
            continue

        tokens = line.split()
        if not tokens:
            continue
        prefix = tokens[0][0].upper()
        if prefix in {"V", "I"}:
            sources.append(_parse_source(tokens, line, prefix))
        elif prefix in COMPONENT_KINDS:
            components.append(_parse_component(tokens, line, prefix))
        else:
            components.append(
                {
                    "name": tokens[0],
                    "kind": "Elemento no clasificado",
                    "nodes": " ".join(tokens[1:-1]),
                    "value": tokens[-1] if len(tokens) > 1 else "",
                    "raw": line,
                    "description": "Elemento SPICE no clasificado por prefijo.",
                }
            )

    return {
        "title": title,
        "sources": sources,
        "components": components,
        "analyses": analyses,
        "directives": directives,
    }


def inspect_ngspice_log(log_text):
    lines = (log_text or "").splitlines()
    metadata = []
    data_blocks = []
    node_voltage_rows = []
    pending_columns = None

    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue

        if "No compatibility mode selected" in stripped:
            metadata.append({"name": "Modo de compatibilidad", "value": "No seleccionado"})
        elif stripped.startswith("Circuit:"):
            metadata.append({"name": "Circuito", "value": stripped.split(":", 1)[1].strip()})
        elif "raw file" in stripped.lower():
            metadata.append({"name": "Archivo raw", "value": stripped})
        elif "Doing analysis at TEMP" in stripped:
            metadata.append({"name": "Temperatura", "value": stripped})
        elif stripped.startswith("Using ") and "Direct Linear Solver" in stripped:
            metadata.append({"name": "Solver", "value": stripped})
        elif stripped.startswith("Total analysis time"):
            metadata.append({"name": "Tiempo de análisis", "value": stripped.split("=", 1)[-1].strip()})
        elif stripped.startswith("Total elapsed time"):
            metadata.append({"name": "Tiempo total", "value": stripped.split("=", 1)[-1].strip()})

        columns_match = re.search(r"No\.\s+of\s+Data\s+Columns\s*:\s*(\d+)", stripped)
        if columns_match:
            pending_columns = int(columns_match.group(1))
            continue

        rows_match = re.search(r"No\.\s+of\s+Data\s+Rows\s*:\s*(\d+)", stripped)
        if rows_match:
            label = f"Bloque de datos {len(data_blocks) + 1}"
            data_blocks.append(
                {
                    "label": label,
                    "columns": pending_columns,
                    "rows": int(rows_match.group(1)),
                    "description": _describe_data_block(pending_columns, int(rows_match.group(1))),
                }
            )
            pending_columns = None
            continue

        if stripped == "Node                                   Voltage":
            node_voltage_rows = _parse_node_voltage_table(lines[index + 2 :])

    return {
        "metadata": metadata,
        "data_blocks": data_blocks,
        "node_voltage_rows": node_voltage_rows,
    }


def _parse_source(tokens, raw, prefix):
    dc_value = ""
    ac_value = ""
    waveform = ""
    params = tokens[3:] if len(tokens) > 3 else []
    index = 0
    while index < len(params):
        token = params[index]
        upper = token.upper()
        if upper == "DC" and index + 1 < len(params):
            dc_value = params[index + 1]
            index += 2
            continue
        if upper == "AC" and index + 1 < len(params):
            ac_value = params[index + 1]
            index += 2
            continue
        if upper.startswith(("SIN", "PULSE", "PWL", "EXP", "SFFM")):
            waveform = " ".join(params[index:])
            break
        index += 1

    return {
        "name": tokens[0],
        "kind": COMPONENT_KINDS[prefix],
        "positive_node": tokens[1] if len(tokens) > 1 else "",
        "negative_node": tokens[2] if len(tokens) > 2 else "",
        "dc": dc_value,
        "ac": ac_value,
        "waveform": waveform,
        "raw": raw,
        "description": _source_description(prefix, dc_value, ac_value, waveform),
    }


def _parse_component(tokens, raw, prefix):
    value = tokens[-1] if len(tokens) > 1 else ""
    nodes = tokens[1:-1] if len(tokens) > 2 else tokens[1:]
    return {
        "name": tokens[0],
        "kind": COMPONENT_KINDS[prefix],
        "nodes": " - ".join(nodes),
        "value": value,
        "raw": raw,
        "description": f"{COMPONENT_KINDS[prefix]} conectada entre {', '.join(nodes)} con valor {value}.",
    }


def _parse_analysis(line):
    tokens = line.split()
    command = tokens[0].lower()
    if command == ".op":
        return {
            "command": ".op",
            "type": "Punto de operación",
            "parameters": "",
            "description": "Calcula el estado DC inicial del circuito.",
            "raw": line,
        }
    if command == ".ac":
        sweep = tokens[1] if len(tokens) > 1 else ""
        points = tokens[2] if len(tokens) > 2 else ""
        start = tokens[3] if len(tokens) > 3 else ""
        stop = tokens[4] if len(tokens) > 4 else ""
        return {
            "command": ".ac",
            "type": "Barrido en frecuencia",
            "parameters": f"{sweep} {points} {start} {stop}".strip(),
            "description": f"Barrido {sweep} con {points} puntos desde {start} Hz hasta {stop} Hz.",
            "raw": line,
        }
    if command == ".tran":
        step = tokens[1] if len(tokens) > 1 else ""
        stop = tokens[2] if len(tokens) > 2 else ""
        return {
            "command": ".tran",
            "type": "Transitorio",
            "parameters": f"paso {step}, duración {stop}".strip(", "),
            "description": f"Simula la evolución temporal con paso sugerido {step} hasta {stop}.",
            "raw": line,
        }
    if command == ".dc":
        return {
            "command": ".dc",
            "type": "Barrido DC",
            "parameters": " ".join(tokens[1:]),
            "description": "Barre una fuente o parámetro en DC.",
            "raw": line,
        }
    return None


def _source_description(prefix, dc_value, ac_value, waveform):
    kind = "voltaje" if prefix == "V" else "corriente"
    parts = []
    if dc_value:
        parts.append(f"{dc_value} {'VDC' if prefix == 'V' else 'ADC'}")
    if ac_value:
        parts.append(f"{ac_value} {'VAC' if prefix == 'V' else 'AAC'}")
    if waveform:
        parts.append(f"forma temporal {waveform}")
    if not parts:
        return f"Fuente independiente de {kind} sin parámetros explícitos."
    return f"Fuente independiente de {kind}: {', '.join(parts)}."


def _describe_data_block(columns, rows):
    if rows == 1:
        return "Resultado de un punto único, usualmente punto de operación o solución inicial."
    if columns:
        return f"Bloque tabular con {columns} variables y {rows} muestras."
    return f"Bloque tabular con {rows} muestras."


def _parse_node_voltage_table(lines):
    rows = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            if rows:
                break
            continue
        if stripped.startswith("-"):
            continue
        if stripped.startswith("No. of Data Rows"):
            break
        parts = stripped.split()
        if len(parts) < 2:
            break
        rows.append({"node": parts[0], "voltage": parts[-1]})
    return rows

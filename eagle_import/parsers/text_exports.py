from pathlib import Path


def read_export_text(path):
    raw = Path(path).read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _find_header(lines, labels):
    for index, line in enumerate(lines):
        if all(label in line for label in labels):
            return index, line
    raise ValueError(f"No se encontró encabezado con columnas: {', '.join(labels)}")


def _column_positions(header, labels):
    positions = []
    start_at = 0
    for label in labels:
        position = header.find(label, start_at)
        if position == -1:
            position = header.find(label)
        if position == -1:
            raise ValueError(f"No se encontró columna {label!r}")
        positions.append((label, position))
        start_at = position + len(label)
    return positions


def _slice_row(line, positions):
    values = {}
    for index, (label, start) in enumerate(positions):
        end = positions[index + 1][1] if index + 1 < len(positions) else None
        values[label] = line[start:end].strip()
    return values


def _parse_fixed_width_table(text, labels):
    lines = text.splitlines()
    header_index, header = _find_header(lines, labels)
    positions = _column_positions(header, labels)
    rows = []
    for line in lines[header_index + 1 :]:
        if not line.strip():
            continue
        rows.append(_slice_row(line, positions))
    return rows


def parse_partlist(path):
    labels = ["Part", "Value", "Device", "Package", "Library", "Sheet"]
    rows = _parse_fixed_width_table(read_export_text(path), labels)
    parsed = []
    for row in rows:
        part = row["Part"]
        if not part:
            continue
        parsed.append(
            {
                "part": part,
                "value": row["Value"],
                "device": row["Device"],
                "package": row["Package"],
                "library": row["Library"],
                "sheet": row["Sheet"],
            }
        )
    return parsed


def parse_pinlist(path):
    labels = ["Part", "Pad", "Pin", "Dir", "Net"]
    rows = _parse_fixed_width_table(read_export_text(path), labels)
    parsed = []
    current_part = ""
    for row in rows:
        if row["Part"]:
            current_part = row["Part"]
        if not current_part:
            continue
        parsed.append(
            {
                "part": current_part,
                "pad": row["Pad"],
                "pin": row["Pin"],
                "direction": row["Dir"],
                "net": row["Net"],
            }
        )
    return parsed


def parse_netlist(path):
    labels = ["Net", "Part", "Pad", "Pin", "Sheet"]
    rows = _parse_fixed_width_table(read_export_text(path), labels)
    parsed = []
    current_net = ""
    for row in rows:
        if row["Net"]:
            current_net = row["Net"]
        if not current_net or not row["Part"]:
            continue
        parsed.append(
            {
                "net": current_net,
                "part": row["Part"],
                "pad": row["Pad"],
                "pin": row["Pin"],
                "sheet": row["Sheet"],
            }
        )
    return parsed


def parse_bom(path):
    labels = ["Part", "Value", "Device", "Package", "Description", "PROD_ID", "VALUE"]
    text = read_export_text(path)
    try:
        rows = _parse_fixed_width_table(text, labels)
    except ValueError:
        return _parse_bom_whitespace_fallback(text)

    parsed = []
    for row in rows:
        part = row["Part"]
        if not part:
            continue
        parsed.append(
            {
                "part": part,
                "value": row["Value"],
                "device": row["Device"],
                "package": row["Package"],
                "description": row["Description"],
                "prod_id": row["PROD_ID"],
                "bom_value": row["VALUE"],
                "raw": " ".join(value for value in row.values() if value),
            }
        )
    return parsed


def _parse_bom_whitespace_fallback(text):
    lines = text.splitlines()
    header_index, _header = _find_header(lines, ["Part", "Device", "Package"])
    parsed = []
    for line in lines[header_index + 1 :]:
        if not line.strip():
            continue
        fields = line.split()
        if len(fields) < 4:
            continue
        part, value, device, package = fields[:4]
        tail = fields[4:]
        parsed.append(
            {
                "part": part,
                "value": value,
                "device": device,
                "package": package,
                "description": " ".join(tail),
                "prod_id": "",
                "bom_value": "",
                "raw": line,
            }
        )
    return parsed

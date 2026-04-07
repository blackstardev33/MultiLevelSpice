import re


SPICE_SUFFIXES = {
    "t": 1e12,
    "g": 1e9,
    "meg": 1e6,
    "k": 1e3,
    "m": 1e-3,
    "ms": 1e-3,
    "u": 1e-6,
    "us": 1e-6,
    "n": 1e-9,
    "ns": 1e-9,
    "p": 1e-12,
    "ps": 1e-12,
    "f": 1e-15,
    "fs": 1e-15,
    "hz": 1.0,
    "khz": 1e3,
    "mhz": 1e6,
    "ghz": 1e9,
}

OPTION_FIELDS = [
    "abstol",
    "gmin",
    "pivrel",
    "itl1",
    "itl2",
    "pivtol",
    "reltol",
    "vntol",
    "rshunt",
    "chgtol",
    "itl4",
    "method",
    "srcsteps",
    "trtol",
]


def build_simulation_commands(config) -> dict:
    config_data = _config_dict(config)
    option_lines = _build_options(config_data)
    analysis_line = _build_analysis(config_data)
    lines = [*option_lines, analysis_line]
    return {
        "option_lines": option_lines,
        "analysis_line": analysis_line,
        "control_block": "\n".join(line for line in lines if line),
    }


def parse_spice_number(value):
    text = str(value or "").strip()
    match = re.fullmatch(r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?)([A-Za-z]*)", text, re.IGNORECASE)
    if not match:
        raise ValueError(f"Valor SPICE no numérico: {value}")
    number = float(match.group(1))
    suffix = match.group(2).lower()
    if not suffix:
        return number
    if suffix in SPICE_SUFFIXES:
        return number * SPICE_SUFFIXES[suffix]
    raise ValueError(f"Sufijo SPICE no soportado: {suffix}")


def format_spice_number(value):
    return f"{value:.8g}"


def _config_dict(config):
    if isinstance(config, dict):
        return config
    if hasattr(config, "as_snapshot"):
        return config.as_snapshot()
    return {name: getattr(config, name) for name in dir(config) if not name.startswith("_")}


def _build_options(config):
    dc_options = []
    transient_options = []
    for name in OPTION_FIELDS:
        value = str(config.get(name, "") or "").strip()
        if not value:
            continue
        if name == "rshunt" and value.upper() == "OFF":
            continue
        option = f"{name}={value.lower() if name == 'method' else value}"
        if name in {"chgtol", "itl4", "method", "srcsteps", "trtol"}:
            transient_options.append(option)
        else:
            dc_options.append(option)

    temperature = str(config.get("temperature_c", "") or "").strip()
    if temperature:
        dc_options.append(f"temp={temperature}")

    lines = []
    if dc_options:
        lines.append(f".options {' '.join(dc_options)}")
    if transient_options:
        lines.append(f".options {' '.join(transient_options)}")
    return lines


def _build_analysis(config):
    simulation_type = config.get("simulation_type", "op")
    if simulation_type == "op":
        return ".op"
    if simulation_type == "dc":
        source = config.get("dc_source", "")
        start = config.get("dc_start_value", "")
        end = config.get("dc_end_value", "")
        step = _derived_step(start, end, config.get("num_points", 500))
        return f".dc {source} {start} {end} {step}"
    if simulation_type == "ac":
        sweep_type = config.get("ac_sweep_type", "dec")
        points = config.get("num_points", 500)
        start = config.get("ac_start_freq", "1")
        end = config.get("ac_end_freq", "10K")
        return f".ac {sweep_type} {points} {start} {end}"
    if simulation_type == "tran":
        start = str(config.get("tran_start_time", "") or "").strip()
        stop = config.get("tran_stop_time", "")
        tmax = str(config.get("tran_tmax", "") or "").strip()
        step = _derived_tran_step(start, stop, config.get("num_points", 500))
        line = f".tran {step} {stop}"
        if start or tmax:
            line = f"{line} {start or '0'}"
        if tmax:
            line = f"{line} {tmax}"
        return line
    raise ValueError(f"Tipo de simulación no soportado: {simulation_type}")


def _derived_step(start, end, points):
    count = max(int(points or 1), 1)
    step = (parse_spice_number(end) - parse_spice_number(start)) / count
    if step == 0:
        raise ValueError("El step derivado es cero.")
    return format_spice_number(step)


def _derived_tran_step(start, stop, points):
    count = max(int(points or 1), 1)
    start_value = parse_spice_number(start) if start else 0.0
    stop_value = parse_spice_number(stop)
    step = (stop_value - start_value) / count
    if step <= 0:
        raise ValueError("El tiempo final debe ser mayor que el tiempo inicial.")
    return format_spice_number(step)

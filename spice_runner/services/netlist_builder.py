import re


ANALYSIS_OR_OPTION_RE = re.compile(r"^\s*\.(op|dc|ac|tran|options)\b", re.IGNORECASE)


def build_final_netlist(base_netlist: str, control_block: str) -> str:
    base_lines = []
    for line in (base_netlist or "").splitlines():
        stripped = line.strip()
        if not stripped:
            base_lines.append(line.rstrip())
            continue
        if stripped.lower() == ".end":
            continue
        if ANALYSIS_OR_OPTION_RE.match(stripped):
            continue
        base_lines.append(line.rstrip())

    while base_lines and not base_lines[-1].strip():
        base_lines.pop()

    block_lines = [line.rstrip() for line in (control_block or "").splitlines() if line.strip()]
    final_lines = [*base_lines, "", *block_lines, ".end"]
    return "\n".join(final_lines).strip() + "\n"

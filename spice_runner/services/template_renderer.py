import re


PLACEHOLDER_RE = re.compile(r"{{\s*([A-Za-z_][A-Za-z0-9_]*)\s*}}")


class TemplateRenderError(ValueError):
    pass


def find_placeholders(template_text):
    return sorted(set(PLACEHOLDER_RE.findall(template_text or "")))


def render_spice_template(template_text: str, parameters: dict) -> str:
    parameters = parameters or {}
    missing = [name for name in find_placeholders(template_text) if name not in parameters]
    if missing:
        raise TemplateRenderError(f"Faltan parámetros de plantilla: {', '.join(missing)}")

    def replace(match):
        name = match.group(1)
        value = parameters.get(name)
        if value is None or str(value).strip() == "":
            raise TemplateRenderError(f"Parámetro vacío: {name}")
        return str(value)

    rendered = PLACEHOLDER_RE.sub(replace, template_text or "")
    unresolved = find_placeholders(rendered)
    if unresolved:
        raise TemplateRenderError(f"Placeholders no resueltos: {', '.join(unresolved)}")
    return rendered

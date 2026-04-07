from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from .forms import SpiceSimulationControlForm, SpiceSimulationForm, TemplateParameterForm
from .models import SpiceSimulation, SpiceSimulationConfig
from .services.inspection import inspect_spice_run
from .services.control_block_builder import build_simulation_commands
from .services.netlist_builder import build_final_netlist
from .services.ngspice_runner import run_ngspice
from .services.template_renderer import TemplateRenderError, render_spice_template


SAMPLE_NETLIST = """* RLC low-pass test
V1 in 0 DC 5 AC 1
R1 in n1 100
L1 n1 out 1m
C1 out 0 10u

.op
.ac dec 10 1 100k
.tran 0.1ms 50ms
.end
"""


def simulation_list(request):
    simulations = SpiceSimulation.objects.all()
    return render(
        request,
        "spice_runner/simulation_list.html",
        {"simulations": simulations},
    )


def simulation_create(request):
    initial = {"netlist_text": SAMPLE_NETLIST}
    if request.method == "POST":
        form = SpiceSimulationForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file = form.cleaned_data.get("uploaded_netlist")
            template = form.cleaned_data.get("template")
            source_type = (
                SpiceSimulation.SOURCE_UPLOAD
                if uploaded_file
                else SpiceSimulation.SOURCE_TEMPLATE
                if template
                else SpiceSimulation.SOURCE_TEXT
            )
            simulation = SpiceSimulation.objects.create(
                name=form.cleaned_data["name"],
                source_type=source_type,
                template=template,
                netlist_text=form.cleaned_data.get("netlist_text", ""),
            )
            SpiceSimulationConfig.objects.create(simulation=simulation)
            if uploaded_file:
                simulation.uploaded_netlist = uploaded_file
                simulation.save(update_fields=["uploaded_netlist", "updated_at"])

            if source_type == SpiceSimulation.SOURCE_TEMPLATE:
                messages.success(request, "Plantilla cargada. Ajusta parámetros y simula desde el panel.")
                return redirect("spice_runner:simulation_control", simulation_id=simulation.id)

            run_ngspice(simulation)
            if simulation.status == SpiceSimulation.STATUS_SUCCESS:
                messages.success(request, "Simulación ejecutada correctamente.")
            else:
                messages.error(request, "La simulación terminó con error. Revisa el detalle.")
            return redirect("spice_runner:simulation_detail", simulation_id=simulation.id)
    else:
        form = SpiceSimulationForm(initial=initial)

    return render(
        request,
        "spice_runner/simulation_form.html",
        {"form": form, "sample_netlist": SAMPLE_NETLIST},
    )


def simulation_compare(request):
    simulations = SpiceSimulation.objects.select_related("template").all()
    left = _simulation_from_query(request.GET.get("left"))
    right = _simulation_from_query(request.GET.get("right"))
    rows = []
    if left and right:
        rows = _comparison_rows(left, right)
    return render(
        request,
        "spice_runner/simulation_compare.html",
        {
            "simulations": simulations,
            "left": left,
            "right": right,
            "rows": rows,
        },
    )


def simulation_control(request, simulation_id):
    simulation = get_object_or_404(SpiceSimulation.objects.select_related("template"), pk=simulation_id)
    config, _created = SpiceSimulationConfig.objects.get_or_create(simulation=simulation)
    parameter_initial = simulation.parameter_snapshot_json or {}
    control_block = simulation.control_block_text
    final_netlist = simulation.resolved_netlist_text

    if request.method == "POST":
        action = request.POST.get("action", "update")
        control_form = SpiceSimulationControlForm(request.POST, instance=config, prefix="control")
        parameter_form = TemplateParameterForm(
            request.POST,
            template=simulation.template,
            initial_parameters=parameter_initial,
            prefix="param",
        )
        forms_valid = control_form.is_valid() and parameter_form.is_valid()
        if forms_valid:
            config = control_form.save()
            try:
                base_netlist = _base_netlist_for_control(simulation, parameter_form.cleaned_data)
                control_data = build_simulation_commands(config)
                control_block = control_data["control_block"]
                final_netlist = build_final_netlist(base_netlist, control_block)
            except (TemplateRenderError, ValueError) as exc:
                control_form.add_error(None, str(exc))
            else:
                simulation.resolved_netlist_text = final_netlist
                simulation.control_block_text = control_block
                simulation.parameter_snapshot_json = parameter_form.cleaned_data if simulation.template else {}
                simulation.config_snapshot_json = config.as_snapshot()
                simulation.save(
                    update_fields=[
                        "resolved_netlist_text",
                        "control_block_text",
                        "parameter_snapshot_json",
                        "config_snapshot_json",
                        "updated_at",
                    ]
                )
                if action == "simulate":
                    run_ngspice(simulation)
                    if simulation.status == SpiceSimulation.STATUS_SUCCESS:
                        messages.success(request, "Simulación ejecutada correctamente.")
                    else:
                        messages.error(request, "La simulación terminó con error. Revisa el detalle.")
                    return redirect("spice_runner:simulation_detail", simulation_id=simulation.id)
                messages.success(request, "Preview de netlist actualizado sin ejecutar ngspice.")
                return redirect("spice_runner:simulation_control", simulation_id=simulation.id)
    else:
        control_form = SpiceSimulationControlForm(instance=config, prefix="control")
        parameter_form = TemplateParameterForm(
            template=simulation.template,
            initial_parameters=parameter_initial,
            prefix="param",
        )
        if not final_netlist:
            try:
                base_netlist = _base_netlist_for_control(simulation, parameter_initial)
                control_data = build_simulation_commands(config)
                control_block = control_data["control_block"]
                final_netlist = build_final_netlist(base_netlist, control_block)
            except (TemplateRenderError, ValueError):
                final_netlist = ""

    return render(
        request,
        "spice_runner/simulation_control.html",
        {
            "simulation": simulation,
            "control_form": control_form,
            "parameter_form": parameter_form,
            "control_block": control_block,
            "final_netlist": final_netlist,
        },
    )


def simulation_detail(request, simulation_id):
    simulation = get_object_or_404(SpiceSimulation, pk=simulation_id)
    netlist = simulation.resolved_netlist_text or _read_text_file(simulation.netlist_path) or simulation.netlist_text
    log_text = simulation.log_text
    files = [
        _file_info("Netlist", simulation.netlist_path),
        _file_info("Log", simulation.log_path),
        _file_info("Raw", simulation.raw_path),
    ]
    return render(
        request,
        "spice_runner/simulation_detail.html",
        {
            "simulation": simulation,
            "netlist": netlist,
            "log_text": log_text,
            "inspection": inspect_spice_run(netlist, log_text),
            "files": files,
        },
    )


def _file_info(label, path):
    if not path:
        return {"label": label, "path": "", "exists": False, "url": ""}
    file_path = Path(path)
    url = ""
    try:
        relative = file_path.resolve().relative_to(Path(settings.MEDIA_ROOT).resolve())
        url = f"{settings.MEDIA_URL}{relative.as_posix()}"
    except ValueError:
        url = ""
    return {
        "label": label,
        "path": str(file_path),
        "exists": file_path.exists(),
        "url": url,
    }


def _read_text_file(path):
    if not path:
        return ""
    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        return ""
    raw = file_path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _base_netlist_for_control(simulation, parameters):
    if simulation.template:
        effective_parameters = _effective_template_parameters(simulation.template, parameters)
        return render_spice_template(simulation.template.netlist_template, effective_parameters)
    if simulation.source_type == SpiceSimulation.SOURCE_UPLOAD and simulation.uploaded_netlist:
        return _read_text_file(simulation.uploaded_netlist.path)
    return simulation.netlist_text or simulation.resolved_netlist_text


def _effective_template_parameters(template, parameters):
    effective = {}
    parameters = parameters or {}
    for parameter in template.parameters.all():
        value = parameters.get(parameter.name)
        effective[parameter.name] = value if value not in (None, "") else parameter.default_value
    return effective


def _simulation_from_query(value):
    if not value:
        return None
    try:
        return SpiceSimulation.objects.select_related("template").get(pk=int(value))
    except (ValueError, SpiceSimulation.DoesNotExist):
        return None


def _comparison_rows(left, right):
    rows = [
        ("Plantilla", left.template.name if left.template else "", right.template.name if right.template else ""),
        ("Estado", left.get_status_display(), right.get_status_display()),
        ("Return code", left.return_code, right.return_code),
        ("Tipo de origen", left.get_source_type_display(), right.get_source_type_display()),
    ]
    rows.extend(_snapshot_rows("Parámetro", left.parameter_snapshot_json, right.parameter_snapshot_json))
    rows.extend(_snapshot_rows("Config", left.config_snapshot_json, right.config_snapshot_json))
    return [
        {"name": name, "left": left_value, "right": right_value, "different": left_value != right_value}
        for name, left_value, right_value in rows
    ]


def _snapshot_rows(prefix, left_snapshot, right_snapshot):
    rows = []
    keys = sorted(set((left_snapshot or {}).keys()) | set((right_snapshot or {}).keys()))
    for key in keys:
        rows.append((f"{prefix}: {key}", (left_snapshot or {}).get(key, ""), (right_snapshot or {}).get(key, "")))
    return rows

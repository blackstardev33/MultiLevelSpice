import subprocess
from pathlib import Path

from django.conf import settings

from spice_runner.models import SpiceSimulation


DEFAULT_TIMEOUT_SECONDS = 30


def run_ngspice(simulation: SpiceSimulation, timeout=DEFAULT_TIMEOUT_SECONDS) -> SpiceSimulation:
    simulation.status = SpiceSimulation.STATUS_RUNNING
    simulation.error_message = ""
    simulation.stdout_text = ""
    simulation.stderr_text = ""
    simulation.return_code = None
    simulation.save(
        update_fields=[
            "status",
            "error_message",
            "stdout_text",
            "stderr_text",
            "return_code",
            "updated_at",
        ]
    )

    try:
        working_dir = _prepare_working_dir(simulation)
        netlist_path = working_dir / "input.cir"
        log_path = working_dir / "output.log"
        raw_path = working_dir / "output.raw"
        netlist_text = _netlist_text_for_simulation(simulation)

        if not netlist_text.strip():
            raise ValueError("El netlist está vacío.")

        netlist_path.write_text(netlist_text, encoding="utf-8")

        executable = _ngspice_executable()
        command = [executable, "-b", "-r", raw_path.name, "-o", log_path.name, netlist_path.name]
        simulation.working_dir = str(working_dir)
        simulation.netlist_path = str(netlist_path)
        simulation.log_path = str(log_path)
        simulation.raw_path = str(raw_path)
        simulation.command_line = " ".join(command)
        simulation.save(
            update_fields=[
                "working_dir",
                "netlist_path",
                "log_path",
                "raw_path",
                "command_line",
                "updated_at",
            ]
        )

        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            cwd=working_dir,
            timeout=timeout,
            shell=False,
        )
        simulation.stdout_text = completed.stdout
        simulation.stderr_text = completed.stderr
        simulation.return_code = completed.returncode
        simulation.status = (
            SpiceSimulation.STATUS_SUCCESS
            if completed.returncode == 0
            else SpiceSimulation.STATUS_ERROR
        )
        simulation.error_message = _output_warnings(log_path, raw_path, executable)
        if completed.returncode != 0 and not simulation.error_message:
            simulation.error_message = "ngspice terminó con código de retorno distinto de cero."
    except FileNotFoundError as exc:
        simulation.status = SpiceSimulation.STATUS_ERROR
        simulation.error_message = (
            "No se encontró el ejecutable ngspice configurado. "
            "Revisa settings.NGSPICE_EXECUTABLE o la variable de entorno NGSPICE_EXECUTABLE."
        )
        simulation.stderr_text = str(exc)
    except subprocess.TimeoutExpired as exc:
        simulation.status = SpiceSimulation.STATUS_ERROR
        simulation.error_message = f"Timeout ejecutando ngspice después de {timeout} segundos."
        simulation.stdout_text = _coerce_process_text(exc.stdout)
        simulation.stderr_text = _coerce_process_text(exc.stderr)
    except OSError as exc:
        simulation.status = SpiceSimulation.STATUS_ERROR
        simulation.error_message = f"Error de sistema o permisos al preparar/ejecutar la simulación: {exc}"
    except ValueError as exc:
        simulation.status = SpiceSimulation.STATUS_ERROR
        simulation.error_message = str(exc)

    simulation.save(
        update_fields=[
            "status",
            "stdout_text",
            "stderr_text",
            "return_code",
            "error_message",
            "working_dir",
            "netlist_path",
            "log_path",
            "raw_path",
            "command_line",
            "updated_at",
        ]
    )
    return simulation


def _prepare_working_dir(simulation):
    working_dir = Path(settings.MEDIA_ROOT) / "spice_runs" / str(simulation.id)
    working_dir.mkdir(parents=True, exist_ok=True)
    return working_dir


def _ngspice_executable():
    return getattr(settings, "NGSPICE_EXECUTABLE", "ngspice")


def _netlist_text_for_simulation(simulation):
    if simulation.resolved_netlist_text:
        return simulation.resolved_netlist_text
    if simulation.source_type == SpiceSimulation.SOURCE_UPLOAD and simulation.uploaded_netlist:
        return _read_uploaded_file(simulation.uploaded_netlist.path)
    return simulation.netlist_text or ""


def _read_uploaded_file(path):
    raw = Path(path).read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _output_warnings(log_path, raw_path, executable):
    warnings = []
    if not log_path.exists():
        warnings.append("ngspice terminó, pero no se generó output.log.")
    if not raw_path.exists():
        warnings.append("ngspice terminó, pero no se generó output.raw.")
    if Path(executable).is_absolute() and not Path(executable).exists():
        warnings.append(f"El ejecutable configurado no existe: {executable}")
    return "\n".join(warnings)


def _coerce_process_text(value):
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)

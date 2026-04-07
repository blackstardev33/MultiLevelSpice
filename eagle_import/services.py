import re
import unicodedata
from collections import defaultdict
from pathlib import Path

from django.db import transaction

from .models import (
    BomEntry,
    ImportProject,
    LibraryAttribute,
    LibraryConnect,
    LibraryDevice,
    LibraryDeviceset,
    LibraryPackage,
    LibrarySymbol,
    PartLibraryMatch,
    SchematicNetConnection,
    SchematicPart,
    SchematicPin,
    UploadedArtifact,
)
from .parsers import parse_bom, parse_lbr, parse_netlist, parse_partlist, parse_pinlist
from .parsers.text_exports import read_export_text


IGNORED_FILENAMES = {"spicenetlist"}
IGNORED_SUFFIXES = {".dxf"}


def detect_artifact_type(path, original_name=""):
    name = (original_name or Path(path).name).lower()
    suffix = Path(name).suffix
    stem = Path(name).stem

    if name in IGNORED_FILENAMES or stem in IGNORED_FILENAMES or suffix in IGNORED_SUFFIXES:
        return UploadedArtifact.TYPE_IGNORED
    if suffix == ".lbr":
        return UploadedArtifact.TYPE_LBR
    if suffix == ".scr":
        return UploadedArtifact.TYPE_SCRIPT
    if "pinlist" in name:
        return UploadedArtifact.TYPE_PINLIST
    if "netlist" in name and "spice" not in name:
        return UploadedArtifact.TYPE_NETLIST
    if "partlist" in name:
        return UploadedArtifact.TYPE_PARTLIST
    if "bom" in name:
        return UploadedArtifact.TYPE_BOM

    try:
        head = "\n".join(read_export_text(path).splitlines()[:12])
    except OSError:
        return UploadedArtifact.TYPE_UNKNOWN
    if "PROD_ID" in head and "Description" in head:
        return UploadedArtifact.TYPE_BOM
    if "Part" in head and "Pad" in head and "Dir" in head and "Net" in head:
        return UploadedArtifact.TYPE_PINLIST
    if "Net" in head and "Part" in head and "Pad" in head and "Sheet" in head:
        return UploadedArtifact.TYPE_NETLIST
    if "Part" in head and "Device" in head and "Library" in head and "Sheet" in head:
        return UploadedArtifact.TYPE_PARTLIST
    if "<eagle" in head and "<drawing" in head:
        return UploadedArtifact.TYPE_LBR
    return UploadedArtifact.TYPE_UNKNOWN


@transaction.atomic
def import_eagle_exports(project_id):
    project = ImportProject.objects.select_for_update().get(pk=project_id)
    _clear_imported_data(project)

    messages = []
    warnings = []
    artifacts_by_type = defaultdict(list)

    for artifact in project.artifacts.all():
        artifact_type = detect_artifact_type(artifact.file.path, artifact.original_name)
        artifact.artifact_type = artifact_type
        if artifact_type in {UploadedArtifact.TYPE_IGNORED, UploadedArtifact.TYPE_SCRIPT}:
            artifact.parse_status = UploadedArtifact.STATUS_SKIPPED
            artifact.parse_message = "Archivo reconocido, omitido en esta etapa."
        elif artifact_type == UploadedArtifact.TYPE_UNKNOWN:
            artifact.parse_status = UploadedArtifact.STATUS_SKIPPED
            artifact.parse_message = "Tipo no reconocido."
            warnings.append(f"No se reconoció el tipo de {artifact.original_name}.")
        else:
            artifact.parse_status = UploadedArtifact.STATUS_PENDING
            artifact.parse_message = ""
            artifacts_by_type[artifact_type].append(artifact)
        artifact.save(update_fields=["artifact_type", "parse_status", "parse_message"])

    _warn_missing_required_files(artifacts_by_type, warnings)
    parsed_lbr = False

    for artifact in artifacts_by_type.get(UploadedArtifact.TYPE_PARTLIST, []):
        _parse_artifact(artifact, parse_partlist, lambda rows: _save_parts(project, rows), messages, warnings)
    part_index = {part.part: part for part in project.parts.all()}

    for artifact in artifacts_by_type.get(UploadedArtifact.TYPE_PINLIST, []):
        _parse_artifact(
            artifact,
            parse_pinlist,
            lambda rows, index=part_index: _save_pins(project, rows, index),
            messages,
            warnings,
        )
    for artifact in artifacts_by_type.get(UploadedArtifact.TYPE_NETLIST, []):
        _parse_artifact(
            artifact,
            parse_netlist,
            lambda rows, index=part_index: _save_net_connections(project, rows, index),
            messages,
            warnings,
        )
    for artifact in artifacts_by_type.get(UploadedArtifact.TYPE_BOM, []):
        _parse_artifact(
            artifact,
            parse_bom,
            lambda rows, index=part_index: _save_bom(project, rows, index),
            messages,
            warnings,
        )
    for artifact in artifacts_by_type.get(UploadedArtifact.TYPE_LBR, []):
        ok = _parse_artifact(artifact, parse_lbr, lambda data: _save_library(project, data), messages, warnings)
        parsed_lbr = parsed_lbr or ok

    if parsed_lbr and project.parts.exists():
        matches = build_library_matches(project)
        messages.append(f"Match de librería ejecutado: {matches} partes evaluadas.")
    elif project.parts.exists():
        warnings.append("No hay librería .lbr parseada; se omitió el match.")

    project.import_log = "\n".join(messages)
    project.warnings = "\n".join(warnings)
    project.status = (
        ImportProject.STATUS_WARNINGS
        if warnings
        else ImportProject.STATUS_IMPORTED
    )
    project.save(update_fields=["import_log", "warnings", "status", "updated_at"])
    return project


def _clear_imported_data(project):
    PartLibraryMatch.objects.filter(project=project).delete()
    BomEntry.objects.filter(project=project).delete()
    SchematicPin.objects.filter(project=project).delete()
    SchematicNetConnection.objects.filter(project=project).delete()
    SchematicPart.objects.filter(project=project).delete()
    LibraryAttribute.objects.filter(project=project).delete()
    LibraryConnect.objects.filter(project=project).delete()
    LibraryDevice.objects.filter(project=project).delete()
    LibraryDeviceset.objects.filter(project=project).delete()
    LibraryPackage.objects.filter(project=project).delete()
    LibrarySymbol.objects.filter(project=project).delete()


def _warn_missing_required_files(artifacts_by_type, warnings):
    required = [
        (UploadedArtifact.TYPE_PARTLIST, "partlist"),
        (UploadedArtifact.TYPE_PINLIST, "pinlist"),
        (UploadedArtifact.TYPE_NETLIST, "netlist"),
    ]
    for artifact_type, label in required:
        if not artifacts_by_type.get(artifact_type):
            warnings.append(f"No se encontró {label}; la importación continúa.")
    if not artifacts_by_type.get(UploadedArtifact.TYPE_LBR):
        warnings.append("No se encontró .lbr; no se podrá ejecutar match de librería.")


def _parse_artifact(artifact, parser, saver, messages, warnings):
    try:
        parsed = parser(artifact.file.path)
        count = saver(parsed)
    except Exception as exc:
        artifact.parse_status = UploadedArtifact.STATUS_ERROR
        artifact.parse_message = str(exc)
        artifact.save(update_fields=["parse_status", "parse_message"])
        warnings.append(f"Error parseando {artifact.original_name}: {exc}")
        return False

    artifact.parse_status = UploadedArtifact.STATUS_PARSED
    artifact.parse_message = f"{count} registros importados."
    artifact.save(update_fields=["parse_status", "parse_message"])
    messages.append(f"{artifact.original_name}: {count} registros importados.")
    return True


def _save_parts(project, rows):
    objects = [
        SchematicPart(
            project=project,
            part=row["part"],
            value=row["value"],
            device=row["device"],
            package=row["package"],
            library=row["library"],
            sheet=row["sheet"],
        )
        for row in rows
    ]
    SchematicPart.objects.bulk_create(objects, ignore_conflicts=True)
    return len(objects)


def _save_pins(project, rows, part_index):
    objects = [
        SchematicPin(
            project=project,
            part=part_index.get(row["part"]),
            part_name=row["part"],
            pad=row["pad"],
            pin=row["pin"],
            direction=row["direction"],
            net=row["net"],
        )
        for row in rows
    ]
    SchematicPin.objects.bulk_create(objects)
    return len(objects)


def _save_net_connections(project, rows, part_index):
    objects = [
        SchematicNetConnection(
            project=project,
            part=part_index.get(row["part"]),
            net=row["net"],
            part_name=row["part"],
            pad=row["pad"],
            pin=row["pin"],
            sheet=row["sheet"],
        )
        for row in rows
    ]
    SchematicNetConnection.objects.bulk_create(objects)
    return len(objects)


def _save_bom(project, rows, part_index):
    objects = [
        BomEntry(
            project=project,
            part=part_index.get(row["part"]),
            part_name=row["part"],
            value=row["value"],
            device=row["device"],
            package=row["package"],
            description=row["description"],
            prod_id=row["prod_id"],
            bom_value=row["bom_value"],
            raw=row["raw"],
        )
        for row in rows
    ]
    BomEntry.objects.bulk_create(objects)
    return len(objects)


def _save_library(project, data):
    package_objects = [LibraryPackage(project=project, name=row["name"]) for row in data["packages"]]
    symbol_objects = [LibrarySymbol(project=project, name=row["name"]) for row in data["symbols"]]
    LibraryPackage.objects.bulk_create(package_objects, ignore_conflicts=True)
    LibrarySymbol.objects.bulk_create(symbol_objects, ignore_conflicts=True)

    count = len(package_objects) + len(symbol_objects)
    for deviceset_row in data["devicesets"]:
        deviceset = LibraryDeviceset.objects.create(
            project=project,
            name=deviceset_row["name"],
            prefix=deviceset_row["prefix"],
            uservalue=deviceset_row["uservalue"],
            description=deviceset_row["description"],
        )
        count += 1
        for device_row in deviceset_row["devices"]:
            device = LibraryDevice.objects.create(
                project=project,
                deviceset=deviceset,
                name=device_row["name"],
                package=device_row["package"],
            )
            count += 1
            LibraryConnect.objects.bulk_create(
                [
                    LibraryConnect(
                        project=project,
                        device=device,
                        gate=connect["gate"],
                        pin=connect["pin"],
                        pad=connect["pad"],
                    )
                    for connect in device_row["connects"]
                ]
            )
            LibraryAttribute.objects.bulk_create(
                [
                    LibraryAttribute(
                        project=project,
                        device=device,
                        technology_name=attribute["technology_name"],
                        name=attribute["name"],
                        value=attribute["value"],
                    )
                    for attribute in device_row["attributes"]
                    if attribute["name"]
                ]
            )
            count += len(device_row["connects"]) + len(device_row["attributes"])
    return count


def build_library_matches(project):
    PartLibraryMatch.objects.filter(project=project).delete()
    devices = list(LibraryDevice.objects.filter(project=project).select_related("deviceset"))
    matches = []

    for part in project.parts.all():
        best = _rank_device_candidates(part, devices)
        if not best:
            matches.append(
                PartLibraryMatch(
                    project=project,
                    part=part,
                    confidence=PartLibraryMatch.CONFIDENCE_NOT_FOUND,
                    notes="No se encontraron candidatos por device/package.",
                )
            )
            continue

        top_score = best[0][0]
        top_candidates = [candidate for score, candidate, _note in best if score == top_score]
        note = best[0][2]
        if len(top_candidates) > 1:
            confidence = PartLibraryMatch.CONFIDENCE_AMBIGUOUS
            note = f"{note} Hay {len(top_candidates)} candidatos con el mismo puntaje."
        elif top_score >= 95:
            confidence = PartLibraryMatch.CONFIDENCE_EXACT
        elif top_score >= 60:
            confidence = PartLibraryMatch.CONFIDENCE_PROBABLE
        else:
            confidence = PartLibraryMatch.CONFIDENCE_NOT_FOUND

        device = top_candidates[0] if confidence != PartLibraryMatch.CONFIDENCE_NOT_FOUND else None
        matches.append(
            PartLibraryMatch(
                project=project,
                part=part,
                deviceset=device.deviceset if device else None,
                device=device,
                confidence=confidence,
                notes=note,
            )
        )

    PartLibraryMatch.objects.bulk_create(matches)
    return len(matches)


def _rank_device_candidates(part, devices):
    part_device = _normalize_key(part.device)
    part_package = _normalize_package(part.package, part.library)
    candidates = []

    for device in devices:
        deviceset_name = _normalize_device_name(device.deviceset.name, part.library)
        full_name = _normalize_device_name(f"{device.deviceset.name}{device.name}", part.library)
        package = _normalize_package(device.package, part.library)
        prefix_match = part.part.upper().startswith((device.deviceset.prefix or "").upper())

        name_exact = part_device in {deviceset_name, full_name}
        name_related = (
            part_device
            and (
                full_name.startswith(part_device)
                or part_device.startswith(deviceset_name)
                or deviceset_name in part_device
            )
        )
        package_exact = part_package and package == part_package
        package_related = part_package and (package.startswith(part_package) or part_package in package)

        score = 0
        reasons = []
        if name_exact:
            score += 70
            reasons.append("device/deviceset coincide")
        elif name_related:
            score += 45
            reasons.append("device/deviceset relacionado")
        if package_exact:
            score += 30
            reasons.append("package coincide")
        elif package_related:
            score += 15
            reasons.append("package relacionado")
        if prefix_match:
            score += 5
            reasons.append("prefix coincide")

        if score:
            candidates.append((score, device, "; ".join(reasons)))

    return sorted(candidates, key=lambda item: item[0], reverse=True)


def _normalize_device_name(name, library):
    name = _strip_library_prefix(name, library)
    return _normalize_key(name)


def _normalize_package(package, library):
    package = _strip_library_prefix(package, library)
    package = re.sub(r":\d+$", "", package)
    return _normalize_key(package)


def _strip_library_prefix(name, library):
    if not name or not library:
        return name or ""
    raw_name = name.strip()
    normalized_library = library.strip().upper()
    normalized_name = raw_name.upper()
    for separator in ("_", "-"):
        prefix = f"{normalized_library}{separator}"
        if normalized_name.startswith(prefix):
            return raw_name[len(prefix) :]
    return raw_name


def _normalize_key(value):
    value = (value or "").replace("µ", "U").replace("μ", "U").replace("?", "U")
    value = value.replace("Ω", "OHM").replace("Ω", "OHM")
    value = unicodedata.normalize("NFKD", value)
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^A-Z0-9]+", "", value.upper())

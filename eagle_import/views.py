from django.contrib import messages
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .forms import ProjectUploadForm
from .models import (
    BomEntry,
    ImportProject,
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
from .services import import_eagle_exports


def project_list(request):
    projects = ImportProject.objects.all()
    return render(request, "eagle_import/project_list.html", {"projects": projects})


def upload_project(request):
    if request.method == "POST":
        form = ProjectUploadForm(request.POST, request.FILES)
        if form.is_valid():
            project = ImportProject.objects.create(
                name=form.cleaned_data["name"],
                notes=form.cleaned_data["notes"],
            )
            for uploaded_file in form.cleaned_data["files"]:
                UploadedArtifact.objects.create(
                    project=project,
                    file=uploaded_file,
                    original_name=uploaded_file.name,
                )
            import_eagle_exports(project.id)
            messages.success(request, "Proyecto importado.")
            return redirect("eagle_import:project_detail", project_id=project.id)
    else:
        form = ProjectUploadForm()
    return render(request, "eagle_import/upload.html", {"form": form})


def project_detail(request, project_id):
    project = get_object_or_404(ImportProject, pk=project_id)
    counts = {
        "parts": project.parts.count(),
        "pins": project.pins.count(),
        "nets": project.net_connections.count(),
        "bom": project.bom_entries.count(),
        "devicesets": project.library_devicesets.count(),
        "devices": project.library_devices.count(),
        "matches": project.matches.count(),
    }
    return render(
        request,
        "eagle_import/project_detail.html",
        {"project": project, "counts": counts, "artifacts": project.artifacts.all()},
    )


def parts_view(request, project_id):
    project = get_object_or_404(ImportProject, pk=project_id)
    queryset = _search(
        SchematicPart.objects.filter(project=project),
        request.GET.get("q", ""),
        ["part", "value", "device", "package", "library", "sheet"],
    )
    return _table_response(
        request,
        project,
        "Partes",
        "parts",
        queryset,
        ["Part", "Value", "Device", "Package", "Library", "Sheet"],
        lambda item: {
            "json": {
                "id": item.id,
                "part": item.part,
                "value": item.value,
                "device": item.device,
                "package": item.package,
                "library": item.library,
                "sheet": item.sheet,
            },
            "cells": [item.part, item.value, item.device, item.package, item.library, item.sheet],
            "detail_href": reverse(
                "eagle_import:part_detail",
                kwargs={"project_id": project.id, "part_id": item.id},
            ),
        },
    )


def pins_view(request, project_id):
    project = get_object_or_404(ImportProject, pk=project_id)
    queryset = _search(
        SchematicPin.objects.filter(project=project),
        request.GET.get("q", ""),
        ["part_name", "pad", "pin", "direction", "net"],
    )
    return _table_response(
        request,
        project,
        "Pines",
        "pins",
        queryset,
        ["Part", "Pad", "Pin", "Dir", "Net"],
        lambda item: {
            "json": {
                "part": item.part_name,
                "pad": item.pad,
                "pin": item.pin,
                "direction": item.direction,
                "net": item.net,
            },
            "cells": [item.part_name, item.pad, item.pin, item.direction, item.net],
        },
    )


def nets_view(request, project_id):
    project = get_object_or_404(ImportProject, pk=project_id)
    queryset = _search(
        SchematicNetConnection.objects.filter(project=project),
        request.GET.get("q", ""),
        ["net", "part_name", "pad", "pin", "sheet"],
    )
    return _table_response(
        request,
        project,
        "Nets",
        "nets",
        queryset,
        ["Net", "Part", "Pad", "Pin", "Sheet"],
        lambda item: {
            "json": {
                "net": item.net,
                "part": item.part_name,
                "pad": item.pad,
                "pin": item.pin,
                "sheet": item.sheet,
            },
            "cells": [item.net, item.part_name, item.pad, item.pin, item.sheet],
        },
    )


def bom_view(request, project_id):
    project = get_object_or_404(ImportProject, pk=project_id)
    queryset = _search(
        BomEntry.objects.filter(project=project),
        request.GET.get("q", ""),
        ["part_name", "value", "device", "package", "description", "prod_id", "bom_value"],
    )
    return _table_response(
        request,
        project,
        "BOM",
        "bom",
        queryset,
        ["Part", "Value", "Device", "Package", "Description", "PROD_ID", "VALUE"],
        lambda item: {
            "json": {
                "part": item.part_name,
                "value": item.value,
                "device": item.device,
                "package": item.package,
                "description": item.description,
                "prod_id": item.prod_id,
                "bom_value": item.bom_value,
            },
            "cells": [
                item.part_name,
                item.value,
                item.device,
                item.package,
                item.description,
                item.prod_id,
                item.bom_value,
            ],
        },
    )


def matches_view(request, project_id):
    project = get_object_or_404(ImportProject, pk=project_id)
    queryset = _search(
        PartLibraryMatch.objects.filter(project=project).select_related("part", "deviceset", "device"),
        request.GET.get("q", ""),
        ["part__part", "part__device", "part__package", "deviceset__name", "device__name", "confidence", "notes"],
    )
    return _table_response(
        request,
        project,
        "Matches",
        "matches",
        queryset,
        ["Part", "Device esquema", "Package esquema", "Deviceset", "Device", "Package lib", "Confianza", "Notas"],
        lambda item: {
            "json": {
                "part": item.part.part,
                "schematic_device": item.part.device,
                "schematic_package": item.part.package,
                "deviceset": item.deviceset.name if item.deviceset else "",
                "device": item.device.name if item.device else "",
                "library_package": item.device.package if item.device else "",
                "confidence": item.confidence,
                "notes": item.notes,
            },
            "cells": [
                item.part.part,
                item.part.device,
                item.part.package,
                item.deviceset.name if item.deviceset else "",
                item.device.name if item.device else "",
                item.device.package if item.device else "",
                item.get_confidence_display(),
                item.notes,
            ],
        },
    )


def library_view(request, project_id):
    project = get_object_or_404(ImportProject, pk=project_id)
    q = request.GET.get("q", "")
    packages = _search(LibraryPackage.objects.filter(project=project), q, ["name"])
    symbols = _search(LibrarySymbol.objects.filter(project=project), q, ["name"])
    devicesets = _search(LibraryDeviceset.objects.filter(project=project), q, ["name", "prefix", "description"])
    devices = _search(
        LibraryDevice.objects.filter(project=project).select_related("deviceset"),
        q,
        ["name", "package", "deviceset__name"],
    )

    if request.GET.get("format") == "json":
        return JsonResponse(
            {
                "project": project.name,
                "packages": list(packages.values("name")),
                "symbols": list(symbols.values("name")),
                "devicesets": list(devicesets.values("id", "name", "prefix", "uservalue", "description")),
                "devices": [
                    {
                        "deviceset": item.deviceset.name,
                        "name": item.name,
                        "full_name": item.full_name,
                        "package": item.package,
                    }
                    for item in devices
                ],
            }
        )

    return render(
        request,
        "eagle_import/library.html",
        {
            "project": project,
            "q": q,
            "packages": packages[:200],
            "symbols": symbols[:200],
            "devicesets": devicesets[:200],
            "devices": devices[:300],
        },
    )


def part_detail(request, project_id, part_id):
    project = get_object_or_404(ImportProject, pk=project_id)
    part = get_object_or_404(SchematicPart, pk=part_id, project=project)
    match = getattr(part, "library_match", None)
    library_connects = []
    if match and match.device:
        library_connects = match.device.connects.all()
    return render(
        request,
        "eagle_import/part_detail.html",
        {
            "project": project,
            "part": part,
            "pins": part.pins.all(),
            "net_connections": part.net_connections.all(),
            "bom_entries": part.bom_entries.all(),
            "match": match,
            "library_connects": library_connects,
        },
    )


def _search(queryset, query, fields):
    query = (query or "").strip()
    if not query:
        return queryset
    condition = Q()
    for field in fields:
        condition |= Q(**{f"{field}__icontains": query})
    return queryset.filter(condition)


def _table_response(request, project, title, section, queryset, headers, row_builder):
    rows = [row_builder(item) for item in queryset[:1000]]
    if request.GET.get("format") == "json":
        return JsonResponse(
            {
                "project": project.name,
                "section": section,
                "count": queryset.count(),
                "results": [row["json"] for row in rows],
            }
        )
    return render(
        request,
        "eagle_import/table.html",
        {
            "project": project,
            "title": title,
            "section": section,
            "headers": headers,
            "rows": rows,
            "q": request.GET.get("q", ""),
            "total_count": queryset.count(),
        },
    )

from django.contrib import admin

from . import models


@admin.register(models.ImportProject)
class ImportProjectAdmin(admin.ModelAdmin):
    list_display = ("name", "status", "created_at", "updated_at")
    search_fields = ("name", "notes", "import_log")


@admin.register(models.UploadedArtifact)
class UploadedArtifactAdmin(admin.ModelAdmin):
    list_display = ("original_name", "project", "artifact_type", "parse_status")
    list_filter = ("artifact_type", "parse_status")
    search_fields = ("original_name", "parse_message")


admin.site.register(models.SchematicPart)
admin.site.register(models.SchematicPin)
admin.site.register(models.SchematicNetConnection)
admin.site.register(models.BomEntry)
admin.site.register(models.LibraryPackage)
admin.site.register(models.LibrarySymbol)
admin.site.register(models.LibraryDeviceset)
admin.site.register(models.LibraryDevice)
admin.site.register(models.LibraryConnect)
admin.site.register(models.LibraryAttribute)
admin.site.register(models.PartLibraryMatch)

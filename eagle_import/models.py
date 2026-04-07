from pathlib import Path

from django.db import models


def artifact_upload_path(instance, filename):
    safe_name = Path(filename).name
    project_id = instance.project_id or "new"
    return f"eagle_exports/project_{project_id}/{safe_name}"


class ImportProject(models.Model):
    STATUS_PENDING = "pending"
    STATUS_IMPORTED = "imported"
    STATUS_WARNINGS = "imported_with_warnings"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pendiente"),
        (STATUS_IMPORTED, "Importado"),
        (STATUS_WARNINGS, "Importado con advertencias"),
        (STATUS_FAILED, "Fallido"),
    ]

    name = models.CharField(max_length=200)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default=STATUS_PENDING)
    import_log = models.TextField(blank=True)
    warnings = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class UploadedArtifact(models.Model):
    TYPE_PARTLIST = "partlist"
    TYPE_PINLIST = "pinlist"
    TYPE_NETLIST = "netlist"
    TYPE_BOM = "bom"
    TYPE_LBR = "lbr"
    TYPE_SCRIPT = "script"
    TYPE_IGNORED = "ignored"
    TYPE_UNKNOWN = "unknown"
    TYPE_CHOICES = [
        (TYPE_PARTLIST, "Partlist"),
        (TYPE_PINLIST, "Pinlist"),
        (TYPE_NETLIST, "Netlist"),
        (TYPE_BOM, "BOM"),
        (TYPE_LBR, "Eagle library"),
        (TYPE_SCRIPT, "Script"),
        (TYPE_IGNORED, "Ignorado"),
        (TYPE_UNKNOWN, "Desconocido"),
    ]

    STATUS_PENDING = "pending"
    STATUS_PARSED = "parsed"
    STATUS_SKIPPED = "skipped"
    STATUS_ERROR = "error"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pendiente"),
        (STATUS_PARSED, "Parseado"),
        (STATUS_SKIPPED, "Omitido"),
        (STATUS_ERROR, "Error"),
    ]

    project = models.ForeignKey(ImportProject, on_delete=models.CASCADE, related_name="artifacts")
    file = models.FileField(upload_to=artifact_upload_path)
    original_name = models.CharField(max_length=255)
    artifact_type = models.CharField(max_length=32, choices=TYPE_CHOICES, default=TYPE_UNKNOWN)
    parse_status = models.CharField(max_length=32, choices=STATUS_CHOICES, default=STATUS_PENDING)
    parse_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["artifact_type", "original_name"]

    def __str__(self):
        return self.original_name


class SchematicPart(models.Model):
    project = models.ForeignKey(ImportProject, on_delete=models.CASCADE, related_name="parts")
    part = models.CharField(max_length=100)
    value = models.CharField(max_length=255, blank=True)
    device = models.CharField(max_length=255, blank=True)
    package = models.CharField(max_length=255, blank=True)
    library = models.CharField(max_length=255, blank=True)
    sheet = models.CharField(max_length=50, blank=True)

    class Meta:
        ordering = ["part"]
        constraints = [
            models.UniqueConstraint(fields=["project", "part"], name="unique_part_per_project"),
        ]
        indexes = [
            models.Index(fields=["project", "part"]),
            models.Index(fields=["project", "device", "package"]),
        ]

    def __str__(self):
        return self.part


class SchematicPin(models.Model):
    project = models.ForeignKey(ImportProject, on_delete=models.CASCADE, related_name="pins")
    part = models.ForeignKey(
        SchematicPart, on_delete=models.SET_NULL, null=True, blank=True, related_name="pins"
    )
    part_name = models.CharField(max_length=100)
    pad = models.CharField(max_length=100, blank=True)
    pin = models.CharField(max_length=100, blank=True)
    direction = models.CharField(max_length=50, blank=True)
    net = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["part_name", "pad", "pin"]
        indexes = [
            models.Index(fields=["project", "part_name"]),
            models.Index(fields=["project", "net"]),
        ]

    def __str__(self):
        return f"{self.part_name}:{self.pin}"


class SchematicNetConnection(models.Model):
    project = models.ForeignKey(ImportProject, on_delete=models.CASCADE, related_name="net_connections")
    part = models.ForeignKey(
        SchematicPart, on_delete=models.SET_NULL, null=True, blank=True, related_name="net_connections"
    )
    net = models.CharField(max_length=255)
    part_name = models.CharField(max_length=100)
    pad = models.CharField(max_length=100, blank=True)
    pin = models.CharField(max_length=100, blank=True)
    sheet = models.CharField(max_length=50, blank=True)

    class Meta:
        ordering = ["net", "part_name", "pad"]
        indexes = [
            models.Index(fields=["project", "net"]),
            models.Index(fields=["project", "part_name"]),
        ]

    def __str__(self):
        return f"{self.net} {self.part_name}:{self.pin}"


class BomEntry(models.Model):
    project = models.ForeignKey(ImportProject, on_delete=models.CASCADE, related_name="bom_entries")
    part = models.ForeignKey(
        SchematicPart, on_delete=models.SET_NULL, null=True, blank=True, related_name="bom_entries"
    )
    part_name = models.CharField(max_length=100)
    value = models.CharField(max_length=255, blank=True)
    device = models.CharField(max_length=255, blank=True)
    package = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    prod_id = models.CharField(max_length=255, blank=True)
    bom_value = models.CharField(max_length=255, blank=True)
    raw = models.TextField(blank=True)

    class Meta:
        ordering = ["part_name"]
        indexes = [
            models.Index(fields=["project", "part_name"]),
            models.Index(fields=["project", "prod_id"]),
        ]

    def __str__(self):
        return self.part_name


class LibraryPackage(models.Model):
    project = models.ForeignKey(ImportProject, on_delete=models.CASCADE, related_name="library_packages")
    name = models.CharField(max_length=255)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["project", "name"], name="unique_library_package"),
        ]

    def __str__(self):
        return self.name


class LibrarySymbol(models.Model):
    project = models.ForeignKey(ImportProject, on_delete=models.CASCADE, related_name="library_symbols")
    name = models.CharField(max_length=255)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["project", "name"], name="unique_library_symbol"),
        ]

    def __str__(self):
        return self.name


class LibraryDeviceset(models.Model):
    project = models.ForeignKey(ImportProject, on_delete=models.CASCADE, related_name="library_devicesets")
    name = models.CharField(max_length=255)
    prefix = models.CharField(max_length=100, blank=True)
    uservalue = models.BooleanField(default=False)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["project", "name"], name="unique_library_deviceset"),
        ]
        indexes = [
            models.Index(fields=["project", "name"]),
            models.Index(fields=["project", "prefix"]),
        ]

    def __str__(self):
        return self.name


class LibraryDevice(models.Model):
    project = models.ForeignKey(ImportProject, on_delete=models.CASCADE, related_name="library_devices")
    deviceset = models.ForeignKey(LibraryDeviceset, on_delete=models.CASCADE, related_name="devices")
    name = models.CharField(max_length=255, blank=True)
    package = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["deviceset__name", "name", "package"]
        indexes = [
            models.Index(fields=["project", "package"]),
        ]

    @property
    def full_name(self):
        return f"{self.deviceset.name}{self.name}"

    def __str__(self):
        return self.full_name


class LibraryConnect(models.Model):
    project = models.ForeignKey(ImportProject, on_delete=models.CASCADE, related_name="library_connects")
    device = models.ForeignKey(LibraryDevice, on_delete=models.CASCADE, related_name="connects")
    gate = models.CharField(max_length=100, blank=True)
    pin = models.CharField(max_length=100, blank=True)
    pad = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ["device_id", "gate", "pin", "pad"]
        indexes = [
            models.Index(fields=["project", "pin", "pad"]),
        ]

    def __str__(self):
        return f"{self.device}: {self.pin}->{self.pad}"


class LibraryAttribute(models.Model):
    project = models.ForeignKey(ImportProject, on_delete=models.CASCADE, related_name="library_attributes")
    device = models.ForeignKey(LibraryDevice, on_delete=models.CASCADE, related_name="attributes")
    technology_name = models.CharField(max_length=255, blank=True)
    name = models.CharField(max_length=255)
    value = models.TextField(blank=True)

    class Meta:
        ordering = ["device_id", "technology_name", "name"]
        indexes = [
            models.Index(fields=["project", "name"]),
        ]

    def __str__(self):
        return f"{self.name}={self.value}"


class PartLibraryMatch(models.Model):
    CONFIDENCE_EXACT = "exacto"
    CONFIDENCE_PROBABLE = "probable"
    CONFIDENCE_AMBIGUOUS = "ambiguo"
    CONFIDENCE_NOT_FOUND = "no_encontrado"
    CONFIDENCE_CHOICES = [
        (CONFIDENCE_EXACT, "Exacto"),
        (CONFIDENCE_PROBABLE, "Probable"),
        (CONFIDENCE_AMBIGUOUS, "Ambiguo"),
        (CONFIDENCE_NOT_FOUND, "No encontrado"),
    ]

    project = models.ForeignKey(ImportProject, on_delete=models.CASCADE, related_name="matches")
    part = models.OneToOneField(SchematicPart, on_delete=models.CASCADE, related_name="library_match")
    deviceset = models.ForeignKey(
        LibraryDeviceset, on_delete=models.SET_NULL, null=True, blank=True, related_name="part_matches"
    )
    device = models.ForeignKey(
        LibraryDevice, on_delete=models.SET_NULL, null=True, blank=True, related_name="part_matches"
    )
    confidence = models.CharField(max_length=32, choices=CONFIDENCE_CHOICES)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["part__part"]
        indexes = [
            models.Index(fields=["project", "confidence"]),
        ]

    def __str__(self):
        return f"{self.part.part}: {self.confidence}"

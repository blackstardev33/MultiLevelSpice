from pathlib import Path

from django.db import models


def uploaded_netlist_path(instance, filename):
    safe_name = Path(filename).name
    simulation_id = instance.pk or "new"
    return f"spice_uploads/simulation_{simulation_id}/{safe_name}"


class SpiceSimulation(models.Model):
    STATUS_PENDING = "pending"
    STATUS_RUNNING = "running"
    STATUS_SUCCESS = "success"
    STATUS_ERROR = "error"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pendiente"),
        (STATUS_RUNNING, "Ejecutando"),
        (STATUS_SUCCESS, "Success"),
        (STATUS_ERROR, "Error"),
    ]

    SOURCE_TEXT = "text"
    SOURCE_UPLOAD = "upload"
    SOURCE_TEMPLATE = "template"
    SOURCE_CHOICES = [
        (SOURCE_TEXT, "Texto"),
        (SOURCE_UPLOAD, "Archivo"),
        (SOURCE_TEMPLATE, "Plantilla"),
    ]

    name = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default=STATUS_PENDING)
    source_type = models.CharField(max_length=32, choices=SOURCE_CHOICES, default=SOURCE_TEXT)
    template = models.ForeignKey(
        "SpiceTemplate",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="simulations",
    )
    netlist_text = models.TextField(blank=True)
    resolved_netlist_text = models.TextField(blank=True)
    control_block_text = models.TextField(blank=True)
    parameter_snapshot_json = models.JSONField(default=dict, blank=True)
    config_snapshot_json = models.JSONField(default=dict, blank=True)
    uploaded_netlist = models.FileField(upload_to=uploaded_netlist_path, blank=True)
    working_dir = models.CharField(max_length=500, blank=True)
    netlist_path = models.CharField(max_length=500, blank=True)
    log_path = models.CharField(max_length=500, blank=True)
    raw_path = models.CharField(max_length=500, blank=True)
    stdout_text = models.TextField(blank=True)
    stderr_text = models.TextField(blank=True)
    return_code = models.IntegerField(null=True, blank=True)
    command_line = models.TextField(blank=True)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"]),
        ]

    def __str__(self):
        return self.name

    @property
    def log_text(self):
        return _read_text_file(self.log_path)

    @property
    def raw_exists(self):
        return bool(self.raw_path and Path(self.raw_path).exists())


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


class SpiceTemplate(models.Model):
    name = models.CharField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    netlist_template = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class SpiceTemplateParameter(models.Model):
    TYPE_STRING = "string"
    TYPE_FLOAT = "float"
    TYPE_INT = "int"
    TYPE_SPICE_VALUE = "spice_value"
    TYPE_CHOICES = [
        (TYPE_STRING, "Texto"),
        (TYPE_FLOAT, "Float"),
        (TYPE_INT, "Integer"),
        (TYPE_SPICE_VALUE, "SPICE value"),
    ]

    template = models.ForeignKey(SpiceTemplate, on_delete=models.CASCADE, related_name="parameters")
    name = models.CharField(max_length=100)
    label = models.CharField(max_length=200)
    default_value = models.CharField(max_length=200, blank=True)
    value_type = models.CharField(max_length=32, choices=TYPE_CHOICES, default=TYPE_SPICE_VALUE)
    required = models.BooleanField(default=True)
    help_text = models.CharField(max_length=255, blank=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]
        constraints = [
            models.UniqueConstraint(fields=["template", "name"], name="unique_spice_template_parameter"),
        ]

    def __str__(self):
        return f"{self.template.name}: {self.name}"


class SpiceSimulationConfig(models.Model):
    TYPE_OP = "op"
    TYPE_DC = "dc"
    TYPE_AC = "ac"
    TYPE_TRAN = "tran"
    TYPE_CHOICES = [
        (TYPE_OP, "Operating Point"),
        (TYPE_DC, "DC Sweep"),
        (TYPE_AC, "AC Sweep"),
        (TYPE_TRAN, "Transient"),
    ]

    SWEEP_DEC = "dec"
    SWEEP_OCT = "oct"
    SWEEP_LIN = "lin"
    SWEEP_CHOICES = [
        (SWEEP_DEC, "Dec"),
        (SWEEP_OCT, "Oct"),
        (SWEEP_LIN, "Lin"),
    ]

    METHOD_TRAP = "trap"
    METHOD_GEAR = "gear"
    METHOD_CHOICES = [
        (METHOD_TRAP, "TRAP"),
        (METHOD_GEAR, "GEAR"),
    ]

    simulation = models.OneToOneField(SpiceSimulation, on_delete=models.CASCADE, related_name="config")
    simulation_type = models.CharField(max_length=16, choices=TYPE_CHOICES, default=TYPE_TRAN)
    dc_source = models.CharField(max_length=100, blank=True)
    dc_start_value = models.CharField(max_length=100, blank=True)
    dc_end_value = models.CharField(max_length=100, blank=True)
    ac_sweep_type = models.CharField(max_length=16, choices=SWEEP_CHOICES, default=SWEEP_DEC)
    ac_start_freq = models.CharField(max_length=100, default="1")
    ac_end_freq = models.CharField(max_length=100, default="10K")
    tran_start_time = models.CharField(max_length=100, blank=True)
    tran_stop_time = models.CharField(max_length=100, default="50ms")
    tran_tmax = models.CharField(max_length=100, blank=True)
    num_points = models.PositiveIntegerField(default=500)
    max_num_points = models.PositiveIntegerField(default=2000)
    temperature_c = models.CharField(max_length=100, default="25.0")
    abstol = models.CharField(max_length=100, default="1e-12")
    gmin = models.CharField(max_length=100, default="1e-12")
    pivrel = models.CharField(max_length=100, default="1e-3")
    itl1 = models.CharField(max_length=100, default="100")
    itl2 = models.CharField(max_length=100, default="50")
    pivtol = models.CharField(max_length=100, default="1e-13")
    reltol = models.CharField(max_length=100, default="1e-3")
    vntol = models.CharField(max_length=100, default="1e-6")
    rshunt = models.CharField(max_length=100, default="OFF")
    chgtol = models.CharField(max_length=100, default="1e-15")
    itl4 = models.CharField(max_length=100, default="10")
    method = models.CharField(max_length=16, choices=METHOD_CHOICES, default=METHOD_TRAP)
    srcsteps = models.CharField(max_length=100, default="0")
    trtol = models.CharField(max_length=100, default="7")

    def __str__(self):
        return f"{self.simulation.name}: {self.simulation_type}"

    def as_snapshot(self):
        return {
            field.name: getattr(self, field.name)
            for field in self._meta.fields
            if field.name not in {"id", "simulation"}
        }

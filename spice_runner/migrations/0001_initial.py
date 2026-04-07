import spice_runner.models
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="SpiceSimulation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=200)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("pending", "Pendiente"),
                            ("running", "Ejecutando"),
                            ("success", "Success"),
                            ("error", "Error"),
                        ],
                        default="pending",
                        max_length=32,
                    ),
                ),
                (
                    "source_type",
                    models.CharField(
                        choices=[("text", "Texto"), ("upload", "Archivo")],
                        default="text",
                        max_length=32,
                    ),
                ),
                ("netlist_text", models.TextField(blank=True)),
                ("uploaded_netlist", models.FileField(blank=True, upload_to=spice_runner.models.uploaded_netlist_path)),
                ("working_dir", models.CharField(blank=True, max_length=500)),
                ("netlist_path", models.CharField(blank=True, max_length=500)),
                ("log_path", models.CharField(blank=True, max_length=500)),
                ("raw_path", models.CharField(blank=True, max_length=500)),
                ("stdout_text", models.TextField(blank=True)),
                ("stderr_text", models.TextField(blank=True)),
                ("return_code", models.IntegerField(blank=True, null=True)),
                ("command_line", models.TextField(blank=True)),
                ("error_message", models.TextField(blank=True)),
            ],
            options={
                "ordering": ["-created_at"],
                "indexes": [models.Index(fields=["status", "created_at"], name="spice_runne_status_f8c967_idx")],
            },
        ),
    ]

import django.db.models.deletion
import eagle_import.models
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="ImportProject",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=200)),
                ("notes", models.TextField(blank=True)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("pending", "Pendiente"),
                            ("imported", "Importado"),
                            ("imported_with_warnings", "Importado con advertencias"),
                            ("failed", "Fallido"),
                        ],
                        default="pending",
                        max_length=32,
                    ),
                ),
                ("import_log", models.TextField(blank=True)),
                ("warnings", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="UploadedArtifact",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("file", models.FileField(upload_to=eagle_import.models.artifact_upload_path)),
                ("original_name", models.CharField(max_length=255)),
                (
                    "artifact_type",
                    models.CharField(
                        choices=[
                            ("partlist", "Partlist"),
                            ("pinlist", "Pinlist"),
                            ("netlist", "Netlist"),
                            ("bom", "BOM"),
                            ("lbr", "Eagle library"),
                            ("script", "Script"),
                            ("ignored", "Ignorado"),
                            ("unknown", "Desconocido"),
                        ],
                        default="unknown",
                        max_length=32,
                    ),
                ),
                (
                    "parse_status",
                    models.CharField(
                        choices=[
                            ("pending", "Pendiente"),
                            ("parsed", "Parseado"),
                            ("skipped", "Omitido"),
                            ("error", "Error"),
                        ],
                        default="pending",
                        max_length=32,
                    ),
                ),
                ("parse_message", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "project",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="artifacts", to="eagle_import.importproject"),
                ),
            ],
            options={"ordering": ["artifact_type", "original_name"]},
        ),
        migrations.CreateModel(
            name="LibraryPackage",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=255)),
                (
                    "project",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="library_packages", to="eagle_import.importproject"),
                ),
            ],
            options={
                "ordering": ["name"],
                "constraints": [models.UniqueConstraint(fields=("project", "name"), name="unique_library_package")],
            },
        ),
        migrations.CreateModel(
            name="LibrarySymbol",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=255)),
                (
                    "project",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="library_symbols", to="eagle_import.importproject"),
                ),
            ],
            options={
                "ordering": ["name"],
                "constraints": [models.UniqueConstraint(fields=("project", "name"), name="unique_library_symbol")],
            },
        ),
        migrations.CreateModel(
            name="SchematicPart",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("part", models.CharField(max_length=100)),
                ("value", models.CharField(blank=True, max_length=255)),
                ("device", models.CharField(blank=True, max_length=255)),
                ("package", models.CharField(blank=True, max_length=255)),
                ("library", models.CharField(blank=True, max_length=255)),
                ("sheet", models.CharField(blank=True, max_length=50)),
                (
                    "project",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="parts", to="eagle_import.importproject"),
                ),
            ],
            options={
                "ordering": ["part"],
                "indexes": [
                    models.Index(fields=["project", "part"], name="eagle_impor_project_03d790_idx"),
                    models.Index(fields=["project", "device", "package"], name="eagle_impor_project_b32de2_idx"),
                ],
                "constraints": [models.UniqueConstraint(fields=("project", "part"), name="unique_part_per_project")],
            },
        ),
        migrations.CreateModel(
            name="LibraryDeviceset",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=255)),
                ("prefix", models.CharField(blank=True, max_length=100)),
                ("uservalue", models.BooleanField(default=False)),
                ("description", models.TextField(blank=True)),
                (
                    "project",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="library_devicesets", to="eagle_import.importproject"),
                ),
            ],
            options={
                "ordering": ["name"],
                "indexes": [
                    models.Index(fields=["project", "name"], name="eagle_impor_project_34a887_idx"),
                    models.Index(fields=["project", "prefix"], name="eagle_impor_project_8d44f0_idx"),
                ],
                "constraints": [models.UniqueConstraint(fields=("project", "name"), name="unique_library_deviceset")],
            },
        ),
        migrations.CreateModel(
            name="LibraryDevice",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(blank=True, max_length=255)),
                ("package", models.CharField(blank=True, max_length=255)),
                (
                    "deviceset",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="devices", to="eagle_import.librarydeviceset"),
                ),
                (
                    "project",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="library_devices", to="eagle_import.importproject"),
                ),
            ],
            options={
                "ordering": ["deviceset__name", "name", "package"],
                "indexes": [models.Index(fields=["project", "package"], name="eagle_impor_project_ae17f6_idx")],
            },
        ),
        migrations.CreateModel(
            name="BomEntry",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("part_name", models.CharField(max_length=100)),
                ("value", models.CharField(blank=True, max_length=255)),
                ("device", models.CharField(blank=True, max_length=255)),
                ("package", models.CharField(blank=True, max_length=255)),
                ("description", models.TextField(blank=True)),
                ("prod_id", models.CharField(blank=True, max_length=255)),
                ("bom_value", models.CharField(blank=True, max_length=255)),
                ("raw", models.TextField(blank=True)),
                (
                    "part",
                    models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="bom_entries", to="eagle_import.schematicpart"),
                ),
                (
                    "project",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="bom_entries", to="eagle_import.importproject"),
                ),
            ],
            options={
                "ordering": ["part_name"],
                "indexes": [
                    models.Index(fields=["project", "part_name"], name="eagle_impor_project_ab22c5_idx"),
                    models.Index(fields=["project", "prod_id"], name="eagle_impor_project_b0d675_idx"),
                ],
            },
        ),
        migrations.CreateModel(
            name="SchematicNetConnection",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("net", models.CharField(max_length=255)),
                ("part_name", models.CharField(max_length=100)),
                ("pad", models.CharField(blank=True, max_length=100)),
                ("pin", models.CharField(blank=True, max_length=100)),
                ("sheet", models.CharField(blank=True, max_length=50)),
                (
                    "part",
                    models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="net_connections", to="eagle_import.schematicpart"),
                ),
                (
                    "project",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="net_connections", to="eagle_import.importproject"),
                ),
            ],
            options={
                "ordering": ["net", "part_name", "pad"],
                "indexes": [
                    models.Index(fields=["project", "net"], name="eagle_impor_project_b03ce3_idx"),
                    models.Index(fields=["project", "part_name"], name="eagle_impor_project_83860c_idx"),
                ],
            },
        ),
        migrations.CreateModel(
            name="SchematicPin",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("part_name", models.CharField(max_length=100)),
                ("pad", models.CharField(blank=True, max_length=100)),
                ("pin", models.CharField(blank=True, max_length=100)),
                ("direction", models.CharField(blank=True, max_length=50)),
                ("net", models.CharField(blank=True, max_length=255)),
                (
                    "part",
                    models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="pins", to="eagle_import.schematicpart"),
                ),
                (
                    "project",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="pins", to="eagle_import.importproject"),
                ),
            ],
            options={
                "ordering": ["part_name", "pad", "pin"],
                "indexes": [
                    models.Index(fields=["project", "part_name"], name="eagle_impor_project_e3cbea_idx"),
                    models.Index(fields=["project", "net"], name="eagle_impor_project_1b1552_idx"),
                ],
            },
        ),
        migrations.CreateModel(
            name="LibraryConnect",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("gate", models.CharField(blank=True, max_length=100)),
                ("pin", models.CharField(blank=True, max_length=100)),
                ("pad", models.CharField(blank=True, max_length=100)),
                (
                    "device",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="connects", to="eagle_import.librarydevice"),
                ),
                (
                    "project",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="library_connects", to="eagle_import.importproject"),
                ),
            ],
            options={
                "ordering": ["device_id", "gate", "pin", "pad"],
                "indexes": [models.Index(fields=["project", "pin", "pad"], name="eagle_impor_project_f548c9_idx")],
            },
        ),
        migrations.CreateModel(
            name="LibraryAttribute",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("technology_name", models.CharField(blank=True, max_length=255)),
                ("name", models.CharField(max_length=255)),
                ("value", models.TextField(blank=True)),
                (
                    "device",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="attributes", to="eagle_import.librarydevice"),
                ),
                (
                    "project",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="library_attributes", to="eagle_import.importproject"),
                ),
            ],
            options={
                "ordering": ["device_id", "technology_name", "name"],
                "indexes": [models.Index(fields=["project", "name"], name="eagle_impor_project_139d99_idx")],
            },
        ),
        migrations.CreateModel(
            name="PartLibraryMatch",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "confidence",
                    models.CharField(
                        choices=[
                            ("exacto", "Exacto"),
                            ("probable", "Probable"),
                            ("ambiguo", "Ambiguo"),
                            ("no_encontrado", "No encontrado"),
                        ],
                        max_length=32,
                    ),
                ),
                ("notes", models.TextField(blank=True)),
                (
                    "device",
                    models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="part_matches", to="eagle_import.librarydevice"),
                ),
                (
                    "deviceset",
                    models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="part_matches", to="eagle_import.librarydeviceset"),
                ),
                (
                    "part",
                    models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="library_match", to="eagle_import.schematicpart"),
                ),
                (
                    "project",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="matches", to="eagle_import.importproject"),
                ),
            ],
            options={
                "ordering": ["part__part"],
                "indexes": [models.Index(fields=["project", "confidence"], name="eagle_impor_project_a46693_idx")],
            },
        ),
    ]

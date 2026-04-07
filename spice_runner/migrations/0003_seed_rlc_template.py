from django.db import migrations


RLC_TEMPLATE = """* RLC low-pass test
V1 in 0 DC {{VIN_DC}} AC 1
R1 in n1 {{R1_VALUE}}
L1 n1 out {{L1_VALUE}}
C1 out 0 {{C1_VALUE}}

.op
.ac dec 10 1 100k
.tran {{TRAN_STEP}} {{TRAN_STOP}}
.end
"""


PARAMETERS = [
    ("VIN_DC", "Voltaje DC de entrada", "5", "spice_value", "Voltaje DC de V1."),
    ("R1_VALUE", "R1", "100", "spice_value", "Valor de la resistencia serie."),
    ("L1_VALUE", "L1", "1m", "spice_value", "Valor del inductor."),
    ("C1_VALUE", "C1", "10u", "spice_value", "Valor del capacitor."),
    ("TRAN_STEP", "Paso transient", "0.1ms", "spice_value", "Paso sugerido para .tran en la plantilla."),
    ("TRAN_STOP", "Stop transient", "50ms", "spice_value", "Tiempo final para .tran en la plantilla."),
]


def seed_template(apps, schema_editor):
    SpiceTemplate = apps.get_model("spice_runner", "SpiceTemplate")
    SpiceTemplateParameter = apps.get_model("spice_runner", "SpiceTemplateParameter")
    template, _created = SpiceTemplate.objects.get_or_create(
        name="RLC low-pass parametrizado",
        defaults={
            "description": "Plantilla base para probar un filtro RLC pasa-bajo con parámetros editables.",
            "netlist_template": RLC_TEMPLATE,
        },
    )
    for index, (name, label, default, value_type, help_text) in enumerate(PARAMETERS, start=1):
        SpiceTemplateParameter.objects.get_or_create(
            template=template,
            name=name,
            defaults={
                "label": label,
                "default_value": default,
                "value_type": value_type,
                "required": True,
                "help_text": help_text,
                "sort_order": index,
            },
        )


def unseed_template(apps, schema_editor):
    SpiceTemplate = apps.get_model("spice_runner", "SpiceTemplate")
    SpiceTemplate.objects.filter(name="RLC low-pass parametrizado").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("spice_runner", "0002_spicetemplate_spicesimulation_config_snapshot_json_and_more"),
    ]

    operations = [
        migrations.RunPython(seed_template, unseed_template),
    ]

from django.contrib import admin

from .models import SpiceSimulation, SpiceSimulationConfig, SpiceTemplate, SpiceTemplateParameter


class SpiceTemplateParameterInline(admin.TabularInline):
    model = SpiceTemplateParameter
    extra = 0


@admin.register(SpiceTemplate)
class SpiceTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "created_at")
    search_fields = ("name", "description", "netlist_template")
    inlines = [SpiceTemplateParameterInline]


@admin.register(SpiceSimulationConfig)
class SpiceSimulationConfigAdmin(admin.ModelAdmin):
    list_display = ("simulation", "simulation_type", "temperature_c", "num_points")
    list_filter = ("simulation_type", "method")


@admin.register(SpiceSimulation)
class SpiceSimulationAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "status", "return_code", "source_type", "template", "created_at")
    list_filter = ("status", "source_type")
    search_fields = (
        "name",
        "netlist_text",
        "resolved_netlist_text",
        "stdout_text",
        "stderr_text",
        "error_message",
    )
    readonly_fields = (
        "created_at",
        "updated_at",
        "working_dir",
        "netlist_path",
        "log_path",
        "raw_path",
        "stdout_text",
        "stderr_text",
        "return_code",
        "command_line",
        "error_message",
    )

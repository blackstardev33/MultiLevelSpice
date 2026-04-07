from pathlib import Path

from django import forms

from .models import SpiceSimulationConfig, SpiceTemplate
from .services.control_block_builder import parse_spice_number


ALLOWED_NETLIST_EXTENSIONS = {".cir", ".sp", ".net"}


class SpiceSimulationForm(forms.Form):
    name = forms.CharField(label="Nombre", max_length=200)
    template = forms.ModelChoiceField(
        label="Plantilla parametrizada",
        queryset=SpiceTemplate.objects.none(),
        required=False,
        help_text="Opcional. Si eliges plantilla sin archivo/texto, se abrirá el panel de control.",
    )
    netlist_text = forms.CharField(
        label="Netlist SPICE pegado",
        required=False,
        widget=forms.Textarea(
            attrs={
                "rows": 14,
                "placeholder": "* RLC low-pass test\nV1 in 0 DC 5 AC 1\nR1 in n1 100\n.end",
            }
        ),
    )
    uploaded_netlist = forms.FileField(label="Archivo .cir, .sp o .net", required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["template"].queryset = SpiceTemplate.objects.all()

    def clean(self):
        cleaned_data = super().clean()
        text = (cleaned_data.get("netlist_text") or "").strip()
        uploaded_file = cleaned_data.get("uploaded_netlist")
        template = cleaned_data.get("template")

        if not text and not uploaded_file and not template:
            raise forms.ValidationError("Debes pegar un netlist, subir un archivo SPICE o elegir una plantilla.")

        if uploaded_file:
            suffix = Path(uploaded_file.name).suffix.lower()
            if suffix not in ALLOWED_NETLIST_EXTENSIONS:
                raise forms.ValidationError(
                    "Archivo inválido. Usa una extensión .cir, .sp o .net."
                )
            if uploaded_file.size == 0:
                raise forms.ValidationError("El archivo subido está vacío.")

        return cleaned_data

    def source_type(self):
        if self.cleaned_data.get("uploaded_netlist"):
            return "upload"
        if self.cleaned_data.get("template"):
            return "template"
        return "text"


class TemplateParameterForm(forms.Form):
    def __init__(self, *args, template=None, initial_parameters=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.template = template
        initial_parameters = initial_parameters or {}
        if not template:
            return
        for parameter in template.parameters.all():
            self.fields[parameter.name] = forms.CharField(
                label=parameter.label,
                required=parameter.required,
                initial=initial_parameters.get(parameter.name, parameter.default_value),
                help_text=parameter.help_text,
            )

    def clean(self):
        cleaned_data = super().clean()
        if not self.template:
            return cleaned_data
        for parameter in self.template.parameters.all():
            value = cleaned_data.get(parameter.name)
            if value in (None, ""):
                continue
            if parameter.value_type == "int":
                try:
                    cleaned_data[parameter.name] = str(int(value))
                except ValueError as exc:
                    raise forms.ValidationError(f"{parameter.label} debe ser entero.") from exc
            elif parameter.value_type == "float":
                try:
                    cleaned_data[parameter.name] = str(float(value))
                except ValueError as exc:
                    raise forms.ValidationError(f"{parameter.label} debe ser float.") from exc
            elif parameter.value_type == "spice_value":
                try:
                    parse_spice_number(value)
                except ValueError as exc:
                    raise forms.ValidationError(f"{parameter.label} debe ser un valor SPICE válido.") from exc
        return cleaned_data


class SpiceSimulationControlForm(forms.ModelForm):
    class Meta:
        model = SpiceSimulationConfig
        fields = [
            "simulation_type",
            "dc_source",
            "dc_start_value",
            "dc_end_value",
            "ac_sweep_type",
            "ac_start_freq",
            "ac_end_freq",
            "tran_start_time",
            "tran_stop_time",
            "tran_tmax",
            "num_points",
            "max_num_points",
            "temperature_c",
            "abstol",
            "gmin",
            "pivrel",
            "itl1",
            "itl2",
            "pivtol",
            "reltol",
            "vntol",
            "rshunt",
            "chgtol",
            "itl4",
            "method",
            "srcsteps",
            "trtol",
        ]
        widgets = {
            "simulation_type": forms.RadioSelect,
            "ac_sweep_type": forms.Select,
            "method": forms.Select,
        }

    def clean(self):
        cleaned_data = super().clean()
        simulation_type = cleaned_data.get("simulation_type")
        if simulation_type == SpiceSimulationConfig.TYPE_DC:
            self._require(cleaned_data, "dc_source", "Fuente DC")
            self._require(cleaned_data, "dc_start_value", "Valor inicial DC")
            self._require(cleaned_data, "dc_end_value", "Valor final DC")
            self._validate_spice_value(cleaned_data, "dc_start_value")
            self._validate_spice_value(cleaned_data, "dc_end_value")
        elif simulation_type == SpiceSimulationConfig.TYPE_AC:
            self._require(cleaned_data, "ac_sweep_type", "Tipo de barrido AC")
            self._require(cleaned_data, "ac_start_freq", "Frecuencia inicial AC")
            self._require(cleaned_data, "ac_end_freq", "Frecuencia final AC")
            self._validate_spice_value(cleaned_data, "ac_start_freq")
            self._validate_spice_value(cleaned_data, "ac_end_freq")
        elif simulation_type == SpiceSimulationConfig.TYPE_TRAN:
            self._require(cleaned_data, "tran_stop_time", "Tiempo final transitorio")
            self._validate_spice_value(cleaned_data, "tran_stop_time")
            if cleaned_data.get("tran_start_time"):
                self._validate_spice_value(cleaned_data, "tran_start_time")
                if parse_spice_number(cleaned_data["tran_stop_time"]) <= parse_spice_number(cleaned_data["tran_start_time"]):
                    self.add_error("tran_stop_time", "El tiempo final debe ser mayor que el tiempo inicial.")
            if cleaned_data.get("tran_tmax"):
                self._validate_spice_value(cleaned_data, "tran_tmax")

        for field in [
            "temperature_c",
            "abstol",
            "gmin",
            "pivrel",
            "pivtol",
            "reltol",
            "vntol",
            "chgtol",
            "trtol",
        ]:
            self._validate_spice_value(cleaned_data, field)
        return cleaned_data

    def _require(self, cleaned_data, field, label):
        if not cleaned_data.get(field):
            self.add_error(field, f"{label} es obligatorio.")

    def _validate_spice_value(self, cleaned_data, field):
        value = cleaned_data.get(field)
        if value in (None, ""):
            return
        try:
            parse_spice_number(value)
        except ValueError as exc:
            self.add_error(field, str(exc))

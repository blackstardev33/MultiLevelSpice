import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from .forms import SpiceSimulationForm
from .forms import SpiceSimulationControlForm
from .models import SpiceSimulation, SpiceSimulationConfig, SpiceTemplate, SpiceTemplateParameter
from .services.control_block_builder import build_simulation_commands
from .services.inspection import inspect_ngspice_log, inspect_netlist
from .services.netlist_builder import build_final_netlist
from .services.ngspice_runner import run_ngspice
from .services.template_renderer import TemplateRenderError, render_spice_template


SAMPLE_NETLIST = """* RLC low-pass test
V1 in 0 DC 5 AC 1
R1 in n1 100
L1 n1 out 1m
C1 out 0 10u
.op
.ac dec 10 1 100k
.tran 0.1ms 50ms
.end
"""

SAMPLE_LOG = """
Note: No compatibility mode selected!

Circuit: * rlc low-pass test

ASCII raw file "output.raw"
Doing analysis at TEMP = 27.000000 and TNOM = 27.000000

Using SPARSE 1.3 as Direct Linear Solver
No. of Data Columns : 6
No. of Data Rows : 51
No. of Data Columns : 5
No. of Data Rows : 1
No. of Data Columns : 6

Initial Transient Solution
--------------------------

Node                                   Voltage
----                                   -------
in                                           5
n1                                           5
out                                          5
l1#branch                                    0
v1#branch                                    0

No. of Data Rows : 508

Total analysis time (seconds) = 0.0043933
Total elapsed time (seconds) = 0.010
"""


class SpiceSimulationFormTests(TestCase):
    def test_requires_text_or_upload(self):
        form = SpiceSimulationForm(data={"name": "Empty"})
        self.assertFalse(form.is_valid())
        self.assertIn("Debes pegar", str(form.errors))

    def test_rejects_invalid_extension(self):
        form = SpiceSimulationForm(
            data={"name": "Bad"},
            files={"uploaded_netlist": SimpleUploadedFile("bad.txt", SAMPLE_NETLIST.encode())},
        )
        self.assertFalse(form.is_valid())
        self.assertIn("extensión", str(form.errors))

    def test_accepts_text_netlist(self):
        form = SpiceSimulationForm(data={"name": "OK", "netlist_text": SAMPLE_NETLIST})
        self.assertTrue(form.is_valid())


class SpiceInspectionTests(TestCase):
    def test_inspect_netlist_extracts_sources_components_and_analyses(self):
        summary = inspect_netlist(SAMPLE_NETLIST)
        self.assertEqual(summary["title"], "* RLC low-pass test")
        self.assertEqual(summary["sources"][0]["name"], "V1")
        self.assertEqual(summary["sources"][0]["dc"], "5")
        self.assertEqual(summary["sources"][0]["ac"], "1")
        self.assertEqual({item["command"] for item in summary["analyses"]}, {".op", ".ac", ".tran"})
        self.assertEqual([item["name"] for item in summary["components"]], ["R1", "L1", "C1"])

    def test_inspect_ngspice_log_extracts_metadata_blocks_and_node_table(self):
        summary = inspect_ngspice_log(SAMPLE_LOG)
        metadata_names = {item["name"] for item in summary["metadata"]}
        self.assertIn("Modo de compatibilidad", metadata_names)
        self.assertIn("Solver", metadata_names)
        self.assertEqual(len(summary["data_blocks"]), 3)
        self.assertEqual(summary["data_blocks"][0]["rows"], 51)
        self.assertEqual(summary["node_voltage_rows"][0], {"node": "in", "voltage": "5"})
        self.assertEqual(summary["node_voltage_rows"][-1], {"node": "v1#branch", "voltage": "0"})


class SpiceTemplateRendererTests(TestCase):
    def test_renders_placeholders(self):
        rendered = render_spice_template("V1 in 0 DC {{VIN_DC}}", {"VIN_DC": "5"})
        self.assertEqual(rendered, "V1 in 0 DC 5")

    def test_detects_missing_placeholder(self):
        with self.assertRaises(TemplateRenderError):
            render_spice_template("R1 in out {{R1_VALUE}}", {})


class SpiceControlBuilderTests(TestCase):
    def test_builds_op_block(self):
        config = SpiceSimulationConfig(simulation=SpiceSimulation(name="x"), simulation_type="op")
        block = build_simulation_commands(config)["control_block"]
        self.assertIn(".options", block)
        self.assertIn(".op", block)

    def test_builds_dc_ac_and_tran_blocks(self):
        sim = SpiceSimulation(name="x")
        dc = SpiceSimulationConfig(
            simulation=sim,
            simulation_type="dc",
            dc_source="V1",
            dc_start_value="0",
            dc_end_value="5",
            num_points=500,
        )
        self.assertIn(".dc V1 0 5 0.01", build_simulation_commands(dc)["control_block"])

        ac = SpiceSimulationConfig(
            simulation=sim,
            simulation_type="ac",
            ac_sweep_type="dec",
            ac_start_freq="1",
            ac_end_freq="10K",
            num_points=500,
        )
        self.assertIn(".ac dec 500 1 10K", build_simulation_commands(ac)["control_block"])

        tran = SpiceSimulationConfig(
            simulation=sim,
            simulation_type="tran",
            tran_stop_time="50ms",
            num_points=500,
        )
        self.assertIn(".tran 0.0001 50ms", build_simulation_commands(tran)["control_block"])

    def test_final_netlist_removes_duplicate_analysis_and_end(self):
        final = build_final_netlist("Title\nR1 a b 1k\n.op\n.end", ".options reltol=1e-3\n.tran 1m 10m")
        self.assertEqual(final.count(".end"), 1)
        self.assertNotIn("\n.op\n", final)
        self.assertIn(".tran 1m 10m", final)


class SpiceSimulationControlFormTests(TestCase):
    def test_requires_dc_fields_for_dc_sweep(self):
        form = SpiceSimulationControlForm(data={"simulation_type": "dc"})
        self.assertFalse(form.is_valid())
        self.assertIn("dc_source", form.errors)

    def test_accepts_default_transient_values(self):
        simulation = SpiceSimulation.objects.create(name="Config")
        config = SpiceSimulationConfig.objects.create(simulation=simulation)
        form = SpiceSimulationControlForm(instance=config, data=_control_form_data())
        self.assertTrue(form.is_valid(), form.errors)


class SpiceControlViewTests(TestCase):
    def test_update_netlist_does_not_execute_ngspice(self):
        simulation = SpiceSimulation.objects.create(
            name="Control",
            source_type=SpiceSimulation.SOURCE_TEXT,
            netlist_text=SAMPLE_NETLIST,
        )
        SpiceSimulationConfig.objects.create(simulation=simulation)
        with patch("spice_runner.views.run_ngspice") as mocked:
            response = self.client.post(
                f"/spice/{simulation.id}/control/",
                {**_control_form_data(prefix="control"), "action": "update"},
            )
        self.assertEqual(response.status_code, 302)
        mocked.assert_not_called()
        simulation.refresh_from_db()
        self.assertIn(".tran", simulation.resolved_netlist_text)
        self.assertIn(".options", simulation.control_block_text)

    def test_simulate_executes_ngspice_and_persists_snapshot(self):
        simulation = SpiceSimulation.objects.create(
            name="Control simulate",
            source_type=SpiceSimulation.SOURCE_TEXT,
            netlist_text=SAMPLE_NETLIST,
        )
        SpiceSimulationConfig.objects.create(simulation=simulation)
        with patch("spice_runner.views.run_ngspice") as mocked:
            response = self.client.post(
                f"/spice/{simulation.id}/control/",
                {**_control_form_data(prefix="control"), "action": "simulate"},
            )
        self.assertEqual(response.status_code, 302)
        mocked.assert_called_once()
        simulation.refresh_from_db()
        self.assertEqual(simulation.config_snapshot_json["simulation_type"], "tran")

    def test_template_parameters_are_rendered_in_preview(self):
        template = SpiceTemplate.objects.create(
            name="Tiny template",
            netlist_template="* Tiny\nV1 in 0 DC {{VIN_DC}}\nR1 in 0 {{R1_VALUE}}\n.end\n",
        )
        SpiceTemplateParameter.objects.create(
            template=template,
            name="VIN_DC",
            label="VIN",
            default_value="5",
            sort_order=1,
        )
        SpiceTemplateParameter.objects.create(
            template=template,
            name="R1_VALUE",
            label="R1",
            default_value="1k",
            sort_order=2,
        )
        simulation = SpiceSimulation.objects.create(
            name="Templated",
            source_type=SpiceSimulation.SOURCE_TEMPLATE,
            template=template,
        )
        SpiceSimulationConfig.objects.create(simulation=simulation)
        data = {
            **_control_form_data(prefix="control"),
            "param-VIN_DC": "12",
            "param-R1_VALUE": "2k",
            "action": "update",
        }
        response = self.client.post(f"/spice/{simulation.id}/control/", data)
        self.assertEqual(response.status_code, 302)
        simulation.refresh_from_db()
        self.assertIn("V1 in 0 DC 12", simulation.resolved_netlist_text)
        self.assertEqual(simulation.parameter_snapshot_json["R1_VALUE"], "2k")


class NgspiceRunnerTests(TestCase):
    def test_successful_run_creates_expected_paths_and_status(self):
        with tempfile.TemporaryDirectory() as media_root:
            with self.settings(MEDIA_ROOT=media_root):
                simulation = SpiceSimulation.objects.create(
                    name="Smoke",
                    source_type=SpiceSimulation.SOURCE_TEXT,
                    netlist_text=SAMPLE_NETLIST,
                )

                def fake_run(command, capture_output, text, cwd, timeout, shell):
                    Path(cwd, "output.log").write_text("ngspice log", encoding="utf-8")
                    Path(cwd, "output.raw").write_text("raw data", encoding="utf-8")
                    return subprocess.CompletedProcess(command, 0, "stdout ok", "")

                with patch("spice_runner.services.ngspice_runner.subprocess.run", side_effect=fake_run) as mocked:
                    run_ngspice(simulation)

                simulation.refresh_from_db()
                self.assertEqual(simulation.status, SpiceSimulation.STATUS_SUCCESS)
                self.assertEqual(simulation.return_code, 0)
                self.assertIn("ngspice", simulation.command_line.lower())
                self.assertIn("-b", simulation.command_line)
                self.assertTrue(Path(simulation.netlist_path).exists())
                self.assertTrue(Path(simulation.log_path).exists())
                self.assertTrue(Path(simulation.raw_path).exists())
                self.assertEqual(simulation.log_text, "ngspice log")
                mocked.assert_called_once()

    def test_ngspice_missing_is_recorded_as_error(self):
        with tempfile.TemporaryDirectory() as media_root:
            with self.settings(MEDIA_ROOT=media_root):
                simulation = SpiceSimulation.objects.create(
                    name="Missing",
                    source_type=SpiceSimulation.SOURCE_TEXT,
                    netlist_text=SAMPLE_NETLIST,
                )
                with patch(
                    "spice_runner.services.ngspice_runner.subprocess.run",
                    side_effect=FileNotFoundError("ngspice"),
                ):
                    run_ngspice(simulation)

                simulation.refresh_from_db()
                self.assertEqual(simulation.status, SpiceSimulation.STATUS_ERROR)
                self.assertIn("No se encontró el ejecutable ngspice configurado", simulation.error_message)

    def test_timeout_is_recorded_as_error(self):
        with tempfile.TemporaryDirectory() as media_root:
            with self.settings(MEDIA_ROOT=media_root):
                simulation = SpiceSimulation.objects.create(
                    name="Timeout",
                    source_type=SpiceSimulation.SOURCE_TEXT,
                    netlist_text=SAMPLE_NETLIST,
                )
                with patch(
                    "spice_runner.services.ngspice_runner.subprocess.run",
                    side_effect=subprocess.TimeoutExpired(["ngspice"], 1, output="out", stderr="err"),
                ):
                    run_ngspice(simulation, timeout=1)

                simulation.refresh_from_db()
                self.assertEqual(simulation.status, SpiceSimulation.STATUS_ERROR)
                self.assertIn("Timeout", simulation.error_message)
                self.assertEqual(simulation.stdout_text, "out")
                self.assertEqual(simulation.stderr_text, "err")


class SpiceSimulationViewTests(TestCase):
    def test_list_and_create_pages_render(self):
        response = self.client.get("/spice/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Simulaciones SPICE")

        response = self.client.get("/spice/new/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Nueva simulación SPICE")

    def test_detail_page_renders(self):
        simulation = SpiceSimulation.objects.create(
            name="Rendered",
            source_type=SpiceSimulation.SOURCE_TEXT,
            netlist_text=SAMPLE_NETLIST,
        )
        response = self.client.get(f"/spice/{simulation.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Rendered")
        self.assertContains(response, "Lectura lógica del netlist")

    def test_compare_page_renders(self):
        left = SpiceSimulation.objects.create(name="A", config_snapshot_json={"simulation_type": "tran"})
        right = SpiceSimulation.objects.create(name="B", config_snapshot_json={"simulation_type": "op"})
        response = self.client.get(f"/spice/compare/?left={left.id}&right={right.id}")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Diferencias básicas")
        self.assertContains(response, "Config: simulation_type")


def _control_form_data(prefix=""):
    prefix = f"{prefix}-" if prefix else ""
    return {
        f"{prefix}simulation_type": "tran",
        f"{prefix}dc_source": "",
        f"{prefix}dc_start_value": "",
        f"{prefix}dc_end_value": "",
        f"{prefix}ac_sweep_type": "dec",
        f"{prefix}ac_start_freq": "1",
        f"{prefix}ac_end_freq": "10K",
        f"{prefix}tran_start_time": "",
        f"{prefix}tran_stop_time": "50ms",
        f"{prefix}tran_tmax": "",
        f"{prefix}num_points": "500",
        f"{prefix}max_num_points": "2000",
        f"{prefix}temperature_c": "25.0",
        f"{prefix}abstol": "1e-12",
        f"{prefix}gmin": "1e-12",
        f"{prefix}pivrel": "1e-3",
        f"{prefix}itl1": "100",
        f"{prefix}itl2": "50",
        f"{prefix}pivtol": "1e-13",
        f"{prefix}reltol": "1e-3",
        f"{prefix}vntol": "1e-6",
        f"{prefix}rshunt": "OFF",
        f"{prefix}chgtol": "1e-15",
        f"{prefix}itl4": "10",
        f"{prefix}method": "trap",
        f"{prefix}srcsteps": "0",
        f"{prefix}trtol": "7",
    }

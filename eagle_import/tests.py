from pathlib import Path
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase

from .models import ImportProject, PartLibraryMatch, UploadedArtifact
from .parsers import parse_bom, parse_lbr, parse_netlist, parse_partlist, parse_pinlist
from .services import import_eagle_exports


REF_DIR = Path(__file__).resolve().parent.parent / "ref"


class EagleParserTests(SimpleTestCase):
    def test_parse_partlist_reference(self):
        rows = parse_partlist(REF_DIR / "partlist")
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0]["part"], "C1")
        self.assertEqual(rows[0]["package"], "0603")

    def test_parse_pinlist_reference_carries_part_name(self):
        rows = parse_pinlist(REF_DIR / "pinlist")
        self.assertEqual(len(rows), 10)
        self.assertEqual(rows[1]["part"], "C1")
        self.assertEqual(rows[1]["net"], "N$3")

    def test_parse_netlist_reference_carries_net_name(self):
        rows = parse_netlist(REF_DIR / "netlist")
        self.assertEqual(len(rows), 10)
        self.assertEqual(rows[1]["net"], "N$1")
        self.assertEqual(rows[1]["part"], "R1")

    def test_parse_bom_reference(self):
        rows = parse_bom(REF_DIR / "bom")
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0]["prod_id"], "CAP-13930")
        self.assertIn("ceramic", rows[0]["description"])

    def test_parse_lbr_reference(self):
        data = parse_lbr(REF_DIR / "untitled.lbr")
        self.assertTrue(data["packages"])
        self.assertTrue(data["symbols"])
        self.assertTrue(data["devicesets"])
        deviceset_names = {row["name"] for row in data["devicesets"]}
        self.assertIn("SPARKFUN-CONNECTORS_CONN_02", deviceset_names)


class EagleImportServiceTests(TestCase):
    def test_import_reference_exports_and_build_matches(self):
        with tempfile.TemporaryDirectory() as media_root:
            with self.settings(MEDIA_ROOT=media_root):
                project = ImportProject.objects.create(name="Referencia")
                for filename in [
                    "partlist",
                    "pinlist",
                    "netlist",
                    "bom",
                    "untitled.lbr",
                    "Spicenetlist",
                    "untitled.dxf",
                ]:
                    UploadedArtifact.objects.create(
                        project=project,
                        original_name=filename,
                        file=SimpleUploadedFile(filename, (REF_DIR / filename).read_bytes()),
                    )

                import_eagle_exports(project.id)
                project.refresh_from_db()

                self.assertEqual(project.parts.count(), 5)
                self.assertEqual(project.pins.count(), 10)
                self.assertEqual(project.net_connections.count(), 10)
                self.assertEqual(project.bom_entries.count(), 5)
                self.assertEqual(project.library_devicesets.count(), 4)
                self.assertEqual(project.matches.count(), 5)
                self.assertFalse(
                    project.matches.filter(confidence=PartLibraryMatch.CONFIDENCE_NOT_FOUND).exists()
                )
                self.assertEqual(
                    project.artifacts.get(original_name="Spicenetlist").artifact_type,
                    UploadedArtifact.TYPE_IGNORED,
                )
                self.assertEqual(
                    project.artifacts.get(original_name="untitled.dxf").artifact_type,
                    UploadedArtifact.TYPE_IGNORED,
                )

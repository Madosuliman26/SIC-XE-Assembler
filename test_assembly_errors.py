import tempfile
import unittest
from pathlib import Path

from main import assemble_source


class AssemblyErrorTests(unittest.TestCase):
    def assemble_text(self, source):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        return assemble_source(
            source,
            rearranged=root / "rearranged.txt",
            object_path=root / "object.txt",
        )

    def test_instruction_error_is_returned_with_partial_hte_records(self):
        result = self.assemble_text(
            "TEST    START   0\n"
            "        LDA     #1\n"
            "        BADOP   X\n"
            "        RSUB\n"
            "        END\n"
        )

        self.assertIn("unknown instruction BADOP", "\n".join(result.errors))
        self.assertTrue(result.hte_records.startswith("HTEST"))
        self.assertIn("\nT", result.hte_records)
        self.assertTrue(result.hte_records.endswith("E000000"))

    def test_invalid_reservation_does_not_abort_assembly(self):
        result = self.assemble_text(
            "TEST    START   0\n"
            "BUF     RESW    invalid\n"
            "        LDA     #1\n"
            "        END\n"
        )

        self.assertIn("bad operand", "\n".join(result.errors))
        self.assertIn("\nT", result.hte_records)
        self.assertTrue(result.hte_records.endswith("E000000"))

    def test_missing_end_reports_error_and_flushes_final_text_record(self):
        result = self.assemble_text(
            "TEST    START   0\n"
            "        LDA     #1\n"
        )

        self.assertTrue(any("missing END directive" in error for error in result.errors))
        self.assertIn("T000000", result.hte_records)
        self.assertTrue(result.hte_records.endswith("E000000"))

    def test_bad_odd_length_x_byte_keeps_its_expected_location_size(self):
        result = self.assemble_text(
            "TEST    START   0\n"
            "BAD     BYTE    X'F'\n"
            "NEXT    WORD    1\n"
            "        END\n"
        )

        self.assertTrue(any("odd number of hex digits" in error for error in result.errors))
        self.assertIn("  3  000001", "\n".join(result.trace))
        self.assertIn("NEXT    000001", "\n".join(result.trace))

    def test_start_label_is_defined_and_valid_as_end_operand(self):
        result = self.assemble_text(
            "TEST    START   1000\n"
            "        LDA     #1\n"
            "        END     TEST\n"
        )

        self.assertFalse(result.errors)
        self.assertTrue(result.hte_records.endswith("E001000"))

    def test_odd_length_x_literal_is_rejected(self):
        result = self.assemble_text(
            "TEST    START   0\n"
            "        LDA     =X'F'\n"
            "        LTORG\n"
            "        END\n"
        )

        self.assertTrue(any("odd number of hex digits" in error for error in result.errors))


if __name__ == "__main__":
    unittest.main()

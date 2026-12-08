from dataclasses import dataclass
import sys
from pathlib import Path

import rearranger as rearranger_module
import assembler as assembler_module
import Yassin as output_module
from parser import parse_line


@dataclass(frozen=True)
class AssemblyResult:
    hte_records: str
    object_path: str
    trace_path: str | None
    errors: tuple[str, ...]
    rearrangement_report: tuple[str, ...]
    trace: tuple[str, ...]


def assemble_source(source_text, rearranged=None, object_path=None, trace_path=None):
    if rearranged is None:
        rearranged = "TESTFW_student_rearranged.txt"
    if object_path is None:
        object_path = "TESTFW_student_obj.txt"
    source_lines = [
        parse_line(number, raw)
        for number, raw in enumerate(source_text.splitlines(), 1)
    ]
    lines, report = rearranger_module.rearrange(source_lines)
    rearranger_module.write_rearranged(str(rearranged), lines)

    assembler_module.openfile(str(rearranged))
    assembler_module.one_pass()
    output_module.write_outputs(
        assembler_module.prog,
        str(object_path),
        str(trace_path) if trace_path is not None else None,
        report[1:],
    )

    return AssemblyResult(
        hte_records="\n".join(output_module.object_lines(assembler_module.prog)),
        object_path=str(object_path),
        trace_path=str(trace_path) if trace_path is not None else None,
        errors=tuple(output_module.errors),
        rearrangement_report=tuple(report[1:]),
        trace=tuple(output_module.trace),
    )


def assemble(source="TESTFW.txt", rearranged=None, object_path=None, trace_path=None):
    source_path = Path(source)
    if not source_path.is_file():
        raise FileNotFoundError(f"source file not found: {source_path}")

    if rearranged is None:
        rearranged = "TESTFW_student_rearranged.txt"
    if object_path is None:
        object_path = "TESTFW_student_obj.txt"
    return assemble_source(
        source_path.read_text(),
        rearranged=rearranged,
        object_path=object_path,
        trace_path=trace_path,
    )


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    source = args[0] if args else "TESTFW.txt"
    result = assemble(source)
    print(result.hte_records)
    if result.errors:
        print("\nAssembly completed with errors:")
        print("\n".join(result.errors))
    print("Done")


if __name__ == "__main__":
    main()
import sys
import assembler as b
import Yassin as w
# import rearranger as a        # Member A (uncomment when it is ready)

src = sys.argv[1] if len(sys.argv) > 1 else "TESTFW.txt"

# step 1: rearrange the source (Member A)
# report = a.rearrange(src, "TESTFW_student_rearranged.txt")   # returns the report lines
# src = "TESTFW_student_rearranged.txt"
report = []

# step 2: read the (rearranged) source and assemble it in one pass
b.openfile(src)
b.one_pass()

# step 3: write the object file and the trace file (Member C)
w.write_outputs(b.prog, "TESTFW_student_obj.txt", "TESTFW_student_trace.txt", report)
print("Done: wrote TESTFW_student_obj.txt and TESTFW_student_trace.txt")
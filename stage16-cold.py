"""One first-use mixed trial per fresh process, after imports and input generation."""
from importlib import import_module
from time import perf_counter_ns
import select16

matrix,pairs,expected = import_module("stage15-bench").inputs(200,1024,16,16,160200)
start = perf_counter_ns()
_,plan = select16.prepare(matrix,1024,3)
ready = perf_counter_ns()
try:
    for i,pair in enumerate(pairs):
        result = plan(*pair)
        if not i:
            first = perf_counter_ns()
        if result!=expected[i]:
            raise ArithmeticError(i)
finally:
    plan.close()
print("setup and first call (ms)",round((ready-start)/1e6,3),round((first-ready)/1e6,3))

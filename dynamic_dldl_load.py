import pyuavcan
import importlib
import sys

#res = pyuavcan.dsdl.compile_all(
#        [
#            "../public_regulated_data_types/uavcan",
#            ""
#        ],
#        output_directory="compiled_dsdl",
#    )

#print(type(res[0]))

base_path = "compiled_dsdl"

try:
    sys.path.insert(0, base_path)

    mod = importlib.import_module('uavcan')

    print(mod)

    mod = importlib.import_module('uavcan.node')

    print(mod)
finally:
    if base_path in sys.path:
        sys.path.remove(base_path)
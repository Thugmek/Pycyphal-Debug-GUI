import pycyphal
import importlib
import sys

KNOWN_SUBJECTS = {
    7509: "uavcan.node.Heartbeat.1.0",
    7510: "uavcan.node.port.List.1.0",
    8165: "uavcan.pnp.cluster.AppendEntries.1.0",
    8184: "uavcan.diagnostic.Record.1.0",

    600: "prusa3d.ac_controller.Status.1.0"
}

class CyphalDecoder:
    def __init__(self, base_path="compiled_dsdl"):
        self.base_path = base_path
        self.loaded_modules = {}
        self.known_subjects = {}
        self.known_services = {}

        self.compile_dsdl([
            "/home/thugmek/Documents/Prusa-Firmware-Buddy-Private/src/can/data_types/uavcan",
            "/home/thugmek/Documents/Prusa-Firmware-Buddy-Private/src/can/data_types/prusa3d"
            ])

        for id in KNOWN_SUBJECTS:
            obj = self.get_type_class(KNOWN_SUBJECTS[id])
            self.known_subjects[id] = (KNOWN_SUBJECTS[id], obj)

    def process_message(self, message):
        if message.service_not_message:
            pass
        else:
            if message.subject_or_service_id in self.known_subjects:
                message.message_type = self.known_subjects[message.subject_or_service_id][0]
                print(f"Processing message of type: {message.message_type}, data: {message.raw_data}")
                data = pycyphal.dsdl.deserialize(self.known_subjects[message.subject_or_service_id][1], [message.raw_data])
                data = pycyphal.dsdl.to_builtin(data)
                message.decoded_data = data
                print(f"Decoded message: {message.message_type} with data: {data}")

    def compile_dsdl(self, dsdl_paths):
        pycyphal.dsdl.compile_all(
            dsdl_paths,
            self.base_path,
        )

    def load_module(self,module_path):
        if module_path in self.loaded_modules:
            print(f"Module {module_path} already loaded.")
        try:
            sys.path.insert(0, self.base_path)
            mod = importlib.import_module(module_path)
            self.loaded_modules[module_path] = mod
            print(f"Loaded module: {module_path}: {mod}")
        finally:
            if self.base_path in sys.path:
                sys.path.remove(self.base_path)

    def get_type_class(self, type_class):
        parts = type_class.split('.')
        class_name = parts.pop()
        if class_name.isdigit():
            while True:
                next_part = parts.pop()
                class_name = f"{next_part}_{class_name}"
                if not next_part.isdigit():
                    break
        module_name = '.'.join(parts)
        if module_name not in self.loaded_modules:
            self.load_module(module_name)
        print(f"Getting class {class_name} from module {module_name}")
        cls = getattr(self.loaded_modules[module_name], class_name)
        print(f"Got class: {cls}")
        return cls
import pycyphal
import importlib
import sys
import json
import os
from typing import Dict, List

DEFAULT_KNOWN_SUBJECTS = {
    7509: "uavcan.node.Heartbeat.1.0",
    7510: "uavcan.node.port.List.1.0",
    8165: "uavcan.pnp.NodeIDAllocationData.2.0",
    8166: "uavcan.pnp.NodeIDAllocationData.1.0",
    8184: "uavcan.diagnostic.Record.1.0"
}

DEFAULT_KNOWN_SERVICES = {
    430: "uavcan.node.GetInfo.1.0",
    435: "uavcan.node.ExecuteCommand.1.0",
    384: "uavcan.register.Access.1.0",
    385: "uavcan.register.List.1.0",
    408: "uavcan.file.GetInfo.0.1",
    409: "uavcan.file.List.0.1",
    410: "uavcan.file.Modify.1.0",
    411: "uavcan.file.Read.1.0",
    412: "uavcan.file.Write.1.0"
}

class CyphalDecoder:
    def __init__(self, base_path="compiled_dsdl", dsdl_paths=None, known_subjects=None, known_services=None):
        self.base_path = base_path
        self.loaded_modules = {}
        self.known_subjects = {}
        self.known_services = {}
        
        # Use provided paths or defaults
        self.dsdl_paths = dsdl_paths or []
        self.configured_subjects = known_subjects or DEFAULT_KNOWN_SUBJECTS.copy()
        self.configured_services = known_services or DEFAULT_KNOWN_SERVICES.copy()
        
        # Initialize with current configuration
        self.reload_configuration()
    
    def reload_configuration(self):
        """Reload DSDL compilation and known subjects"""
        # Clear existing data
        self.loaded_modules.clear()
        self.known_subjects.clear()
        
        # Compile DSDL if paths are provided
        if self.dsdl_paths:
            try:
                self.compile_dsdl(self.dsdl_paths)
            except Exception as e:
                print(f"Warning: Failed to compile DSDL: {e}")
        
        # Load known subjects
        for subject_id, type_name in self.configured_subjects.items():
            try:
                obj = self.get_type_class(type_name)
                self.known_subjects[int(subject_id)] = (type_name, obj)
            except Exception as e:
                print(f"Warning: Failed to load subject {subject_id} ({type_name}): {e}")
        
        # Load known services
        for service_id, type_name in self.configured_services.items():
            try:
                obj = self.get_type_class(type_name)
                self.known_services[int(service_id)] = (type_name, obj)
            except Exception as e:
                print(f"Warning: Failed to load service {service_id} ({type_name}): {e}")
    
    def update_configuration(self, dsdl_paths: List[str], known_subjects: Dict[int, str], known_services: Dict[int, str]):
        """Update decoder configuration and reload"""
        self.dsdl_paths = dsdl_paths.copy()
        self.configured_subjects = known_subjects.copy()
        self.configured_services = known_services.copy()
        self.reload_configuration()

    def process_message(self, message):
        if message.service_not_message:
            # Handle service messages
            if message.subject_or_service_id in self.known_services:
                message.message_type = self.known_services[message.subject_or_service_id][0]
                try:
                    if message.is_request:
                        type_class = self.known_services[message.subject_or_service_id][1].Request
                    else:
                        type_class = self.known_services[message.subject_or_service_id][1].Response
                    data = pycyphal.dsdl.deserialize(type_class, [message.raw_data])
                    data = pycyphal.dsdl.to_builtin(data)
                    message.decoded_data = data
                except Exception as e:
                    print(f"Warning: Failed to decode service message: {e}")
        else:
            # Handle subject messages
            if message.subject_or_service_id in self.known_subjects:
                message.message_type = self.known_subjects[message.subject_or_service_id][0]
                try:
                    data = pycyphal.dsdl.deserialize(self.known_subjects[message.subject_or_service_id][1], [message.raw_data])
                    data = pycyphal.dsdl.to_builtin(data)
                    message.decoded_data = data
                except Exception as e:
                    print(f"Warning: Failed to decode subject message: {e}")

    def compile_dsdl(self, dsdl_paths):
        """Compile DSDL files from given paths"""
        # Filter out non-existent paths
        existing_paths = [path for path in dsdl_paths if os.path.exists(path)]
        if not existing_paths:
            print("Warning: No valid DSDL paths found")
            return
            
        pycyphal.dsdl.compile_all(
            existing_paths,
            self.base_path,
        )

    def load_module(self,module_path):
        if module_path in self.loaded_modules:
            return
        try:
            sys.path.insert(0, self.base_path)
            mod = importlib.import_module(module_path)
            self.loaded_modules[module_path] = mod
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
        cls = getattr(self.loaded_modules[module_name], class_name)
        return cls
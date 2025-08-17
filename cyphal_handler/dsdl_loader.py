import os
import sys
from pathlib import Path
from typing import Dict, List, Any, Optional
import logging
import nunavut
from pycyphal.dsdl import compile_dsdl

logger = logging.getLogger(__name__)

class DSDLLoader:
    def __init__(self):
        self.compiled_types: Dict[int, Any] = {}
        self.type_mappings: Dict[int, str] = {}
        self.dsdl_paths: List[Path] = []
        self._init_standard_types()
        
    def _init_standard_types(self):
        standard_mappings = {
            7509: "uavcan.node.Heartbeat",
            430: "uavcan.node.GetInfo",
            435: "uavcan.node.ExecuteCommand",
            7510: "uavcan.diagnostic.Record",
            7511: "uavcan.diagnostic.Severity",
            8184: "uavcan.time.Synchronization",
            8185: "uavcan.time.TimeSystem",
        }
        self.type_mappings.update(standard_mappings)
        
    def add_dsdl_path(self, path: str) -> bool:
        try:
            dsdl_path = Path(path)
            if dsdl_path.exists() and dsdl_path.is_dir():
                self.dsdl_paths.append(dsdl_path)
                self._compile_dsdl_files(dsdl_path)
                return True
            else:
                logger.error(f"Invalid DSDL path: {path}")
                return False
        except Exception as e:
            logger.error(f"Error adding DSDL path: {e}")
            return False
            
    def _compile_dsdl_files(self, root_path: Path):
        try:
            lookup_dirs = list(self.dsdl_paths)
            
            compiled = compile_dsdl(
                root_namespace_directories=[root_path],
                lookup_directories=lookup_dirs,
                output_directory=Path.home() / ".cyphal_view" / "compiled_dsdl"
            )
            
            for dtype in compiled:
                if hasattr(dtype, '_fixed_port_id_') and dtype._fixed_port_id_ is not None:
                    port_id = dtype._fixed_port_id_
                    self.compiled_types[port_id] = dtype
                    self.type_mappings[port_id] = dtype._full_name_
                    logger.info(f"Compiled type {dtype._full_name_} with port ID {port_id}")
                    
        except Exception as e:
            logger.error(f"Error compiling DSDL files: {e}")
            
    def add_manual_mapping(self, port_id: int, type_name: str):
        self.type_mappings[port_id] = type_name
        logger.info(f"Added manual mapping: {port_id} -> {type_name}")
        
    def get_type_for_port(self, port_id: int) -> Optional[Any]:
        return self.compiled_types.get(port_id)
        
    def get_type_name(self, port_id: int) -> str:
        return self.type_mappings.get(port_id, f"Unknown (Port {port_id})")
        
    def clear_mappings(self):
        self.compiled_types.clear()
        self.type_mappings.clear()
        self.dsdl_paths.clear()
        self._init_standard_types()
        
    def get_all_mappings(self) -> Dict[int, str]:
        return self.type_mappings.copy()
        
    def remove_dsdl_path(self, path: str) -> bool:
        try:
            dsdl_path = Path(path)
            if dsdl_path in self.dsdl_paths:
                self.dsdl_paths.remove(dsdl_path)
                self._recompile_all()
                return True
            return False
        except Exception as e:
            logger.error(f"Error removing DSDL path: {e}")
            return False
            
    def _recompile_all(self):
        self.compiled_types.clear()
        self.type_mappings.clear()
        self._init_standard_types()
        
        for path in self.dsdl_paths:
            self._compile_dsdl_files(path)
import asyncio
import time
from typing import Optional, List, Dict, Any, Callable
from dataclasses import dataclass
from datetime import datetime
import logging
import can

logger = logging.getLogger(__name__)

@dataclass
class CyphalMessage:
    timestamp: datetime
    source_node_id: Optional[int]
    port_id: int
    data_type: str
    raw_data: bytes
    decoded_data: Optional[Dict[str, Any]] = None
    transfer_id: Optional[int] = None
    priority: Optional[str] = None
    
class CyphalReceiver:
    def __init__(self, loop: asyncio.AbstractEventLoop):
        self.loop = loop
        self.message_callback: Optional[Callable] = None
        self.running = False
        self.message_counter = 0
        self.bus = can.Bus(interface='socketcan', channel='vcan0', bitrate=125000)
        self.reader = can.io.AsyncBufferedReader()
        self.notifier = None

    def print_message(msg: can.Message) -> None:
        """Regular callback function. Can also be a coroutine."""
        print(msg)
        
    def set_message_callback(self, callback: Callable):
        self.message_callback = callback
        
    def add_dsdl_type(self, port_id: int, data_type: Any):
        self.dsdl_lookup[port_id] = data_type
        
    async def start(self, transport_config: Dict[str, Any]):
        try:          
            self.running = True
            asyncio.run_coroutine_threadsafe(self._receive_loop(), self.loop)
            
        except Exception as e:
            logger.error(f"Failed to start Cyphal receiver: {e}")
            raise
            
    async def stop(self):
        self.running = False
        
    async def _receive_loop(self):
        loop = asyncio.get_event_loop()
        self.notifier = can.Notifier(self.bus, [self.reader], loop=loop)
        async for msg in self.reader:
            print(f"Received: {msg}")
        while self.running:
            try:
                msg = await self.reader.get_message()
                print(f"got message: {msg}")

                timestamp = time.time()
                message = CyphalMessage(
                    timestamp=datetime.fromtimestamp(timestamp),
                    source_node_id=1234,
                    port_id=567,
                    data_type="data_type",
                    raw_data=b"12345678",
                    decoded_data={"time":timestamp}
                )

                if self.message_callback:
                    self.message_callback(message)
            except Exception as e:
                logger.error(f"Error in receive loop: {e}")
                await asyncio.sleep(0.1)
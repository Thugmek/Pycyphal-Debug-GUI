import asyncio
import time
from typing import Optional, List, Dict, Any, Callable
from dataclasses import dataclass
from datetime import datetime
import logging
import can

logger = logging.getLogger(__name__)

KNOWN_MESSAGE_TYPES = {
    # Node messages
        7509: "uavcan.node.Heartbeat",
        7510: "uavcan.node.port.List",
        
        # Node services  
        430: "uavcan.node.GetInfo",
        435: "uavcan.node.ExecuteCommand",
        
        # Register services
        384: "uavcan.register.Access",
        385: "uavcan.register.List",
        
        # File services
        408: "uavcan.file.GetInfo",
        409: "uavcan.file.List", 
        410: "uavcan.file.Modify",
        411: "uavcan.file.Read",
        412: "uavcan.file.Write",
        
        # Time
        7168: "uavcan.time.Synchronization",
        510: "uavcan.time.GetSynchronizationMasterInfo",
        
        # Diagnostic
        8184: "uavcan.diagnostic.Record",
        8185: "uavcan.diagnostic.Severity",
        
        # PnP
        8164: "uavcan.pnp.NodeIdAllocationData",
        8165: "uavcan.pnp.cluster.AppendEntries",
        8166: "uavcan.pnp.cluster.Discovery",
        8167: "uavcan.pnp.cluster.RequestVote",
        
        # Internet
        8174: "uavcan.internet.udp.HandleIncomingPacket",
        8175: "uavcan.internet.udp.OutgoingPacket",
        
        # Metatransport
        8185: "uavcan.metatransport.can.DataClassic",
        8186: "uavcan.metatransport.can.DataFD",
        8187: "uavcan.metatransport.can.Error",
        8188: "uavcan.metatransport.can.RTR",
        8189: "uavcan.metatransport.ethernet.Frame",
        8190: "uavcan.metatransport.serial.Fragment",
        8191: "uavcan.metatransport.udp.Endpoint",
        8192: "uavcan.metatransport.udp.Frame",
}

@dataclass
class CyphalMessage:
    timestamp: datetime
    priority: int
    service_not_message: bool
    anonymous: Optional[bool]
    subject_or_service_id: int
    is_request: Optional[bool]
    source_node_id: int
    destination_node_id: int
    transfer_id: int
    raw_data: bytes
    message_type = None
    decoded_data = None
    
class CyphalReceiver:
    def __init__(self, loop: asyncio.AbstractEventLoop):
        self.loop = loop
        self.message_callback: Optional[Callable] = None
        self.running = False
        self.message_counter = 0
        # Enable CAN FD support with fd=True
        self.bus = can.Bus(interface='socketcan', channel='vcan0', fd=True)
        self.reader = can.AsyncBufferedReader()
        self.notifier = None
        self.partial_messages = {}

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
        while self.running:
            try:
                msg = await self.reader.get_message()
                print(f"got message: {msg}")
                message = self.process_frame(msg)
                if message:
                    self.try_message_decode(message)
                    if self.message_callback:
                        self.message_callback(message)
            except Exception as e:
                logger.error(f"Error in receive loop: {e}")
                await asyncio.sleep(0.1)

    def process_frame(self, frame:can.Message) -> Optional[CyphalMessage]:
        if not frame.is_extended_id:
            print(f"non-extended frame cant be cyphal message")
            return None

        frame_id = frame.arbitration_id

        priority = frame_id>>26
        is_service = frame_id & (1<<25)

        tailbit = frame.data[-1]
        is_start = tailbit & (1<<7)
        is_end = tailbit & (1<<6)
        toggle_bit = tailbit & (1<<5)
        transfer_id = tailbit & 0b11111

        if is_service:
            request_not_response = frame_id & (1<<24)
            r23 = frame_id & (1<<23)
            service_id = (frame_id>>14)&0b1_1111_1111
            destination_id = (frame_id>>7)&0b111_1111
            source_id = frame_id&0b111_1111
            message = CyphalMessage(
                timestamp=datetime.fromtimestamp(frame.timestamp),
                priority=priority,
                service_not_message=True,
                anonymous=None,
                subject_or_service_id=service_id,
                is_request = request_not_response,
                source_node_id=source_id,
                destination_node_id=destination_id,
                transfer_id=transfer_id,
                raw_data=frame.data[:-1]
                )
        else:
            anonymous = frame_id & (1<<24)
            r23 = frame_id & (1<<23)
            r22 = frame_id & (1<<22)
            r21 = frame_id & (1<<21)
            subject_id = (frame_id>>8)&0b1_1111_1111_1111
            r7 = frame_id & (1<<7)
            source_id = frame_id&0b111_1111
            message = CyphalMessage(
                timestamp=datetime.fromtimestamp(frame.timestamp),
                priority=priority,
                service_not_message=False,
                anonymous=anonymous,
                subject_or_service_id=subject_id,
                is_request = None,
                source_node_id=source_id,
                destination_node_id=None,
                transfer_id=transfer_id,
                raw_data=frame.data[:-1]
                )

        if is_start and is_end:
            return message

        part_index = f"{message.source_node_id}_{message.subject_or_service_id}_{message.transfer_id}"

        if is_start:
            self.partial_messages[part_index] = [message]
        else:
            if part_index in self.partial_messages:
                self.partial_messages[part_index].append(message)
            else:
                return None

        if is_end:
            full_msg = self.partial_messages[part_index][0]
            for part in self.partial_messages[part_index][1:]:
                full_msg.raw_data = full_msg.raw_data + part.raw_data
            return full_msg

    def try_message_decode(self, message:can.Message) -> None:
        if message.service_not_message:
            pass
        else:
            if message.subject_or_service_id in KNOWN_MESSAGE_TYPES:
                message.message_type = KNOWN_MESSAGE_TYPES[message.subject_or_service_id]

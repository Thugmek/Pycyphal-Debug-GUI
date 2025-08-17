#!/usr/bin/env python3
"""
Test script to verify core Cyphal functionality without GUI
"""

import asyncio
import logging
from cyphal_handler.receiver_simple import CyphalReceiver, CyphalMessage

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def message_callback(message: CyphalMessage):
    print(f"\nMessage received:")
    print(f"  Timestamp: {message.timestamp}")
    print(f"  Port ID: 0x{message.port_id:04X} ({message.port_id})")
    print(f"  Data type: {message.data_type}")
    print(f"  Source: {message.source_node_id if message.source_node_id else 'Anonymous'}")
    print(f"  Raw data size: {len(message.raw_data)} bytes")

async def test_receiver():
    loop = asyncio.get_event_loop()
    receiver = CyphalReceiver(loop)
    receiver.set_message_callback(message_callback)
    
    # Test configuration
    config = {
        'type': 'can',
        'interface': 'vcan0',  # Virtual CAN for testing
        'node_id': None  # Anonymous node
    }
    
    print("Testing Cyphal receiver initialization...")
    print(f"Transport config: {config}")
    
    try:
        await receiver.start(config)
        print("✓ Receiver started successfully")
        
        # Subscribe to heartbeat messages
        await receiver.subscribe_to_subject(7509)  # Heartbeat
        print("✓ Subscribed to Heartbeat (port 7509)")
        
        print("\nWaiting for messages (press Ctrl+C to stop)...")
        await asyncio.sleep(10)  # Run for 10 seconds
        
    except Exception as e:
        print(f"✗ Error: {e}")
    finally:
        await receiver.stop()
        print("\n✓ Receiver stopped")

if __name__ == "__main__":
    print("Cyphal View Core Test")
    print("=" * 40)
    
    try:
        asyncio.run(test_receiver())
    except KeyboardInterrupt:
        print("\nTest interrupted by user")
    except Exception as e:
        print(f"Test failed: {e}")
        import traceback
        traceback.print_exc()
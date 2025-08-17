import can

bus = can.Bus(channel='vcan0', interface='socketcan')
while True:
    print("Receiving message...")
    message = bus.recv()
    print(message)
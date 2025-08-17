# Cyphal View

A Python-based GUI application for monitoring and analyzing Cyphal/UAVCAN network messages, similar to Wireshark but specialized for Cyphal protocols.

## Multiple Versions Available

Due to Qt6 display dependencies, three versions are provided:

1. **cyphal_view.py** - Full-featured Qt6 GUI (requires libxcb-cursor0)
2. **cyphal_view_tk.py** - Tkinter-based GUI (works without Qt)
3. **cyphal_view_console.py** - Console/terminal version (no GUI dependencies)

## Features

- **Wireshark-like Interface**: Familiar split-view layout with message list and detailed inspection
- **Multiple Transport Support**: CAN, UDP, and Serial transports
- **DSDL Support**: Load and parse DSDL definitions for proper message decoding
- **Message Filtering**: Subscribe to specific port IDs
- **Real-time Monitoring**: Live capture and display of network messages
- **Message Export**: Export captured messages to JSON or CSV formats
- **Fully GUI Configurable**: No command-line parameters required

## Installation

### Prerequisites

- Python 3.8 or higher
- Qt6 libraries
- XCB libraries for Qt on Linux

### System Dependencies (Linux)

For Ubuntu/Debian:
```bash
sudo apt-get install libxcb-cursor0 libxcb-cursor-dev
```

For other distributions, install the equivalent xcb-cursor package.

### Install Python Dependencies

```bash
pip install -r requirements.txt
```

### Required Python Packages

- PyQt6 >= 6.5.0
- pycyphal >= 1.15.0
- nunavut >= 2.3.0
- ruamel.yaml >= 0.17.0
- pyserial >= 3.5
- python-can >= 4.2.0

## Usage

### Starting the Application

Choose the version that works best for your system:

#### Option 1: Qt6 Version (Full Features)
```bash
# Install system dependency first
sudo apt-get install libxcb-cursor0

# Run the application
python cyphal_view.py
```

#### Option 2: Tkinter Version (No Qt Required)
```bash
python cyphal_view_tk.py
```

#### Option 3: Console Version (No GUI)
```bash
python cyphal_view_console.py
```

#### Helper Script
```bash
# Attempts to run with appropriate backend
./run_cyphal_view.sh
```

### Configuration

1. **Transport Settings**:
   - Click the "Configure" button or go to Configuration → Transport Settings
   - Select transport type (CAN, UDP, or Serial)
   - Configure interface settings (e.g., can0 for CAN, /dev/ttyUSB0 for Serial)
   - Set local node ID (or leave as Anonymous)

2. **DSDL Management**:
   - Click the "DSDL" button or go to Configuration → DSDL Manager
   - Add paths to DSDL definition directories
   - Configure manual port ID mappings for custom messages
   - Standard UAVCAN types are pre-configured

3. **Message Subscriptions**:
   - In the Configuration dialog, go to the Subscriptions tab
   - Add port IDs you want to monitor
   - Use "Add Default Subscriptions" for common UAVCAN messages

### Capturing Messages

1. Configure transport and subscriptions
2. Click "▶ Start" to begin capturing
3. Messages appear in the top panel with:
   - Timestamp
   - Source node ID
   - Port ID (hex and decimal)
   - Data type
   - Transfer ID
   - Priority

4. Click on any message to view details in the bottom panel:
   - **Decoded Data**: Structured view of message fields
   - **Raw Data**: Hexadecimal view
   - **Transfer Info**: Metadata about the message

5. Click "◼ Stop" to stop capturing

### Exporting Data

- File → Export Messages
- Choose JSON or CSV format
- Select destination file

## Interface Overview

### Main Window Components

- **Toolbar**: Quick access to Start/Stop capture, Clear messages, Configure, and DSDL management
- **Message List** (Top): Table showing all captured messages with key information
- **Message Detail** (Bottom): Tabbed view with decoded data, raw hex, and transfer information
- **Status Bar**: Shows capture status and message count

### Color Coding

Messages are color-coded by port ID range:
- Green: Port IDs 0-999 (typically standard messages)
- Blue: Port IDs 1000-6999 (application-specific)
- Red: Port IDs 7000+ (vendor-specific)

## Troubleshooting

### Qt Display Issues

If you get "libxcb-cursor.so.0 => not found" error:
```bash
# Install the missing library
sudo apt-get install libxcb-cursor0

# Or use the Tkinter version instead
python cyphal_view_tk.py

# Or use the console version
python cyphal_view_console.py
```

### CAN Interface Issues

Ensure your CAN interface is properly configured:
```bash
sudo ip link set can0 type can bitrate 1000000
sudo ip link set up can0
```

### Permission Issues

For serial ports, ensure your user is in the dialout group:
```bash
sudo usermod -a -G dialout $USER
```

### Missing DSDL Definitions

If messages show as "Unknown", ensure:
1. DSDL paths are correctly configured
2. The DSDL definitions match your network's data types
3. Port ID mappings are configured for non-fixed port IDs

## License

This application is provided as-is for Cyphal/UAVCAN network monitoring and debugging purposes.
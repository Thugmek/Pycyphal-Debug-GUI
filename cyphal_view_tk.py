#!/usr/bin/env python3
"""
Cyphal View with Tkinter GUI - Alternative to Qt version
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import asyncio
import threading
import json
import time
import logging
import hashlib
import os
from datetime import datetime
from typing import List, Dict, Any
from cyphal_handler.receiver_simple import CyphalReceiver, CyphalMessage
from cyphal_handler.cyphal_decoder import CyphalDecoder
from message_filter import MessageFilter

class CyphalViewTk:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Cyphal View - Network Monitor")
        self.root.geometry("1200x700")

        self.messages: List[CyphalMessage] = []
        self.message_filter = MessageFilter()
        self.receiver = None
        self.loop = None
        self.is_capturing = False
        self.config = {
            'type': 'can',
            'interface': 'can0',
            'node_id': None
        }
        # Load DSDL configuration
        self.dsdl_config = self.load_dsdl_config()
        self.decoder = CyphalDecoder(
            dsdl_paths=self.dsdl_config.get('dsdl_paths'),
            known_subjects=self.dsdl_config.get('known_subjects'),
            known_services=self.dsdl_config.get('known_services')
        )
        
        # Color palette for node/subject combinations (60 soft colors)
        self.color_palette = [
            '#FFE6E6', '#E6F3FF', '#E6FFE6', '#FFF0E6', '#F0E6FF',
            '#E6FFF0', '#FFE6F0', '#F0FFE6', '#E6E6FF', '#FFFFE6',
            '#FFE6CC', '#CCE6FF', '#E6FFCC', '#FFCCE6', '#CCFFE6',
            '#F3E6FF', '#E6F0FF', '#FFF3E6', '#E6CCFF', '#CCFFF3',
            '#FFE6F3', '#F3FFE6', '#E6FFF3', '#CCE6F3', '#F3E6CC',
            '#FFCCCC', '#CCCCFF', '#CCFFCC', '#FFCCF0', '#F0CCFF',
            '#CCFFF0', '#FFCCF3', '#F3FFCC', '#CCCCF3', '#F3CCCC',
            '#FFD9B3', '#B3D9FF', '#B3FFD9', '#FFB3D9', '#D9B3FF',
            '#B3FFD9', '#FFD9F0', '#D9FFB3', '#B3B3FF', '#FFFFB3',
            '#FFB3B3', '#B3B3D9', '#B3D9B3', '#D9B3B3', '#B3D9D9',
            '#E6B3FF', '#B3E6FF', '#FFE6B3', '#B3FFE6', '#E6FFB3',
            '#FFBFBF', '#BFBFFF', '#BFFFBF', '#FFBFDF', '#DFBFFF',
            '#BFFFDF', '#FFDFBF', '#DFFFBF', '#BFBFDF', '#DFBFBF'
        ]
        
        # Cache for color assignments
        self.color_cache = {}
        
        self.setup_ui()
        self.start_async_loop()
        
        # Check if DSDL configuration is needed
        self.root.after(100, self.check_first_time_setup)
        
    def setup_ui(self):
        # Menu bar
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Export Messages...", command=self.export_messages)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.quit)
        
        capture_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Capture", menu=capture_menu)
        capture_menu.add_command(label="Start", command=self.start_capture)
        capture_menu.add_command(label="Stop", command=self.stop_capture)
        capture_menu.add_separator()
        capture_menu.add_command(label="Clear Messages", command=self.clear_messages)
        
        config_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Configuration", menu=config_menu)
        config_menu.add_command(label="Transport Settings...", command=self.configure_transport)
        config_menu.add_command(label="DSDL Settings...", command=self.configure_dsdl)
        
        # Toolbar
        toolbar = ttk.Frame(self.root)
        toolbar.pack(side=tk.TOP, fill=tk.X, padx=5, pady=5)
        
        self.start_btn = ttk.Button(toolbar, text="▶ Start", command=self.start_capture)
        self.start_btn.pack(side=tk.LEFT, padx=2)
        
        self.stop_btn = ttk.Button(toolbar, text="◼ Stop", command=self.stop_capture, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=2)
        
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, padx=5, fill=tk.Y)
        
        ttk.Button(toolbar, text="Clear", command=self.clear_messages).pack(side=tk.LEFT, padx=2)
        
        # Main content - PanedWindow for split view
        paned = ttk.PanedWindow(self.root, orient=tk.VERTICAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Top frame - Message list
        top_frame = ttk.Frame(paned)
        paned.add(top_frame, weight=1)
        
        # Filter frame
        filter_frame = ttk.Frame(top_frame)
        filter_frame.pack(fill=tk.X, pady=(0, 5))
        
        ttk.Label(filter_frame, text="Filter:").pack(side=tk.LEFT, padx=(0, 5))
        
        self.filter_var = tk.StringVar()
        self.filter_entry = ttk.Entry(filter_frame, textvariable=self.filter_var, width=60)
        self.filter_entry.pack(side=tk.LEFT, padx=(0, 5), expand=True, fill=tk.X)
        self.filter_entry.bind('<KeyRelease>', self.on_filter_change)
        
        ttk.Button(filter_frame, text="Clear", command=self.clear_filter).pack(side=tk.RIGHT, padx=(5, 0))
        
        # Create a frame for the treeview and scrollbars
        tree_frame = ttk.Frame(top_frame)
        tree_frame.pack(fill=tk.BOTH, expand=True)
        
        # Create Treeview for message list
        columns = ('Time', 'Priority', 'Is Service', 'Subject/Service ID', 'Is Request', 'Source Node ID', 'Destination Node ID', 'Message Type')
        self.message_tree = ttk.Treeview(tree_frame, columns=columns, show='tree headings', height=15)
        
        self.message_tree.heading('#0', text='No.')
        self.message_tree.heading('Time', text='Time')
        self.message_tree.heading('Priority', text='Priority')
        self.message_tree.heading('Is Service', text='Is Service')
        self.message_tree.heading('Subject/Service ID', text='Subject/Service ID')
        self.message_tree.heading('Is Request', text='Is Request')
        self.message_tree.heading('Source Node ID', text='Source Node ID')
        self.message_tree.heading('Destination Node ID', text='Destination Node ID')
        self.message_tree.heading('Message Type', text='Message Type')
        
        self.message_tree.column('#0', width=10)
        self.message_tree.column('Time', width=40)
        self.message_tree.column('Priority', width=10)
        self.message_tree.column('Is Service', width=20)
        self.message_tree.column('Subject/Service ID', width=80)
        self.message_tree.column('Is Request', width=60)
        self.message_tree.column('Source Node ID', width=80)
        self.message_tree.column('Destination Node ID', width=60)
        self.message_tree.column('Message Type', width=200)
        
        # Scrollbars for tree
        vsb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.message_tree.yview)
        hsb = ttk.Scrollbar(tree_frame, orient=tk.HORIZONTAL, command=self.message_tree.xview)
        self.message_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        
        self.message_tree.grid(row=0, column=0, sticky='nsew')
        vsb.grid(row=0, column=1, sticky='ns')
        hsb.grid(row=1, column=0, sticky='ew')
        
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        
        self.message_tree.bind('<<TreeviewSelect>>', self.on_message_select)
        
        # Track if user is at bottom for smart scrolling
        self.auto_scroll_enabled = True
        # Store reference to scrollbar for updates
        self.vsb = vsb
        
        # Bind scroll events to track user scrolling
        vsb.config(command=self.on_scroll)
        self.message_tree.configure(yscrollcommand=self.on_tree_scroll)
        
        # Configure row colors for message types
        self.setup_message_type_colors()
        
        # Bottom frame - Message details
        bottom_frame = ttk.Frame(paned)
        paned.add(bottom_frame, weight=1)
        
        # Notebook for tabs
        self.notebook = ttk.Notebook(bottom_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        
        # Decoded data tab
        decoded_frame = ttk.Frame(self.notebook)
        self.notebook.add(decoded_frame, text='Decoded Data')
        
        self.decoded_text = scrolledtext.ScrolledText(decoded_frame, wrap=tk.WORD, height=10)
        self.decoded_text.pack(fill=tk.BOTH, expand=True)
        
        # Raw data tab
        raw_frame = ttk.Frame(self.notebook)
        self.notebook.add(raw_frame, text='Raw Data')
        
        self.raw_text = scrolledtext.ScrolledText(raw_frame, wrap=tk.WORD, height=10, font=('Courier', 10))
        self.raw_text.pack(fill=tk.BOTH, expand=True)
        
        # Transfer info tab
        info_frame = ttk.Frame(self.notebook)
        self.notebook.add(info_frame, text='Transfer Info')
        
        self.info_text = scrolledtext.ScrolledText(info_frame, wrap=tk.WORD, height=10)
        self.info_text.pack(fill=tk.BOTH, expand=True)
        
        # Status bar
        self.status_bar = ttk.Frame(self.root)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        
        self.status_label = ttk.Label(self.status_bar, text="Ready")
        self.status_label.pack(side=tk.LEFT, padx=5)
        
        self.message_count_label = ttk.Label(self.status_bar, text="Messages: 0")
        self.message_count_label.pack(side=tk.RIGHT, padx=5)
        
        self.capture_status_label = ttk.Label(self.status_bar, text="⚫ Stopped")
        self.capture_status_label.pack(side=tk.RIGHT, padx=5)
        
    def on_filter_change(self, event=None):
        """Handle filter text change"""
        filter_text = self.filter_var.get().strip()
        if filter_text != self.message_filter.current_filter:
            self.message_filter.set_filter(filter_text)
            self.apply_filter()
    
    def clear_filter(self):
        """Clear the filter"""
        self.filter_var.set("")
        self.message_filter.clear_filter()
        self.apply_filter()
    
    def apply_filter(self):
        """Apply current filter to messages"""
        # Clear current tree
        for item in self.message_tree.get_children():
            self.message_tree.delete(item)
        
        # Apply filter and get results
        filtered_results = self.message_filter.apply_filter(self.messages)
        
        # Repopulate tree with filtered messages
        for display_num, (original_index, message) in enumerate(filtered_results, 1):
            self.add_message_to_tree(display_num, original_index, message)
        
        # Update count
        self.message_count_label.config(text=self.message_filter.get_filter_summary(len(self.messages)))
    
    def setup_message_type_colors(self):
        """Configure ttk.Style for node/subject combination row coloring"""
        # Configure tags for each color in the palette
        for i, color in enumerate(self.color_palette):
            self.message_tree.tag_configure(f'color_{i}', background=color)
            
    def get_color_for_message(self, message: CyphalMessage) -> str:
        """Get deterministic color based on source node, destination node, and subject/service ID"""
        # Treat anonymous nodes as having ID -1
        source_id = -1 if message.anonymous else message.source_node_id
        dest_id = message.destination_node_id
        subject_service_id = message.subject_or_service_id
        
        # Create a unique key for this combination
        key = (source_id, dest_id, subject_service_id)
        
        # Check cache first
        if key in self.color_cache:
            return self.color_cache[key]
            
        # Generate deterministic hash
        hash_input = f"{source_id}_{dest_id}_{subject_service_id}"
        hash_value = int(hashlib.md5(hash_input.encode()).hexdigest()[:8], 16)
        color_index = hash_value % len(self.color_palette)
        
        # Cache the result
        color_tag = f'color_{color_index}'
        self.color_cache[key] = color_tag
        
        return color_tag
        
    def on_scroll(self, *args):
        """Handle scrollbar movement"""
        # Update the treeview scroll position
        self.message_tree.yview(*args)
        # Check if we're at the bottom after scrolling
        self.check_scroll_position()
        
    def on_tree_scroll(self, first, last):
        """Handle treeview scroll updates"""
        # Update the scrollbar with current scroll position
        self.vsb.set(first, last)
        # Check scroll position after a brief delay to ensure UI is updated
        self.root.after_idle(self.check_scroll_position)
        
    def check_scroll_position(self):
        """Check if user is at the bottom of the message list"""
        try:
            children = self.message_tree.get_children()
            if not children:
                self.auto_scroll_enabled = True
                return
                
            # Get the last visible item
            visible_items = [item for item in children if self.message_tree.bbox(item)]
            if not visible_items:
                self.auto_scroll_enabled = True
                return
                
            last_item = children[-1]
            last_visible = visible_items[-1] if visible_items else None
            
            # Enable auto-scroll if we're at or very close to the bottom
            # Check if last item is visible or if we're very close to the end
            try:
                # Get scroll position as float values
                scroll_top, scroll_bottom = self.message_tree.yview()
                # Consider "at bottom" if we're within 5% of the end
                self.auto_scroll_enabled = scroll_bottom >= 0.95
            except:
                # Fallback to checking if last item is visible
                self.auto_scroll_enabled = (last_visible == last_item)
            
        except (tk.TclError, IndexError):
            # Fallback to enabled if there's an error
            self.auto_scroll_enabled = True
        
    def start_async_loop(self):
        self.loop = asyncio.new_event_loop()
        self.async_thread = threading.Thread(target=self._run_async_loop, daemon=True)
        self.async_thread.start()
        
    def _run_async_loop(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()
        
    def configure_transport(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Transport Configuration")
        dialog.geometry("400x300")
        dialog.transient(self.root)
        dialog.grab_set()
        
        # Transport type
        ttk.Label(dialog, text="Transport Type:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        transport_var = tk.StringVar(value=self.config.get('type', 'can'))
        transport_combo = ttk.Combobox(dialog, textvariable=transport_var, values=['can', 'udp', 'serial'])
        transport_combo.grid(row=0, column=1, padx=5, pady=5, sticky='ew')
        
        # Interface
        ttk.Label(dialog, text="Interface:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        interface_var = tk.StringVar(value=self.config.get('interface', 'can0'))
        ttk.Entry(dialog, textvariable=interface_var).grid(row=1, column=1, padx=5, pady=5, sticky='ew')
        
        # Node ID
        ttk.Label(dialog, text="Node ID:").grid(row=2, column=0, sticky='e', padx=5, pady=5)
        node_id_var = tk.StringVar(value=str(self.config.get('node_id', '')))
        ttk.Entry(dialog, textvariable=node_id_var).grid(row=2, column=1, padx=5, pady=5, sticky='ew')
        
        dialog.grid_columnconfigure(1, weight=1)
        
        # Buttons
        button_frame = ttk.Frame(dialog)
        button_frame.grid(row=10, column=0, columnspan=2, pady=20)
        
        def save_config():
            self.config['type'] = transport_var.get()
            self.config['interface'] = interface_var.get()
            node_id = node_id_var.get()
            self.config['node_id'] = int(node_id) if node_id.isdigit() else None
            
            if self.config['type'] == 'serial':
                self.config['port'] = self.config['interface']
                self.config['baudrate'] = 115200
                
            dialog.destroy()
            
        ttk.Button(button_frame, text="OK", command=save_config).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Cancel", command=dialog.destroy).pack(side=tk.LEFT, padx=5)
        
    def configure_dsdl(self):
        """Open DSDL configuration dialog"""
        dialog = tk.Toplevel(self.root)
        dialog.title("DSDL Configuration")
        dialog.geometry("700x500")
        dialog.transient(self.root)
        dialog.grab_set()
        
        # Center the dialog relative to the main window
        self.root.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() // 2) - 350
        y = self.root.winfo_y() + (self.root.winfo_height() // 2) - 250
        dialog.geometry(f"700x500+{x}+{y}")
        
        # Ensure dialog stays on top
        dialog.lift()
        dialog.focus_set()
        
        # Create notebook for tabs
        notebook = ttk.Notebook(dialog)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # DSDL Paths tab
        paths_frame = ttk.Frame(notebook)
        notebook.add(paths_frame, text="DSDL Paths")
        
        ttk.Label(paths_frame, text="DSDL Source Directories:").pack(anchor='w', pady=(5, 0))
        
        # Paths listbox with scrollbar
        paths_list_frame = ttk.Frame(paths_frame)
        paths_list_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        self.paths_listbox = tk.Listbox(paths_list_frame)
        paths_scrollbar = ttk.Scrollbar(paths_list_frame, orient=tk.VERTICAL, command=self.paths_listbox.yview)
        self.paths_listbox.configure(yscrollcommand=paths_scrollbar.set)
        
        self.paths_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        paths_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Load current paths
        for path in self.decoder.dsdl_paths:
            self.paths_listbox.insert(tk.END, path)
        
        # Paths buttons
        paths_btn_frame = ttk.Frame(paths_frame)
        paths_btn_frame.pack(fill=tk.X, pady=5)
        
        ttk.Button(paths_btn_frame, text="Add Path", command=lambda: self.add_dsdl_path()).pack(side=tk.LEFT, padx=2)
        ttk.Button(paths_btn_frame, text="Remove", command=lambda: self.remove_dsdl_path()).pack(side=tk.LEFT, padx=2)
        ttk.Button(paths_btn_frame, text="Edit", command=lambda: self.edit_dsdl_path()).pack(side=tk.LEFT, padx=2)
        
        # Known Subjects tab
        subjects_frame = ttk.Frame(notebook)
        notebook.add(subjects_frame, text="Known Subjects")
        
        ttk.Label(subjects_frame, text="Known Subject Mappings (Subject ID -> Message Type):").pack(anchor='w', pady=(5, 0))
        
        # Subjects treeview
        subjects_tree_frame = ttk.Frame(subjects_frame)
        subjects_tree_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        columns = ('Subject ID', 'Message Type')
        self.subjects_tree = ttk.Treeview(subjects_tree_frame, columns=columns, show='headings', height=12)
        self.subjects_tree.heading('Subject ID', text='Subject ID')
        self.subjects_tree.heading('Message Type', text='Message Type')
        self.subjects_tree.column('Subject ID', width=100)
        self.subjects_tree.column('Message Type', width=400)
        
        subjects_tree_scrollbar = ttk.Scrollbar(subjects_tree_frame, orient=tk.VERTICAL, command=self.subjects_tree.yview)
        self.subjects_tree.configure(yscrollcommand=subjects_tree_scrollbar.set)
        
        self.subjects_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        subjects_tree_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Load current subjects
        for subject_id, type_name in self.decoder.configured_subjects.items():
            self.subjects_tree.insert('', 'end', values=(subject_id, type_name))
        
        # Subjects buttons
        subjects_btn_frame = ttk.Frame(subjects_frame)
        subjects_btn_frame.pack(fill=tk.X, pady=5)
        
        ttk.Button(subjects_btn_frame, text="Add Subject", command=lambda: self.add_subject()).pack(side=tk.LEFT, padx=2)
        ttk.Button(subjects_btn_frame, text="Remove", command=lambda: self.remove_subject()).pack(side=tk.LEFT, padx=2)
        ttk.Button(subjects_btn_frame, text="Edit", command=lambda: self.edit_subject()).pack(side=tk.LEFT, padx=2)
        
        # Known Services tab
        services_frame = ttk.Frame(notebook)
        notebook.add(services_frame, text="Known Services")
        
        ttk.Label(services_frame, text="Known Service Mappings (Service ID -> Message Type):").pack(anchor='w', pady=(5, 0))
        
        # Services treeview
        services_tree_frame = ttk.Frame(services_frame)
        services_tree_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        columns = ('Service ID', 'Message Type')
        self.services_tree = ttk.Treeview(services_tree_frame, columns=columns, show='headings', height=12)
        self.services_tree.heading('Service ID', text='Service ID')
        self.services_tree.heading('Message Type', text='Message Type')
        self.services_tree.column('Service ID', width=100)
        self.services_tree.column('Message Type', width=400)
        
        services_tree_scrollbar = ttk.Scrollbar(services_tree_frame, orient=tk.VERTICAL, command=self.services_tree.yview)
        self.services_tree.configure(yscrollcommand=services_tree_scrollbar.set)
        
        self.services_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        services_tree_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Load current services
        for service_id, type_name in self.decoder.configured_services.items():
            self.services_tree.insert('', 'end', values=(service_id, type_name))
        
        # Services buttons
        services_btn_frame = ttk.Frame(services_frame)
        services_btn_frame.pack(fill=tk.X, pady=5)
        
        ttk.Button(services_btn_frame, text="Add Service", command=lambda: self.add_service()).pack(side=tk.LEFT, padx=2)
        ttk.Button(services_btn_frame, text="Remove", command=lambda: self.remove_service()).pack(side=tk.LEFT, padx=2)
        ttk.Button(services_btn_frame, text="Edit", command=lambda: self.edit_service()).pack(side=tk.LEFT, padx=2)
        
        # Dialog buttons
        button_frame = ttk.Frame(dialog)
        button_frame.pack(fill=tk.X, pady=10)
        
        def save_dsdl_config():
            # Get paths from listbox
            paths = [self.paths_listbox.get(i) for i in range(self.paths_listbox.size())]
            
            # Get subjects from treeview
            subjects = {}
            for item in self.subjects_tree.get_children():
                values = self.subjects_tree.item(item, 'values')
                try:
                    subject_id = int(values[0])
                    type_name = values[1]
                    subjects[subject_id] = type_name
                except (ValueError, IndexError):
                    pass
            
            # Get services from treeview
            services = {}
            for item in self.services_tree.get_children():
                values = self.services_tree.item(item, 'values')
                try:
                    service_id = int(values[0])
                    type_name = values[1]
                    services[service_id] = type_name
                except (ValueError, IndexError):
                    pass
            
            # Update decoder configuration
            self.decoder.update_configuration(paths, subjects, services)
            
            # Save configuration to file
            config = {
                'dsdl_paths': paths,
                'known_subjects': subjects,
                'known_services': services
            }
            self.save_dsdl_config(config)
            
            dialog.destroy()
            messagebox.showinfo("Configuration Updated", "DSDL configuration has been updated, reloaded, and saved.")
        
        ttk.Button(button_frame, text="OK", command=save_dsdl_config).pack(side=tk.RIGHT, padx=5)
        ttk.Button(button_frame, text="Cancel", command=dialog.destroy).pack(side=tk.RIGHT, padx=5)
        
    def load_dsdl_config(self):
        """Load DSDL configuration from file"""
        config_file = "dsdl_config.json"
        # Import defaults from decoder
        from cyphal_handler.cyphal_decoder import DEFAULT_KNOWN_SUBJECTS, DEFAULT_KNOWN_SERVICES
        
        default_config = {
            'dsdl_paths': [],
            'known_subjects': DEFAULT_KNOWN_SUBJECTS.copy(),
            'known_services': DEFAULT_KNOWN_SERVICES.copy()
        }
        
        if os.path.exists(config_file):
            try:
                with open(config_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Warning: Failed to load DSDL config: {e}")
                
        return default_config
    
    def save_dsdl_config(self, config):
        """Save DSDL configuration to file"""
        config_file = "dsdl_config.json"
        try:
            with open(config_file, 'w') as f:
                json.dump(config, f, indent=2)
        except Exception as e:
            messagebox.showerror("Save Error", f"Failed to save configuration: {e}")
            
    def check_first_time_setup(self):
        """Check if first-time DSDL setup is needed"""
        if not self.dsdl_config.get('dsdl_paths'):
            self.show_first_time_setup()
    
    def show_first_time_setup(self):
        """Show first-time setup dialog for DSDL configuration"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Welcome to Cyphal View - Initial Setup")
        dialog.geometry("700x600")
        dialog.transient(self.root)
        dialog.grab_set()
        
        # Center the dialog
        self.root.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() // 2) - 350
        y = self.root.winfo_y() + (self.root.winfo_height() // 2) - 300
        dialog.geometry(f"700x600+{x}+{y}")
        
        dialog.lift()
        dialog.focus_set()
        
        # Make dialog modal and prevent closing
        dialog.protocol("WM_DELETE_WINDOW", lambda: None)
        
        # Welcome message
        welcome_frame = ttk.Frame(dialog)
        welcome_frame.pack(fill=tk.X, padx=20, pady=20)
        
        title_label = ttk.Label(welcome_frame, text="Welcome to Cyphal View!", 
                               font=('TkDefaultFont', 14, 'bold'))
        title_label.pack(anchor='w')
        
        info_text = ("To decode Cyphal messages, you need to configure DSDL (Data Structure Description Language) paths.\n\n"
                    "DSDL files define the structure of Cyphal messages and are typically found in:\n"
                    "• Your Cyphal project's data_types directory\n"
                    "• Standard UAVCAN message definitions\n"
                    "• Custom message type definitions\n\n"
                    "Please add at least one DSDL directory to continue.")
        
        info_label = ttk.Label(welcome_frame, text=info_text, wraplength=550, justify='left')
        info_label.pack(anchor='w', pady=(10, 0))
        
        # DSDL paths configuration
        paths_frame = ttk.LabelFrame(dialog, text="DSDL Source Directories", padding=10)
        paths_frame.pack(fill=tk.X, padx=20, pady=(0, 20))
        
        # Paths listbox
        paths_list_frame = ttk.Frame(paths_frame)
        paths_list_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.setup_paths_listbox = tk.Listbox(paths_list_frame, height=8)
        setup_paths_scrollbar = ttk.Scrollbar(paths_list_frame, orient=tk.VERTICAL, 
                                             command=self.setup_paths_listbox.yview)
        self.setup_paths_listbox.configure(yscrollcommand=setup_paths_scrollbar.set)
        
        self.setup_paths_listbox.pack(side=tk.LEFT, fill=tk.X, expand=True)
        setup_paths_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Paths buttons
        paths_btn_frame = ttk.Frame(paths_frame)
        paths_btn_frame.pack(fill=tk.X, pady=(10, 0))
        
        ttk.Button(paths_btn_frame, text="Add DSDL Directory", 
                  command=self.add_setup_dsdl_path).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(paths_btn_frame, text="Remove Selected", 
                  command=self.remove_setup_dsdl_path).pack(side=tk.LEFT, padx=(0, 5))
        
        # Status label
        self.setup_status_label = ttk.Label(paths_btn_frame, text="No DSDL paths configured", 
                                           foreground='red')
        self.setup_status_label.pack(side=tk.RIGHT)
        
        # Dialog buttons
        button_frame = ttk.Frame(dialog)
        button_frame.pack(fill=tk.X, padx=20, pady=20)
        
        def finish_setup():
            paths = [self.setup_paths_listbox.get(i) for i in range(self.setup_paths_listbox.size())]
            
            if not paths:
                messagebox.showwarning("Setup Incomplete", 
                                     "Please add at least one DSDL directory to continue.")
                return
            
            # Save initial configuration with defaults
            from cyphal_handler.cyphal_decoder import DEFAULT_KNOWN_SUBJECTS, DEFAULT_KNOWN_SERVICES
            config = {
                'dsdl_paths': paths,
                'known_subjects': DEFAULT_KNOWN_SUBJECTS.copy(),
                'known_services': DEFAULT_KNOWN_SERVICES.copy()
            }
            self.save_dsdl_config(config)
            
            # Update decoder
            self.decoder.update_configuration(paths, DEFAULT_KNOWN_SUBJECTS.copy(), DEFAULT_KNOWN_SERVICES.copy())
            
            dialog.destroy()
            messagebox.showinfo("Setup Complete", 
                              "DSDL configuration saved! You can modify it later via Configuration → DSDL Settings.")
        
        def skip_setup():
            # Save configuration with defaults to prevent this dialog from showing again
            from cyphal_handler.cyphal_decoder import DEFAULT_KNOWN_SUBJECTS, DEFAULT_KNOWN_SERVICES
            config = {
                'dsdl_paths': [],
                'known_subjects': DEFAULT_KNOWN_SUBJECTS.copy(),
                'known_services': DEFAULT_KNOWN_SERVICES.copy()
            }
            self.save_dsdl_config(config)
            dialog.destroy()
            messagebox.showinfo("Setup Skipped", 
                              "You can configure DSDL paths later via Configuration → DSDL Settings.")
        
        ttk.Button(button_frame, text="Finish Setup", command=finish_setup).pack(side=tk.RIGHT, padx=(5, 0))
        ttk.Button(button_frame, text="Skip For Now", command=skip_setup).pack(side=tk.RIGHT)
        
    def add_setup_dsdl_path(self):
        """Add DSDL path in setup dialog"""
        path = filedialog.askdirectory(title="Select DSDL Directory", parent=self.root)
        if path:
            self.setup_paths_listbox.insert(tk.END, path)
            self.update_setup_status()
    
    def remove_setup_dsdl_path(self):
        """Remove selected DSDL path in setup dialog"""
        selection = self.setup_paths_listbox.curselection()
        if selection:
            self.setup_paths_listbox.delete(selection[0])
            self.update_setup_status()
    
    def update_setup_status(self):
        """Update status label in setup dialog"""
        count = self.setup_paths_listbox.size()
        if count == 0:
            self.setup_status_label.config(text="No DSDL paths configured", foreground='red')
        else:
            self.setup_status_label.config(text=f"{count} DSDL path{'s' if count != 1 else ''} configured", 
                                          foreground='green')
        
    def add_dsdl_path(self):
        """Add new DSDL path"""
        path = filedialog.askdirectory(title="Select DSDL Directory", parent=self.root)
        if path:
            self.paths_listbox.insert(tk.END, path)
    
    def remove_dsdl_path(self):
        """Remove selected DSDL path"""
        selection = self.paths_listbox.curselection()
        if selection:
            self.paths_listbox.delete(selection[0])
    
    def edit_dsdl_path(self):
        """Edit selected DSDL path"""
        selection = self.paths_listbox.curselection()
        if not selection:
            return
        
        current_path = self.paths_listbox.get(selection[0])
        new_path = filedialog.askdirectory(title="Edit DSDL Directory", initialdir=current_path, parent=self.root)
        if new_path:
            self.paths_listbox.delete(selection[0])
            self.paths_listbox.insert(selection[0], new_path)
    
    def add_subject(self):
        """Add new known subject"""
        self.edit_subject_dialog()
    
    def edit_subject(self):
        """Edit selected subject"""
        selection = self.subjects_tree.selection()
        if not selection:
            return
        
        item = selection[0]
        values = self.subjects_tree.item(item, 'values')
        self.edit_subject_dialog(values[0], values[1], item)
    
    def remove_subject(self):
        """Remove selected subject"""
        selection = self.subjects_tree.selection()
        if selection:
            self.subjects_tree.delete(selection[0])
    
    def edit_subject_dialog(self, subject_id="", type_name="", item=None):
        """Dialog for adding/editing subject mappings"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Edit Subject Mapping")
        dialog.geometry("400x150")
        dialog.transient(self.root)
        dialog.grab_set()
        
        # Center the dialog relative to the main window
        self.root.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() // 2) - 200
        y = self.root.winfo_y() + (self.root.winfo_height() // 2) - 75
        dialog.geometry(f"400x150+{x}+{y}")
        
        # Ensure dialog stays on top
        dialog.lift()
        dialog.focus_set()
        
        ttk.Label(dialog, text="Subject ID:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        subject_id_var = tk.StringVar(value=str(subject_id))
        ttk.Entry(dialog, textvariable=subject_id_var).grid(row=0, column=1, padx=5, pady=5, sticky='ew')
        
        ttk.Label(dialog, text="Message Type:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        type_name_var = tk.StringVar(value=type_name)
        ttk.Entry(dialog, textvariable=type_name_var, width=40).grid(row=1, column=1, padx=5, pady=5, sticky='ew')
        
        dialog.grid_columnconfigure(1, weight=1)
        
        def save_subject():
            try:
                sid = int(subject_id_var.get())
                tname = type_name_var.get().strip()
                
                if not tname:
                    messagebox.showerror("Error", "Message type cannot be empty")
                    return
                
                if item:
                    # Edit existing
                    self.subjects_tree.item(item, values=(sid, tname))
                else:
                    # Add new
                    self.subjects_tree.insert('', 'end', values=(sid, tname))
                
                dialog.destroy()
                
            except ValueError:
                messagebox.showerror("Error", "Subject ID must be a valid integer")
        
        button_frame = ttk.Frame(dialog)
        button_frame.grid(row=10, column=0, columnspan=2, pady=20)
        
        ttk.Button(button_frame, text="OK", command=save_subject).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Cancel", command=dialog.destroy).pack(side=tk.LEFT, padx=5)
        
    def add_service(self):
        """Add new known service"""
        self.edit_service_dialog()
    
    def edit_service(self):
        """Edit selected service"""
        selection = self.services_tree.selection()
        if not selection:
            return
        
        item = selection[0]
        values = self.services_tree.item(item, 'values')
        self.edit_service_dialog(values[0], values[1], item)
    
    def remove_service(self):
        """Remove selected service"""
        selection = self.services_tree.selection()
        if selection:
            self.services_tree.delete(selection[0])
    
    def edit_service_dialog(self, service_id="", type_name="", item=None):
        """Dialog for adding/editing service mappings"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Edit Service Mapping")
        dialog.geometry("400x150")
        dialog.transient(self.root)
        dialog.grab_set()
        
        # Center the dialog relative to the main window
        self.root.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() // 2) - 200
        y = self.root.winfo_y() + (self.root.winfo_height() // 2) - 75
        dialog.geometry(f"400x150+{x}+{y}")
        
        # Ensure dialog stays on top
        dialog.lift()
        dialog.focus_set()
        
        ttk.Label(dialog, text="Service ID:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        service_id_var = tk.StringVar(value=str(service_id))
        ttk.Entry(dialog, textvariable=service_id_var).grid(row=0, column=1, padx=5, pady=5, sticky='ew')
        
        ttk.Label(dialog, text="Message Type:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        type_name_var = tk.StringVar(value=type_name)
        ttk.Entry(dialog, textvariable=type_name_var, width=40).grid(row=1, column=1, padx=5, pady=5, sticky='ew')
        
        dialog.grid_columnconfigure(1, weight=1)
        
        def save_service():
            try:
                sid = int(service_id_var.get())
                tname = type_name_var.get().strip()
                
                if not tname:
                    messagebox.showerror("Error", "Message type cannot be empty")
                    return
                
                if item:
                    # Edit existing
                    self.services_tree.item(item, values=(sid, tname))
                else:
                    # Add new
                    self.services_tree.insert('', 'end', values=(sid, tname))
                
                dialog.destroy()
                
            except ValueError:
                messagebox.showerror("Error", "Service ID must be a valid integer")
        
        button_frame = ttk.Frame(dialog)
        button_frame.grid(row=10, column=0, columnspan=2, pady=20)
        
        ttk.Button(button_frame, text="OK", command=save_service).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Cancel", command=dialog.destroy).pack(side=tk.LEFT, padx=5)
        
    def message_callback(self, message: CyphalMessage):
        # Thread-safe update
        self.root.after(0, self.add_message_to_list, message)
        
    def add_message_to_list(self, message: CyphalMessage):
        self.decoder.process_message(message)
        self.messages.append(message)
        
        # Check if message matches current filter
        if self.message_filter.check_single_message(message):
            # Add to filtered results
            original_index = len(self.messages) - 1
            self.message_filter.filtered_messages.append((original_index, message))
            display_num = len(self.message_filter.filtered_messages)
            self.add_message_to_tree(display_num, original_index, message)
            
            # Smart auto-scroll: only scroll if user is at bottom
            if self.auto_scroll_enabled and self.message_tree.get_children():
                self.message_tree.see(self.message_tree.get_children()[-1])
                # Update scroll position tracking
                self.root.after_idle(self.check_scroll_position)
        
        # Update count
        self.message_count_label.config(text=self.message_filter.get_filter_summary(len(self.messages)))
            
    def add_message_to_tree(self, display_num: int, original_index: int, message: CyphalMessage):
        """Add a single message to the tree view"""
        time_str = message.timestamp.strftime("%H:%M:%S.%f")[:-3]
        priority = str(message.priority)
        service_not_message = str(message.service_not_message)
        anonymous = message.anonymous
        subject_or_service_id = str(message.subject_or_service_id)
        is_request = str(message.is_request) if message.is_request is not None else "---"
        source_node_id = ("Anonymous" if anonymous else str(message.source_node_id))
        destination_node_id = str(message.destination_node_id) if message.destination_node_id is not None else "---"
        message_type = str(message.message_type)
        
        # Get color based on node IDs and subject/service ID
        color_tag = self.get_color_for_message(message)
        
        # Insert row with appropriate color tag, store original index in tags
        self.message_tree.insert('', 'end', text=str(display_num),
                                values=(time_str, priority, service_not_message, 
                                       subject_or_service_id, is_request, source_node_id, destination_node_id, message_type),
                                tags=(color_tag, f'msg_{original_index}'))
        
    def on_message_select(self, event):
        selection = self.message_tree.selection()
        if not selection:
            return
            
        item = selection[0]
        tags = self.message_tree.item(item, 'tags')
        
        # Find the original message index from tags
        original_index = None
        for tag in tags:
            if tag.startswith('msg_'):
                original_index = int(tag[4:])  # Remove 'msg_' prefix
                break
        
        if original_index is not None and 0 <= original_index < len(self.messages):
            message = self.messages[original_index]
            self.display_message_details(message)
            
    def display_message_details(self, message: CyphalMessage):
        # Clear previous content
        self.decoded_text.delete('1.0', tk.END)
        self.raw_text.delete('1.0', tk.END)
        self.info_text.delete('1.0', tk.END)
        
        # Decoded data
        if message.decoded_data:
            self.decoded_text.insert('1.0', json.dumps(message.decoded_data, indent=2))
        else:
            self.decoded_text.insert('1.0', "No decoded data available")
            
        # Raw data (hex view)
        hex_view = self.format_hex(message.raw_data)
        self.raw_text.insert('1.0', hex_view)
        
        # Transfer info
        info = f"Timestamp: {message.timestamp}\n"
        self.info_text.insert('1.0', info)
        
    def format_hex(self, data: bytes) -> str:
        hex_str = ""
        for i in range(0, len(data), 16):
            chunk = data[i:i+16]
            hex_str += f"{i:08X}  "
            
            hex_part = ' '.join(f'{b:02X}' for b in chunk[:8])
            hex_str += hex_part.ljust(24) + "  "
            
            if len(chunk) > 8:
                hex_part = ' '.join(f'{b:02X}' for b in chunk[8:])
                hex_str += hex_part.ljust(24)
            else:
                hex_str += " " * 24
                
            hex_str += "  |"
            for b in chunk:
                hex_str += chr(b) if 32 <= b < 127 else "."
            hex_str += "|\n"
            
        return hex_str
        
    def start_capture(self):
        async def start_async():
            try:
                self.receiver = CyphalReceiver(self.loop)
                self.receiver.set_message_callback(self.message_callback)
                await self.receiver.start(self.config)
                        
            except Exception as e:
                logging.exception(e)
                #self.root.after(0, lambda: messagebox.showerror("Error", f"Failed to start: {e}"))
                
        asyncio.run_coroutine_threadsafe(start_async(), self.loop)
        
        self.is_capturing = True
        self.start_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.capture_status_label.config(text="🔴 Capturing")
        self.status_label.config(text="Capture started")
        
    def stop_capture(self):
        async def stop_async():
            if self.receiver:
                await self.receiver.stop()
                
        asyncio.run_coroutine_threadsafe(stop_async(), self.loop)
        
        self.is_capturing = False
        self.start_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)
        self.capture_status_label.config(text="⚫ Stopped")
        self.status_label.config(text="Capture stopped")
        
    def clear_messages(self):
        self.messages.clear()
        self.message_filter.clear_filter()
        for item in self.message_tree.get_children():
            self.message_tree.delete(item)
        self.message_count_label.config(text="Messages: 0")
        
        self.decoded_text.delete('1.0', tk.END)
        self.raw_text.delete('1.0', tk.END)
        self.info_text.delete('1.0', tk.END)
        
    def export_messages(self):
        filename = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("CSV files", "*.csv"), ("All files", "*.*")]
        )
        
        if not filename:
            return
            
        try:
            if filename.endswith('.json'):
                data = []
                for msg in self.messages:
                    data.append({
                        'timestamp': msg.timestamp.isoformat(),
                        'source_node_id': msg.source_node_id,
                        'port_id': msg.port_id,
                        'data_type': msg.data_type,
                        'transfer_id': msg.transfer_id,
                        'priority': msg.priority
                    })
                    
                with open(filename, 'w') as f:
                    json.dump(data, f, indent=2)
                    
            elif filename.endswith('.csv'):
                import csv
                with open(filename, 'w', newline='') as f:
                    writer = csv.writer(f)
                    writer.writerow(['Timestamp', 'Source Node ID', 'Port ID', 
                                   'Data Type', 'Transfer ID', 'Priority'])
                    for msg in self.messages:
                        writer.writerow([
                            msg.timestamp.isoformat(),
                            msg.source_node_id,
                            msg.port_id,
                            msg.data_type,
                            msg.transfer_id,
                            msg.priority
                        ])
                        
            messagebox.showinfo("Export Complete", f"Exported {len(self.messages)} messages")
            
        except Exception as e:
            messagebox.showerror("Export Error", str(e))
            
    def run(self):
        self.root.mainloop()
        
if __name__ == "__main__":
    app = CyphalViewTk()
    app.run()
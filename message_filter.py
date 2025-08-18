"""
Message filtering functionality for Cyphal View
Provides Wireshark-style filtering capabilities
"""

from typing import List, Tuple
from cyphal_handler.receiver_simple import CyphalMessage


class MessageFilter:
    """Handles message filtering with Wireshark-style syntax"""
    
    def __init__(self):
        self.current_filter = ""
        self.filtered_messages = []  # List of (index, message) tuples
    
    def set_filter(self, filter_text: str):
        """Set the current filter text"""
        self.current_filter = filter_text.strip()
    
    def clear_filter(self):
        """Clear the current filter"""
        self.current_filter = ""
        self.filtered_messages.clear()
    
    def apply_filter(self, messages: List[CyphalMessage]) -> List[Tuple[int, CyphalMessage]]:
        """Apply current filter to messages and return filtered results"""
        self.filtered_messages.clear()
        
        if not self.current_filter:
            # No filter - return all messages with their indices
            self.filtered_messages = [(i, msg) for i, msg in enumerate(messages)]
        else:
            # Apply filter
            for i, msg in enumerate(messages):
                if self.message_matches_filter(msg, self.current_filter):
                    self.filtered_messages.append((i, msg))
        
        return self.filtered_messages
    
    def check_single_message(self, message: CyphalMessage) -> bool:
        """Check if a single message matches the current filter"""
        if not self.current_filter:
            return True
        return self.message_matches_filter(message, self.current_filter)
    
    def message_matches_filter(self, message: CyphalMessage, filter_text: str) -> bool:
        """Check if message matches the filter criteria"""
        try:
            # Convert filter to lowercase for case-insensitive matching
            filter_lower = filter_text.lower()
            
            # Simple keyword matching
            if 'service' in filter_lower and not message.service_not_message:
                return False
            if 'message' in filter_lower and message.service_not_message:
                return False
            if 'request' in filter_lower and not message.is_request:
                return False
            if 'response' in filter_lower and message.is_request:
                return False
            if 'anonymous' in filter_lower and not message.anonymous:
                return False
            
            # Field-based filtering (simplified)
            filter_parts = filter_lower.replace(' ', '').split(',')
            for part in filter_parts:
                if not part:
                    continue
                    
                # Handle comparisons
                if '==' in part:
                    field, value = part.split('==', 1)
                    if not self.check_field_equals(message, field.strip(), value.strip()):
                        return False
                elif '>=' in part:
                    field, value = part.split('>=', 1)
                    if not self.check_field_gte(message, field.strip(), value.strip()):
                        return False
                elif '<=' in part:
                    field, value = part.split('<=', 1)
                    if not self.check_field_lte(message, field.strip(), value.strip()):
                        return False
                elif '>' in part:
                    field, value = part.split('>', 1)
                    if not self.check_field_gt(message, field.strip(), value.strip()):
                        return False
                elif '<' in part:
                    field, value = part.split('<', 1)
                    if not self.check_field_lt(message, field.strip(), value.strip()):
                        return False
                elif 'contains' in part:
                    field, value = part.split('contains', 1)
                    if not self.check_field_contains(message, field.strip(), value.strip()):
                        return False
            
            return True
            
        except Exception as e:
            # If filter parsing fails, don't match
            print(f"Filter error: {e}")
            return False
    
    def get_field_value(self, message: CyphalMessage, field: str):
        """Get field value from message"""
        field = field.replace('_', '').replace('-', '')
        
        if field in ['nodeid', 'sourcenodeid', 'source']:
            return message.source_node_id
        elif field in ['destnodeid', 'destinationnodeid', 'destination', 'dest']:
            return message.destination_node_id
        elif field in ['subjectid', 'subject']:
            return message.subject_or_service_id if not message.service_not_message else None
        elif field in ['serviceid', 'service']:
            return message.subject_or_service_id if message.service_not_message else None
        elif field in ['priority', 'prio']:
            return message.priority
        elif field in ['transferid', 'transfer']:
            return message.transfer_id
        elif field in ['type', 'messagetype']:
            return str(message.message_type) if message.message_type else ''
        
        return None
    
    def check_field_equals(self, message: CyphalMessage, field: str, value: str) -> bool:
        """Check field equality"""
        field_value = self.get_field_value(message, field)
        if field_value is None:
            return False
        try:
            if isinstance(field_value, str):
                return field_value.lower() == value.lower()
            else:
                return field_value == int(value)
        except ValueError:
            return str(field_value).lower() == value.lower()
    
    def check_field_gte(self, message: CyphalMessage, field: str, value: str) -> bool:
        """Check field >= value"""
        field_value = self.get_field_value(message, field)
        try:
            return field_value is not None and field_value >= int(value)
        except (ValueError, TypeError):
            return False
    
    def check_field_lte(self, message: CyphalMessage, field: str, value: str) -> bool:
        """Check field <= value"""
        field_value = self.get_field_value(message, field)
        try:
            return field_value is not None and field_value <= int(value)
        except (ValueError, TypeError):
            return False
    
    def check_field_gt(self, message: CyphalMessage, field: str, value: str) -> bool:
        """Check field > value"""
        field_value = self.get_field_value(message, field)
        try:
            return field_value is not None and field_value > int(value)
        except (ValueError, TypeError):
            return False
    
    def check_field_lt(self, message: CyphalMessage, field: str, value: str) -> bool:
        """Check field < value"""
        field_value = self.get_field_value(message, field)
        try:
            return field_value is not None and field_value < int(value)
        except (ValueError, TypeError):
            return False
    
    def check_field_contains(self, message: CyphalMessage, field: str, value: str) -> bool:
        """Check if field contains value"""
        field_value = self.get_field_value(message, field)
        if field_value is None:
            return False
        return value.lower() in str(field_value).lower()
    
    def get_filter_summary(self, total_messages: int) -> str:
        """Get a summary string for the current filter state"""
        filtered_count = len(self.filtered_messages)
        if self.current_filter:
            return f"Messages: {filtered_count}/{total_messages} (filtered)"
        else:
            return f"Messages: {total_messages}"
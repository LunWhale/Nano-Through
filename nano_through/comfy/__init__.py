"""ComfyUI registration entry.

For ComfyUI custom_nodes, prefer the top-level package mapping in
`comfy_node_entry.py` or symlink docs/comfyui.md instructions.
"""
from .nodes import NODE_CLASS_MAPPINGS, NODE_DISPLAY_NAME_MAPPINGS

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]

"""FrameForge nodes: prompt, draw and result, for Anima Base 1.0.

The draw node turns into ComfyUI's own loaders and KSampler while it runs, so ComfyUI keeps the model
and every picture that did not change.
"""
from .nodes import NODE_CLASS_MAPPINGS, NODE_DISPLAY_NAME_MAPPINGS

WEB_DIRECTORY = "./web"
__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"]

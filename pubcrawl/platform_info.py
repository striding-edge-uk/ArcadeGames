"""Tiny helper: are we running in the browser (pygbag / WebAssembly)?"""
import sys

WEB = sys.platform == "emscripten"

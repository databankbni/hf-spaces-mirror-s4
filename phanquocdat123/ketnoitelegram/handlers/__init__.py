"""
handlers/__init__.py
=====================
Cho phép main.py import gọn: from handlers import process_update
thay vì phải gõ from handlers.router import process_update.
"""

from .router import process_update

__all__ = ["process_update"]
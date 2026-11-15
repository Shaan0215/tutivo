"""Conversations between connected users (Phase 4f)."""

from flask import Blueprint

bp = Blueprint("messages", __name__, url_prefix="/messages")

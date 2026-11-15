"""Manual payments, Stripe onboarding, cards, and webhooks (Phases 4g and 4h)."""

from flask import Blueprint

bp = Blueprint("payments", __name__, url_prefix="/payments")

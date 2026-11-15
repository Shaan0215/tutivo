"""Database tables. Each phase adds the tables it needs (docs/PLAN.md §4)."""

from app.models.availability import AvailabilityBlock, AvailabilityRule
from app.models.messaging import Block, Conversation, Message, Report
from app.models.payments import Payment
from app.models.people import Connection, Invite, Learner
from app.models.records import AuditLog, Event, Feedback, MetricSnapshot
from app.models.sessions import RescheduleProposal, TutoringSession
from app.models.tutor import Subject, TutorProfile, TutorSubject
from app.models.user import User

__all__ = [
    "AuditLog",
    "AvailabilityBlock",
    "AvailabilityRule",
    "Block",
    "Conversation",
    "Connection",
    "Event",
    "Feedback",
    "Invite",
    "Learner",
    "Message",
    "MetricSnapshot",
    "Payment",
    "Report",
    "RescheduleProposal",
    "Subject",
    "TutorProfile",
    "TutoringSession",
    "TutorSubject",
    "User",
]

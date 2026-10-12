from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone

from .models import Comment, Ticket

User = get_user_model()


class TicketForm(forms.ModelForm):
    class Meta:
        model = Ticket
        fields = ["subject", "category", "priority", "description"]


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ["body", "is_internal"]
        widgets = {
            "body": forms.Textarea(
                attrs={"rows": 4, "placeholder": "Write a reply", "aria-label": "Reply"}
            ),
        }


class TicketUpdateForm(forms.ModelForm):
    class Meta:
        model = Ticket
        fields = ["status", "priority", "assignee"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only agents and admins can be assigned tickets.
        self.fields["assignee"].queryset = User.objects.filter(
            Q(role__in=[User.Role.AGENT, User.Role.ADMIN]) | Q(is_superuser=True)
        )
        self.fields["assignee"].required = False
        self.fields["assignee"].empty_label = "Unassigned"

    def save(self, commit=True):
        ticket = super().save(commit=False)
        # Keep resolved_at in step with the status.
        if ticket.status in (Ticket.Status.RESOLVED, Ticket.Status.CLOSED):
            ticket.resolved_at = ticket.resolved_at or timezone.now()
        else:
            ticket.resolved_at = None
        if commit:
            ticket.save()
        return ticket
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from .forms import CommentForm, TicketForm, TicketUpdateForm
from .models import Ticket

ACTIVE = [Ticket.Status.NEW, Ticket.Status.OPEN, Ticket.Status.PENDING]
DONE = [Ticket.Status.RESOLVED, Ticket.Status.CLOSED]


def visible_tickets(user):
    """Every view starts from this, so access rules live in one place."""
    tickets = Ticket.objects.select_related("requester", "assignee")
    if user.is_agent:
        return tickets
    return tickets.filter(requester=user)


@login_required
def ticket_list(request):
    scope = visible_tickets(request.user)

    stats = {
        "open": scope.filter(status__in=ACTIVE).count(),
        "unassigned": scope.filter(status__in=ACTIVE, assignee__isnull=True).count(),
        "resolved": scope.filter(status__in=DONE).count(),
    }

    filters = [("all", "All"), ("open", "Open"), ("resolved", "Resolved")]
    if request.user.is_agent:
        filters += [("mine", "Assigned to me"), ("unassigned", "Unassigned")]

    current = request.GET.get("filter", "all")
    tickets = scope
    if current == "open":
        tickets = tickets.filter(status__in=ACTIVE)
    elif current == "resolved":
        tickets = tickets.filter(status__in=DONE)
    elif current == "mine" and request.user.is_agent:
        tickets = tickets.filter(assignee=request.user)
    elif current == "unassigned" and request.user.is_agent:
        tickets = tickets.filter(status__in=ACTIVE, assignee__isnull=True)
    else:
        current = "all"

    query = request.GET.get("q", "").strip()
    if query:
        tickets = tickets.filter(Q(subject__icontains=query) | Q(description__icontains=query))

    context = {
        "tickets": tickets,
        "stats": stats,
        "filters": filters,
        "current": current,
        "query": query,
    }
    return render(request, "tickets/ticket_list.html", context)


@login_required
def ticket_create(request):
    if request.method == "POST":
        form = TicketForm(request.POST)
        if form.is_valid():
            ticket = form.save(commit=False)
            ticket.requester = request.user
            ticket.save()
            messages.success(request, f"Ticket #{ticket.pk} submitted. We'll be in touch soon.")
            return redirect("ticket_detail", pk=ticket.pk)
    else:
        form = TicketForm()
    return render(request, "tickets/ticket_form.html", {"form": form})


@login_required
def ticket_detail(request, pk):
    # Someone else's ticket gives a 404, not "forbidden", so its existence stays private.
    ticket = get_object_or_404(visible_tickets(request.user), pk=pk)
    is_agent = request.user.is_agent

    comment_form = CommentForm()
    update_form = TicketUpdateForm(instance=ticket) if is_agent else None
    if not is_agent:
        # Requesters never get the internal-note field, so they can't tamper with it.
        del comment_form.fields["is_internal"]

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "reply":
            comment_form = CommentForm(request.POST)
            if not is_agent:
                del comment_form.fields["is_internal"]
            if comment_form.is_valid():
                comment = comment_form.save(commit=False)
                comment.ticket = ticket
                comment.author = request.user
                comment.save()
                _move_status_after_reply(ticket, is_agent, comment)
                messages.success(
                    request, "Internal note added." if comment.is_internal else "Reply sent."
                )
                return redirect("ticket_detail", pk=ticket.pk)

        elif action == "update" and is_agent:
            update_form = TicketUpdateForm(request.POST, instance=ticket)
            if update_form.is_valid():
                update_form.save()
                messages.success(request, "Ticket updated.")
                return redirect("ticket_detail", pk=ticket.pk)

    comments = ticket.comments.select_related("author")
    if not is_agent:
        comments = comments.filter(is_internal=False)

    context = {
        "ticket": ticket,
        "comments": comments,
        "comment_form": comment_form,
        "update_form": update_form,
    }
    return render(request, "tickets/ticket_detail.html", context)


def _move_status_after_reply(ticket, is_agent, comment):
    if comment.is_internal:
        return  # Internal notes never change the status.
    if is_agent and ticket.status == Ticket.Status.NEW:
        ticket.status = Ticket.Status.OPEN
        ticket.save()
    elif not is_agent and ticket.status in (Ticket.Status.PENDING, Ticket.Status.RESOLVED):
        ticket.status = Ticket.Status.OPEN
        ticket.resolved_at = None
        ticket.save()
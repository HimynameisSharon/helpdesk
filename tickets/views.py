from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import redirect, render

from .forms import TicketForm
from .models import Ticket

ACTIVE = [Ticket.Status.NEW, Ticket.Status.OPEN, Ticket.Status.PENDING]
DONE = [Ticket.Status.RESOLVED, Ticket.Status.CLOSED]


@login_required
def ticket_list(request):
    # The base set of tickets this person is allowed to see at all.
    scope = Ticket.objects.select_related("requester", "assignee")
    if not request.user.is_agent:
        scope = scope.filter(requester=request.user)

    # Summary numbers for the cards.
    stats = {
        "open": scope.filter(status__in=ACTIVE).count(),
        "unassigned": scope.filter(status__in=ACTIVE, assignee__isnull=True).count(),
        "resolved": scope.filter(status__in=DONE).count(),
    }

    # Filter pills.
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

    # Search box.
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
            return redirect("ticket_list")
    else:
        form = TicketForm()
    return render(request, "tickets/ticket_form.html", {"form": form})
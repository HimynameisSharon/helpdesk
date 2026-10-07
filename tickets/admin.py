from django.contrib import admin

from .models import Comment, Ticket


class CommentInline(admin.TabularInline):
    model = Comment
    extra = 0


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("id", "subject", "status", "priority", "category", "requester", "assignee", "created_at")
    list_filter = ("status", "priority", "category", "assignee")
    search_fields = ("subject", "description", "requester__username", "requester__email")
    inlines = [CommentInline]


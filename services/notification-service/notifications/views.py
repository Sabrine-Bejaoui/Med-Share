from rest_framework.response import Response
from rest_framework.views import APIView

from medshare_common.views import make_health_view

from . import services

HealthView = make_health_view("notification-service")


def to_dict(n) -> dict:
    return {
        "id": str(n.notification_id),
        "type": n.type,
        "title": n.title,
        "body": n.body,
        "link": n.link,
        "read": bool(n.is_read),
        "created_at": n.created_at.isoformat() + ("Z" if n.created_at.tzinfo is None else ""),
    }


class NotificationListView(APIView):
    # Accessible à tout compte connecté, y compris en attente (ex. « compte activé »).
    def get(self, request):
        try:
            limit = int(request.query_params.get("limit", 30))
        except ValueError:
            limit = 30
        items = services.list_for(request.user.id, limit)
        return Response({
            "unread": services.unread_count(request.user.id),
            "results": [to_dict(n) for n in items],
        })


class UnreadView(APIView):
    def get(self, request):
        return Response({"unread": services.unread_count(request.user.id)})


class MarkReadView(APIView):
    def post(self, request, notification_id):
        return Response(to_dict(services.mark_read(request.user.id, notification_id)))


class MarkAllReadView(APIView):
    def post(self, request):
        return Response({"marked": services.mark_all_read(request.user.id)})

import json
import logging

from django.http import FileResponse, HttpResponse, JsonResponse
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .services import geocoding, planner
from .services.errors import PlanError
from .services.weather import WeatherNeeded

logger = logging.getLogger(__name__)


@require_GET
def places(request):
    query = request.GET.get("q", "").strip()[:200]
    if len(query) < 3:
        return JsonResponse({"results": []})
    try:
        return JsonResponse({"results": geocoding.search(query)})
    except PlanError as exc:
        return JsonResponse({"error": str(exc)}, status=exc.status)


@csrf_exempt  # public, stateless endpoint: no cookies or accounts to protect
@require_POST
def plan(request):
    try:
        body = json.loads(request.body)
        if not isinstance(body, dict):
            raise ValueError
    except ValueError:
        return JsonResponse({"error": "Request body must be a JSON object."}, status=400)
    try:
        return JsonResponse(planner.build_plan(body))
    except WeatherNeeded as exc:
        return JsonResponse({"need_weather": exc.requests})
    except PlanError as exc:
        return JsonResponse({"error": str(exc)}, status=exc.status)
    except Exception as exc:
        logger.exception("Planning failed")
        kind = type(exc).__name__  # enough to report a bug with, without exposing internals
        return JsonResponse({"error": f"Something went wrong while planning ({kind}). Try again."}, status=500)


@require_GET
def index(request):
    page = settings.FRONTEND_DIST / "index.html"
    if not page.exists():
        return HttpResponse("Frontend not built. Run `npm run build` in frontend/.", status=503)
    return FileResponse(page.open("rb"), content_type="text/html")
